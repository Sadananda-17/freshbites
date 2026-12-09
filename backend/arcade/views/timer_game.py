import secrets
from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from arcade.auth import get_optional_request_player, get_request_player
from arcade.models import (
    ArcadeConfig,
    EntryStatus,
    GameEntry,
    GameType,
    LeaderboardScore,
    Player,
    TimerAttempt,
)
from arcade.services.audit_service import log_admin_action
from arcade.services.config_service import ensure_game_available
from arcade.views.players import compute_reaction_rank


class GameActionThrottle(ScopedRateThrottle):
    scope = "game_action"


def _serialize_attempt(attempt: TimerAttempt) -> dict:
    return {
        "id": attempt.id,
        "attempt_number": attempt.attempt_number,
        "delay_ms": attempt.delay_ms,
        "started_at": attempt.started_at,
        "stopped_at": attempt.stopped_at,
        "reaction_time_ms": attempt.reaction_time_ms,
        "is_false_start": attempt.is_false_start,
        "is_suspicious": attempt.is_suspicious,
        "suspicious_reason": attempt.suspicious_reason,
        "is_open": attempt.stopped_at is None,
        "is_valid": attempt.is_valid,
    }


def _get_player_active_timer_entry(player: Player) -> GameEntry | None:
    return (
        GameEntry.objects.filter(
            player=player,
            game_type=GameType.BEAT_THE_TIMER,
            status__in=[EntryStatus.ACTIVE, EntryStatus.IN_PROGRESS],
        )
        .order_by("created_at")
        .first()
    )


def _timer_status_payload(player: Player) -> dict:
    entry = _get_player_active_timer_entry(player)
    open_attempt = (
        TimerAttempt.objects.filter(game_entry=entry, stopped_at__isnull=True).first()
        if entry
        else None
    )
    recent_attempts = list(
        TimerAttempt.objects.filter(player=player).order_by("-started_at")[:10]
    )
    best = LeaderboardScore.objects.filter(player=player, is_flagged=False).first()
    rank = compute_reaction_rank(player.id) if best else None

    return {
        "has_playable_entry": bool(
            entry
            and (
                (entry.status == EntryStatus.ACTIVE and entry.attempts_used < entry.max_attempts)
                or open_attempt is not None
            )
        ),
        "entry": {
            "id": entry.id,
            "status": entry.status,
            "max_attempts": entry.max_attempts,
            "attempts_used": entry.attempts_used,
            "remaining_attempts": max(0, entry.max_attempts - entry.attempts_used),
        }
        if entry
        else None,
        "open_attempt": _serialize_attempt(open_attempt) if open_attempt else None,
        "attempts": [_serialize_attempt(a) for a in recent_attempts],
        "best_score": {
            "best_reaction_ms": best.best_time_ms,
            "rank": rank,
        }
        if best
        else None,
    }


@api_view(["GET"])
@permission_classes([AllowAny])
def timer_status(request):
    player = get_request_player(request)
    return Response(_timer_status_payload(player))


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([GameActionThrottle])
def timer_start(request):
    player = get_request_player(request)
    config = ArcadeConfig.get_solo()
    ensure_game_available(config, GameType.BEAT_THE_TIMER)

    with transaction.atomic():
        entry = (
            GameEntry.objects.select_for_update()
            .filter(
                player=player,
                game_type=GameType.BEAT_THE_TIMER,
                status__in=[EntryStatus.ACTIVE, EntryStatus.IN_PROGRESS],
            )
            .order_by("created_at")
            .first()
        )
        if not entry:
            return Response(
                {"detail": "No unlocked Beat the Time entry found. Pay ₹5 via UPI QR and tap 'I'VE PAID – START GAME'."},
                status=status.HTTP_403_FORBIDDEN,
            )

        open_attempt = (
            TimerAttempt.objects.select_for_update()
            .filter(game_entry=entry, stopped_at__isnull=True)
            .first()
        )
        if open_attempt:
            return Response(
                {
                    "detail": "Reaction round already ready!",
                    "attempt": _serialize_attempt(open_attempt),
                    "status": _timer_status_payload(player),
                },
                status=status.HTTP_200_OK,
            )

        if entry.attempts_used >= entry.max_attempts:
            entry.status = EntryStatus.COMPLETED
            entry.completed_at = entry.completed_at or timezone.now()
            entry.save(update_fields=["status", "completed_at"])
            return Response(
                {"detail": "This paid entry has already been used."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        random_delay_ms = 1800 + secrets.randbelow(2701)  # 1.8s to 4.5s random delay
        attempt = TimerAttempt.objects.create(
            game_entry=entry,
            player=player,
            attempt_number=entry.attempts_used + 1,
            delay_ms=random_delay_ms,
        )
        entry.attempts_used += 1
        entry.status = EntryStatus.IN_PROGRESS
        entry.save(update_fields=["attempts_used", "status"])

    return Response(
        {
            "detail": "Get ready! Wait for the bright green signal...",
            "attempt": _serialize_attempt(attempt),
            "status": _timer_status_payload(player),
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([GameActionThrottle])
def timer_stop(request):
    player = get_request_player(request)
    attempt_id = request.data.get("attempt_id")
    false_start_flag = bool(request.data.get("false_start", False))
    raw_reaction = request.data.get("reaction_ms")
    if raw_reaction is None:
        raw_reaction = request.data.get("client_elapsed_ms")

    with transaction.atomic():
        qs = TimerAttempt.objects.select_for_update().select_related("game_entry")
        if attempt_id:
            attempt = qs.filter(pk=attempt_id, player=player).first()
        else:
            attempt = qs.filter(player=player, stopped_at__isnull=True).order_by("-started_at").first()

        if not attempt:
            return Response({"detail": "Active reaction attempt not found."}, status=status.HTTP_404_NOT_FOUND)

        if attempt.stopped_at is not None:
            return Response(
                {"detail": "This attempt has already been recorded."},
                status=status.HTTP_409_CONFLICT,
            )

        now = timezone.now()
        server_elapsed_ms = max(1, int(round((now - attempt.started_at).total_seconds() * 1000)))

        # Check false start either reported by UI or detected by server delay window
        if false_start_flag or server_elapsed_ms < max(300, attempt.delay_ms - 200):
            attempt.stopped_at = now
            attempt.is_false_start = True
            attempt.is_valid = False
            attempt.recorded_time_ms = server_elapsed_ms
            attempt.save(
                update_fields=["stopped_at", "is_false_start", "is_valid", "recorded_time_ms"]
            )
            entry = GameEntry.objects.select_for_update().get(pk=attempt.game_entry_id)
            entry.status = EntryStatus.COMPLETED
            entry.completed_at = now
            entry.save(update_fields=["status", "completed_at"])

            return Response(
                {
                    "detail": "False start! You tapped before the green signal appeared.",
                    "is_new_best": False,
                    "attempt": _serialize_attempt(attempt),
                    "status": _timer_status_payload(player),
                }
            )

        try:
            reaction_ms = int(raw_reaction)
        except (TypeError, ValueError):
            # Fallback to server elapsed minus delay if client timing missing
            reaction_ms = max(1, server_elapsed_ms - attempt.delay_ms)

        is_suspicious = False
        suspicious_reason = ""
        if reaction_ms < 85:
            is_suspicious = True
            suspicious_reason = f"Suspiciously fast reaction time ({reaction_ms}ms < 85ms)"
        elif reaction_ms > 15000:
            is_suspicious = True
            suspicious_reason = f"Abnormal reaction delay ({reaction_ms}ms > 15000ms)"

        attempt.stopped_at = now
        attempt.client_elapsed_ms = reaction_ms
        attempt.recorded_time_ms = reaction_ms
        attempt.reaction_time_ms = reaction_ms
        attempt.difference_ms = reaction_ms
        attempt.is_false_start = False
        attempt.is_suspicious = is_suspicious
        attempt.suspicious_reason = suspicious_reason
        attempt.is_valid = not is_suspicious
        attempt.save(
            update_fields=[
                "stopped_at",
                "client_elapsed_ms",
                "recorded_time_ms",
                "reaction_time_ms",
                "difference_ms",
                "is_false_start",
                "is_suspicious",
                "suspicious_reason",
                "is_valid",
            ]
        )

        entry = GameEntry.objects.select_for_update().get(pk=attempt.game_entry_id)
        entry.status = EntryStatus.COMPLETED
        entry.completed_at = now
        entry.save(update_fields=["status", "completed_at"])

        is_new_best = False
        if not is_suspicious:
            existing_best = LeaderboardScore.objects.select_for_update().filter(player=player).first()
            if not existing_best:
                LeaderboardScore.objects.create(
                    player=player,
                    best_attempt=attempt,
                    best_time_ms=reaction_ms,
                    best_difference_ms=reaction_ms,
                    is_flagged=False,
                    achieved_at=now,
                )
                is_new_best = True
            elif existing_best.is_flagged or reaction_ms < existing_best.best_time_ms:
                existing_best.best_attempt = attempt
                existing_best.best_time_ms = reaction_ms
                existing_best.best_difference_ms = reaction_ms
                existing_best.is_flagged = False
                existing_best.achieved_at = now
                existing_best.save(
                    update_fields=[
                        "best_attempt",
                        "best_time_ms",
                        "best_difference_ms",
                        "is_flagged",
                        "achieved_at",
                        "updated_at",
                    ]
                )
                is_new_best = True

    return Response(
        {
            "detail": (
                "Score flagged for admin review (unusually fast)."
                if is_suspicious
                else f"Reaction time recorded: {reaction_ms} ms!"
            ),
            "is_new_best": is_new_best,
            "attempt": _serialize_attempt(attempt),
            "status": _timer_status_payload(player),
        }
    )


@api_view(["GET"])
@permission_classes([AllowAny])
def leaderboard_list(request):
    qs = (
        LeaderboardScore.objects.filter(is_flagged=False)
        .select_related("player")
        .order_by("best_time_ms", "achieved_at", "player_id")
    )
    paginator = PageNumberPagination()
    try:
        paginator.page_size = min(max(1, int(request.query_params.get("page_size", 25))), 100)
    except (TypeError, ValueError):
        paginator.page_size = 25
    page = paginator.paginate_queryset(qs, request)

    current_page = paginator.page.number
    page_size = paginator.get_page_size(request) or 25
    start_rank = (current_page - 1) * page_size + 1

    results = []
    for idx, entry in enumerate(page):
        results.append(
            {
                "rank": start_rank + idx,
                "player_code": entry.player.player_code,
                "display_name": entry.player.public_display_name,
                "reaction_ms": entry.best_time_ms,
                "best_time_ms": entry.best_time_ms,
                "best_time_seconds": f"{entry.best_time_ms / 1000:.3f}",
                "achieved_at": entry.achieved_at,
            }
        )

    player = get_optional_request_player(request)
    my_standing = None
    if player:
        my_score = LeaderboardScore.objects.filter(player=player, is_flagged=False).first()
        if my_score:
            my_standing = {
                "rank": compute_reaction_rank(player.id),
                "display_name": player.public_display_name,
                "reaction_ms": my_score.best_time_ms,
                "best_time_seconds": f"{my_score.best_time_ms / 1000:.3f}",
            }

    response = paginator.get_paginated_response(results)
    response.data["my_standing"] = my_standing
    return response


@api_view(["POST"])
@permission_classes([IsAdminUser])
def admin_toggle_flag_score(request, score_id: int):
    score = LeaderboardScore.objects.select_related("player").filter(pk=score_id).first()
    if not score:
        return Response({"detail": "Leaderboard score not found."}, status=404)
    score.is_flagged = not score.is_flagged
    score.save(update_fields=["is_flagged", "updated_at"])
    log_admin_action(
        request,
        action="LEADERBOARD_FLAG_TOGGLED",
        target_model="LeaderboardScore",
        target_id=str(score.id),
        details={"player_code": score.player.player_code, "is_flagged": score.is_flagged},
    )
    return Response(
        {
            "id": score.id,
            "is_flagged": score.is_flagged,
            "detail": "Score flagged (removed from public leaderboard)." if score.is_flagged else "Score unflagged (restored to leaderboard).",
        }
    )

from datetime import timedelta
from decimal import Decimal
from django.db import transaction
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny, IsAdminUser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from arcade.auth import get_request_player
from arcade.models import (
    ArcadeConfig,
    Coupon,
    CouponStatus,
    DontTapRedAttempt,
    EntryStatus,
    GameEntry,
    GameType,
    Reward,
    RewardStatus,
)
from arcade.services.audit_service import log_admin_action
from arcade.services.config_service import ensure_game_available


class RedGameThrottle(ScopedRateThrottle):
    scope = "game_action"


def _serialize_red_attempt(attempt: DontTapRedAttempt, reward: Reward | None = None) -> dict:
    r = reward if reward is not None else getattr(attempt, "reward", None)
    return {
        "attempt_id": attempt.id,
        "score": attempt.score,
        "hit_red": attempt.hit_red,
        "duration_ms": attempt.duration_ms,
        "status": attempt.status,
        "is_valid": attempt.is_valid,
        "started_at": attempt.started_at,
        "completed_at": attempt.completed_at,
        "reward": {
            "id": r.id,
            "reward_type": r.reward_type,
            "title": r.title,
            "chikki_value": str(r.chikki_value),
            "status": r.status,
            "coupon_code": r.coupon.code if r.coupon else None,
        }
        if r
        else None,
    }


@api_view(["GET"])
@permission_classes([AllowAny])
def red_status(request):
    player = get_request_player(request)
    config = ArcadeConfig.get_solo()

    open_attempt = (
        DontTapRedAttempt.objects.filter(player=player, status="IN_PROGRESS")
        .order_by("-started_at")
        .first()
    )
    active_entry = (
        GameEntry.objects.filter(
            player=player,
            game_type=GameType.DONT_TAP_RED,
            status__in=[EntryStatus.ACTIVE, EntryStatus.IN_PROGRESS],
        )
        .order_by("created_at")
        .first()
    )
    history = (
        DontTapRedAttempt.objects.filter(player=player, status="COMPLETED")
        .select_related("reward__coupon")
        .order_by("-completed_at")[:10]
    )
    existing_chikki = Reward.objects.filter(
        player=player,
        source_game=GameType.DONT_TAP_RED,
        status__in=[RewardStatus.ISSUED, RewardStatus.REDEEMED],
    ).select_related("coupon").first()

    return Response(
        {
            "has_playable_entry": bool(active_entry),
            "duration_seconds": config.dont_tap_red_duration_seconds,
            "tiers": {
                "20": config.red_tier_20_min,
                "10": config.red_tier_10_min,
                "5": config.red_tier_5_min,
            },
            "chikki_stock": {
                "20": config.chikki_stock_20,
                "10": config.chikki_stock_10,
                "5": config.chikki_stock_5,
                "total": config.chikki_stock_20 + config.chikki_stock_10 + config.chikki_stock_5,
            },
            "already_won_chikki": bool(existing_chikki),
            "claimed_chikki": {
                "title": existing_chikki.title,
                "status": existing_chikki.status,
                "coupon_code": existing_chikki.coupon.code if existing_chikki.coupon else None,
            }
            if existing_chikki
            else None,
            "open_attempt": _serialize_red_attempt(open_attempt) if open_attempt else None,
            "history": [_serialize_red_attempt(a) for a in history],
        }
    )


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([RedGameThrottle])
def red_start(request):
    player = get_request_player(request)
    config = ArcadeConfig.get_solo()
    ensure_game_available(config, GameType.DONT_TAP_RED)

    with transaction.atomic():
        open_attempt = (
            DontTapRedAttempt.objects.select_for_update()
            .filter(player=player, status="IN_PROGRESS")
            .first()
        )
        if open_attempt:
            return Response(
                {
                    "detail": "Resuming your Don't Tap Red game.",
                    "duration_seconds": config.dont_tap_red_duration_seconds,
                    "attempt": _serialize_red_attempt(open_attempt),
                }
            )

        entry = (
            GameEntry.objects.select_for_update()
            .filter(
                player=player,
                game_type=GameType.DONT_TAP_RED,
                status=EntryStatus.ACTIVE,
                attempts_used=0,
            )
            .order_by("created_at")
            .first()
        )
        if not entry:
            return Response(
                {"detail": "No unlocked Don't Tap Red entry found. Pay ₹5 via UPI QR and tap 'I'VE PAID – START GAME'."},
                status=status.HTTP_403_FORBIDDEN,
            )

        attempt = DontTapRedAttempt.objects.create(
            game_entry=entry,
            player=player,
            status="IN_PROGRESS",
        )
        entry.status = EntryStatus.IN_PROGRESS
        entry.save(update_fields=["status"])

    return Response(
        {
            "detail": "Tap GREEN targets fast — NEVER tap RED!",
            "duration_seconds": config.dont_tap_red_duration_seconds,
            "attempt": _serialize_red_attempt(attempt),
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([RedGameThrottle])
def red_finish(request):
    player = get_request_player(request)
    attempt_id = request.data.get("attempt_id")
    hit_red = bool(request.data.get("hit_red", False))

    try:
        submitted_score = max(0, int(request.data.get("score", 0)))
    except (TypeError, ValueError):
        return Response({"detail": "Invalid score."}, status=status.HTTP_400_BAD_REQUEST)

    prize_message = ""

    with transaction.atomic():
        qs = DontTapRedAttempt.objects.select_for_update().select_related("game_entry")
        if attempt_id:
            attempt = qs.filter(pk=attempt_id, player=player).first()
        else:
            attempt = qs.filter(player=player, status="IN_PROGRESS").order_by("-started_at").first()

        if not attempt:
            return Response({"detail": "Game attempt not found."}, status=status.HTTP_404_NOT_FOUND)

        if attempt.status == "COMPLETED":
            return Response(
                {"detail": "This game attempt has already been submitted."},
                status=status.HTTP_409_CONFLICT,
            )

        now = timezone.now()
        elapsed_ms = max(200, int(round((now - attempt.started_at).total_seconds() * 1000)))
        config = ArcadeConfig.objects.select_for_update().get(pk=1)
        max_allowed_ms = (config.dont_tap_red_duration_seconds + 10) * 1000

        # Server-side plausibility validation (supports rapid 10s two-thumb tapping up to 14/sec)
        max_plausible_score = int((min(elapsed_ms, max_allowed_ms) / 1000.0) * 14) + 10
        is_valid = True
        if submitted_score > max_plausible_score or submitted_score > 300:
            is_valid = False
            submitted_score = min(submitted_score, max_plausible_score)

        attempt.score = submitted_score
        attempt.hit_red = hit_red
        attempt.duration_ms = elapsed_ms
        attempt.status = "COMPLETED"
        attempt.is_valid = is_valid
        attempt.completed_at = now
        attempt.save(
            update_fields=["score", "hit_red", "duration_ms", "status", "is_valid", "completed_at"]
        )

        entry = GameEntry.objects.select_for_update().get(pk=attempt.game_entry_id)
        entry.attempts_used = 1
        entry.status = EntryStatus.COMPLETED
        entry.completed_at = now
        entry.save(update_fields=["attempts_used", "status", "completed_at"])

        # Chikki prize evaluation
        reward_obj = None
        if not is_valid:
            prize_message = "Score validation failed; no prize issued."
        else:
            # Lock player's existing rewards to prevent concurrent double-claims
            already_won = (
                Reward.objects.select_for_update()
                .filter(
                    player=player,
                    source_game=GameType.DONT_TAP_RED,
                    status__in=[RewardStatus.ISSUED, RewardStatus.REDEEMED],
                )
                .exists()
            )

            # Determine highest qualifying tier
            tiers_ordered = [
                (config.red_tier_20_min, "CHIKKI_20", "₹20 Chikki Prize", Decimal("20.00"), "chikki_stock_20"),
                (config.red_tier_10_min, "CHIKKI_10", "₹10 Chikki Prize", Decimal("10.00"), "chikki_stock_10"),
                (config.red_tier_5_min, "CHIKKI_5", "₹5 Chikki Prize", Decimal("5.00"), "chikki_stock_5"),
            ]
            qualifying_tiers = [t for t in tiers_ordered if submitted_score >= t[0]]

            if not qualifying_tiers:
                prize_message = f"Score {submitted_score} — reach {config.red_tier_5_min}+ points to win a Chikki!"
            elif already_won:
                prize_message = "Great score! You have already claimed your maximum 1 Chikki prize for this event."
            else:
                # Award highest available tier (falls back to next lower qualifying tier if exhausted)
                awarded_tier = None
                for tier in qualifying_tiers:
                    if getattr(config, tier[4]) > 0:
                        awarded_tier = tier
                        break

                if awarded_tier:
                    _, r_type, r_title, chikki_val, stock_field = awarded_tier
                    setattr(config, stock_field, getattr(config, stock_field) - 1)
                    config.save(update_fields=[stock_field, "updated_at"])

                    coupon = Coupon.objects.create(
                        player=player,
                        source_game=GameType.DONT_TAP_RED,
                        title=r_title,
                        description="Show this claim code at the Fresh Bites stall to collect your Chikki!",
                        reward_value=chikki_val,
                        status=CouponStatus.ACTIVE,
                        expires_at=now + timedelta(hours=72),
                    )
                    reward_obj = Reward.objects.create(
                        player=player,
                        source_game=GameType.DONT_TAP_RED,
                        red_attempt=attempt,
                        coupon=coupon,
                        reward_type=r_type,
                        title=r_title,
                        chikki_value=chikki_val,
                        status=RewardStatus.ISSUED,
                    )
                    prize_message = f"Awesome! You won a {r_title}! Show claim code {coupon.code} at the stall."
                else:
                    prize_message = "All Chikki prizes in your qualifying tiers are currently out of stock. Check back after admin restocks!"

    return Response(
        {
            "detail": prize_message or f"Game over! Score: {attempt.score}",
            "prize_message": prize_message,
            "result": _serialize_red_attempt(attempt, reward_obj),
        }
    )


@api_view(["POST"])
@permission_classes([IsAdminUser])
def admin_collect_reward(request, reward_id: int):
    with transaction.atomic():
        reward = Reward.objects.select_for_update(of=("self",)).select_related("player", "coupon").filter(pk=reward_id).first()
        if not reward:
            return Response({"detail": "Prize record not found."}, status=404)
        if reward.status == RewardStatus.REDEEMED:
            return Response({"detail": "This Chikki/prize has already been marked collected."}, status=409)
        if reward.status == RewardStatus.OUT_OF_STOCK:
            return Response({"detail": "Cannot collect an out-of-stock record."}, status=400)

        now = timezone.now()
        reward.status = RewardStatus.REDEEMED
        reward.collected_at = now
        reward.collected_by_admin = request.user
        reward.save(update_fields=["status", "collected_at", "collected_by_admin"])

        if reward.coupon and reward.coupon.status != CouponStatus.REDEEMED:
            reward.coupon.status = CouponStatus.REDEEMED
            reward.coupon.save(update_fields=["status"])

        log_admin_action(
            request,
            action="PRIZE_COLLECTED",
            target_model="Reward",
            target_id=str(reward.id),
            details={
                "player_code": reward.player.player_code,
                "title": reward.title,
                "coupon_code": reward.coupon.code if reward.coupon else None,
            },
        )

    return Response({"detail": f"Marked '{reward.title}' for {reward.player.public_display_name} as Collected!"})

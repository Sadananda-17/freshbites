from django.conf import settings
from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from arcade.auth import get_optional_request_player, get_request_player, issue_player_token
from arcade.models import (
    ArcadeConfig,
    Coupon,
    DontTapRedAttempt,
    GameEntry,
    LeaderboardScore,
    Payment,
    Player,
    Registration,
    Reward,
    SpinResult,
    TimerAttempt,
)
from arcade.serializers.payment import GameEntrySummarySerializer, PaymentSerializer
from arcade.serializers.player import (
    PlayerRegistrationSerializer,
    PlayerResumeSerializer,
    PlayerSelfSerializer,
)


class RegisterThrottle(ScopedRateThrottle):
    scope = "register"


def compute_reaction_rank(player_id: int) -> int | None:
    score = LeaderboardScore.objects.filter(player_id=player_id, is_flagged=False).first()
    if not score:
        return None
    better = LeaderboardScore.objects.filter(
        is_flagged=False,
        best_time_ms__lt=score.best_time_ms,
    ).count()
    tied_earlier = LeaderboardScore.objects.filter(
        is_flagged=False,
        best_time_ms=score.best_time_ms,
        achieved_at__lt=score.achieved_at,
    ).count()
    tied_same_id = LeaderboardScore.objects.filter(
        is_flagged=False,
        best_time_ms=score.best_time_ms,
        achieved_at=score.achieved_at,
        player_id__lt=player_id,
    ).count()
    return better + tied_earlier + tied_same_id + 1


def _build_player_dashboard_payload(player: Player) -> dict:
    payments = (
        Payment.objects.filter(player=player)
        .select_related("game_entry")
        .order_by("-submitted_at")[:25]
    )
    entries = GameEntry.objects.filter(player=player).order_by("-created_at")[:25]
    coupons = Coupon.objects.filter(player=player).order_by("-created_at")[:25]
    rewards = Reward.objects.filter(player=player).select_related("coupon").order_by("-issued_at")[:25]
    timer_results = TimerAttempt.objects.filter(player=player).order_by("-started_at")[:10]
    spin_results = SpinResult.objects.filter(player=player).select_related("coupon").order_by("-spun_at")[:10]
    red_results = DontTapRedAttempt.objects.filter(player=player, status="COMPLETED").order_by("-completed_at")[:10]

    best_score = LeaderboardScore.objects.filter(player=player, is_flagged=False).first()
    rank = compute_reaction_rank(player.id) if best_score else None
    best_red = DontTapRedAttempt.objects.filter(player=player, status="COMPLETED").order_by("-score").first()

    return {
        "player": PlayerSelfSerializer(player).data,
        "payments": PaymentSerializer(payments, many=True).data,
        "entries": GameEntrySummarySerializer(entries, many=True).data,
        "coupons": [
            {
                "code": c.code,
                "source_game": c.source_game,
                "title": c.title,
                "description": c.description,
                "discount_percent": c.discount_percent,
                "original_price": str(c.original_price) if c.original_price is not None else None,
                "final_price": str(c.final_price) if c.final_price is not None else None,
                "reward_value": str(c.reward_value) if c.reward_value is not None else None,
                "status": c.status,
                "expires_at": c.expires_at,
                "created_at": c.created_at,
            }
            for c in coupons
        ],
        "rewards": [
            {
                "id": r.id,
                "source_game": r.source_game,
                "reward_type": r.reward_type,
                "title": r.title,
                "chikki_value": str(r.chikki_value),
                "status": r.status,
                "coupon_code": r.coupon.code if r.coupon else None,
                "issued_at": r.issued_at,
                "collected_at": r.collected_at,
            }
            for r in rewards
        ],
        "recent_results": {
            "reaction_attempts": [
                {
                    "id": t.id,
                    "reaction_time_ms": t.reaction_time_ms,
                    "is_false_start": t.is_false_start,
                    "is_suspicious": t.is_suspicious,
                    "started_at": t.started_at,
                }
                for t in timer_results
            ],
            "spins": [
                {
                    "id": s.id,
                    "prize_label": s.prize_label,
                    "is_win": s.is_win,
                    "is_milestone_win": s.is_milestone_win,
                    "coupon_code": s.coupon.code if s.coupon else None,
                    "spun_at": s.spun_at,
                }
                for s in spin_results
            ],
            "dont_tap_red": [
                {
                    "id": r.id,
                    "score": r.score,
                    "hit_red": r.hit_red,
                    "completed_at": r.completed_at,
                }
                for r in red_results
            ],
        },
        "stats": {
            "reaction_attempts_count": TimerAttempt.objects.filter(player=player).count(),
            "best_reaction_ms": best_score.best_time_ms if best_score else None,
            "current_rank": rank,
            "spins_count": SpinResult.objects.filter(player=player).count(),
            "red_attempts_count": DontTapRedAttempt.objects.filter(player=player, status="COMPLETED").count(),
            "best_red_score": best_red.score if best_red else None,
        },
    }


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([RegisterThrottle])
def register_player(request):
    # Prevent duplicate registration on page refresh / repeat submission from same browser
    existing_token_player = get_optional_request_player(request)
    if existing_token_player:
        payload = _build_player_dashboard_payload(existing_token_player)
        payload["player_token"] = issue_player_token(existing_token_player)
        payload["resumed_existing"] = True
        return Response(payload, status=status.HTTP_200_OK)

    serializer = PlayerRegistrationSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    browser_key = (data.get("browser_key") or "").strip()[:64] or None

    if browser_key:
        existing_browser_player = Player.objects.filter(browser_key=browser_key, is_active=True).first()
        if existing_browser_player:
            payload = _build_player_dashboard_payload(existing_browser_player)
            payload["player_token"] = issue_player_token(existing_browser_player)
            payload["resumed_existing"] = True
            return Response(payload, status=status.HTTP_200_OK)

    config = ArcadeConfig.get_solo()
    event_code = config.event_code or getattr(settings, "EVENT_CODE", "FRESH_BITES_2026")
    display_name = data["resolved_name"]

    try:
        with transaction.atomic():
            player = Player.objects.create(
                full_name=display_name,
                nickname=display_name,
                mobile_number=None,
                browser_key=browser_key,
            )
            Registration.objects.create(player=player, event_code=event_code)
    except IntegrityError:
        return Response(
            {"detail": "Could not complete registration. Please try again."},
            status=status.HTTP_409_CONFLICT,
        )

    token = issue_player_token(player)
    payload = _build_player_dashboard_payload(player)
    payload["player_token"] = token
    return Response(payload, status=status.HTTP_201_CREATED)


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([RegisterThrottle])
def resume_player(request):
    serializer = PlayerResumeSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    code = serializer.validated_data["player_code"]

    player = Player.objects.filter(player_code=code, is_active=True).first()
    if not player:
        return Response(
            {"detail": "Player ID not found. Check your Player ID (e.g. FB-XXXXXX) or register as a new player."},
            status=status.HTTP_404_NOT_FOUND,
        )

    token = issue_player_token(player)
    payload = _build_player_dashboard_payload(player)
    payload["player_token"] = token
    return Response(payload, status=status.HTTP_200_OK)


@api_view(["GET"])
@permission_classes([AllowAny])
def player_me(request):
    player = get_request_player(request)
    return Response(_build_player_dashboard_payload(player))

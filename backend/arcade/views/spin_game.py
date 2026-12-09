import secrets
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
    CouponRedemption,
    CouponStatus,
    EntryStatus,
    GameEntry,
    GameType,
    Reward,
    RewardStatus,
    SpinPrize,
    SpinResult,
)
from arcade.services.audit_service import log_admin_action
from arcade.services.config_service import ensure_game_available


class SpinThrottle(ScopedRateThrottle):
    scope = "game_action"


def _select_normal_prize(prizes: list[SpinPrize]) -> SpinPrize:
    """Select among normal (non-milestone-only) active slots with varied weights."""
    eligible = [
        p
        for p in prizes
        if p.is_active
        and not p.is_milestone_only
        and p.probability_weight > 0
        and (not p.is_winning_prize or p.remaining_stock > 0)
    ]
    if not eligible:
        eligible = [p for p in prizes if p.is_active and not p.is_winning_prize]
    if not eligible:
        raise RuntimeError("No eligible spin slots configured.")

    total_weight = sum(max(1, p.probability_weight) for p in eligible)
    pick = secrets.randbelow(total_weight)
    cumulative = 0
    for prize in eligible:
        cumulative += max(1, prize.probability_weight)
        if pick < cumulative:
            return prize
    return eligible[-1]


def _serialize_spin_result(s: SpinResult) -> dict:
    c = s.coupon
    orig = c.original_price if c else s.prize.original_price
    win = c.final_price if c else s.prize.combo_price
    savings = (orig - win) if (orig is not None and win is not None) else None
    return {
        "id": s.id,
        "slot_number": s.slot_number,
        "prize_label": s.prize_label,
        "is_win": s.is_win,
        "global_spin_number": s.global_spin_number,
        "is_milestone_win": s.is_milestone_win,
        "original_price": str(orig) if orig is not None else None,
        "winning_price": str(win) if win is not None else None,
        "savings": str(savings) if savings is not None else None,
        "spun_at": s.spun_at,
        "coupon": {
            "code": c.code,
            "title": c.title,
            "original_price": str(c.original_price) if c.original_price is not None else None,
            "final_price": str(c.final_price) if c.final_price is not None else None,
            "status": c.status,
            "expires_at": c.expires_at,
        }
        if c
        else None,
    }


@api_view(["GET"])
@permission_classes([AllowAny])
def spin_status(request):
    player = get_request_player(request)
    config = ArcadeConfig.get_solo()
    active_entry = (
        GameEntry.objects.filter(
            player=player,
            game_type=GameType.SPIN_AND_WIN,
            status=EntryStatus.ACTIVE,
            attempts_used=0,
        )
        .order_by("created_at")
        .first()
    )
    spins = (
        SpinResult.objects.filter(player=player)
        .select_related("coupon", "prize")
        .order_by("-spun_at")
    )
    slots = list(
        SpinPrize.objects.filter(is_active=True)
        .order_by("slot_number")
        .values(
            "slot_number",
            "label",
            "is_winning_prize",
            "is_milestone_only",
            "discount_percent",
            "original_price",
            "combo_price",
            "remaining_stock",
        )
    )
    interval = config.free_juice_milestone_interval or 100
    next_milestone = ((config.global_spin_counter // interval) + 1) * interval

    return Response(
        {
            "has_playable_entry": bool(active_entry),
            "active_entry_id": active_entry.id if active_entry else None,
            "spins_used": spins.count(),
            "global_spin_counter": config.global_spin_counter,
            "next_free_juice_spin": next_milestone,
            "free_juice_stock": config.free_juice_stock,
            "slots": slots,
            "history": [_serialize_spin_result(s) for s in spins],
        }
    )


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([SpinThrottle])
def play_spin(request):
    player = get_request_player(request)
    config_check = ArcadeConfig.get_solo()
    ensure_game_available(config_check, GameType.SPIN_AND_WIN)

    milestone_unavailable_note = ""

    with transaction.atomic():
        config = ArcadeConfig.objects.select_for_update().get(pk=1)
        entry = (
            GameEntry.objects.select_for_update()
            .filter(
                player=player,
                game_type=GameType.SPIN_AND_WIN,
                status=EntryStatus.ACTIVE,
                attempts_used=0,
            )
            .order_by("created_at")
            .first()
        )
        if not entry:
            return Response(
                {"detail": "No unlocked Spin It & Save It entry found. Pay ₹5 via UPI QR and tap 'I'VE PAID – START GAME'."},
                status=status.HTTP_403_FORBIDDEN,
            )

        prizes = list(SpinPrize.objects.select_for_update().order_by("slot_number"))
        config.global_spin_counter += 1
        spin_num = config.global_spin_counter
        interval = config.free_juice_milestone_interval or 100
        is_milestone_spin = interval > 0 and (spin_num % interval == 0)

        is_milestone_win = False
        milestone_slot = next((p for p in prizes if p.is_milestone_only and p.is_active), None)

        if is_milestone_spin and milestone_slot:
            if config.free_juice_stock > 0:
                config.free_juice_stock -= 1
                selected = milestone_slot
                is_milestone_win = True
            else:
                # Stock exhausted — never promise an unredeemable Free Juice reward
                milestone_unavailable_note = "100th-spin Free Juice milestone stock is currently exhausted."
                selected = _select_normal_prize(prizes)
        else:
            selected = _select_normal_prize(prizes)

        config.save(update_fields=["global_spin_counter", "free_juice_stock", "updated_at"])

        now = timezone.now()
        coupon = None
        if selected.is_winning_prize:
            if selected.remaining_stock > 0:
                selected.remaining_stock -= 1
                selected.save(update_fields=["remaining_stock", "updated_at"])

            coupon = Coupon.objects.create(
                player=player,
                source_game=GameType.SPIN_AND_WIN,
                title=selected.label,
                description="Show this coupon code at the Fresh Bites stall counter to claim your offer.",
                discount_percent=selected.discount_percent,
                original_price=selected.original_price,
                final_price=selected.combo_price,
                reward_value=selected.savings_amount,
                status=CouponStatus.ACTIVE,
                expires_at=now + timedelta(hours=selected.coupon_expiry_hours or 72),
            )

            if is_milestone_win:
                Reward.objects.create(
                    player=player,
                    source_game=GameType.SPIN_AND_WIN,
                    coupon=coupon,
                    reward_type="FREE_JUICE",
                    title="FREE JUICE – SPECIAL MILESTONE",
                    chikki_value=Decimal("30.00"),
                    status=RewardStatus.ISSUED,
                )

        spin_result = SpinResult.objects.create(
            game_entry=entry,
            player=player,
            prize=selected,
            slot_number=selected.slot_number,
            prize_label=selected.label,
            is_win=selected.is_winning_prize,
            global_spin_number=spin_num,
            is_milestone_win=is_milestone_win,
            coupon=coupon,
        )

        entry.attempts_used = 1
        entry.status = EntryStatus.COMPLETED
        entry.completed_at = now
        entry.save(update_fields=["attempts_used", "status", "completed_at"])

    payload = _serialize_spin_result(spin_result)
    payload["milestone_unavailable_note"] = milestone_unavailable_note
    return Response(
        {
            "detail": "Spin completed!",
            "result": payload,
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(["POST"])
@permission_classes([IsAdminUser])
def admin_redeem_coupon(request):
    code = (request.data.get("code") or "").strip().upper()
    notes = (request.data.get("notes") or "").strip()[:255]
    if not code:
        return Response({"detail": "Coupon code is required."}, status=status.HTTP_400_BAD_REQUEST)

    with transaction.atomic():
        coupon = Coupon.objects.select_for_update().select_related("player").filter(code=code).first()
        if not coupon:
            return Response({"detail": "Coupon code not found."}, status=status.HTTP_404_NOT_FOUND)

        if coupon.status == CouponStatus.REDEEMED or hasattr(coupon, "redemption"):
            return Response(
                {"detail": "This coupon has already been redeemed. Reuse is not allowed."},
                status=status.HTTP_409_CONFLICT,
            )

        if coupon.status == CouponStatus.CANCELLED:
            return Response({"detail": "This coupon is cancelled."}, status=status.HTTP_400_BAD_REQUEST)

        now = timezone.now()
        if coupon.expires_at and now > coupon.expires_at:
            coupon.status = CouponStatus.EXPIRED
            coupon.save(update_fields=["status"])
            return Response({"detail": "This coupon has expired."}, status=status.HTTP_400_BAD_REQUEST)

        coupon.status = CouponStatus.REDEEMED
        coupon.save(update_fields=["status"])

        redemption = CouponRedemption.objects.create(
            coupon=coupon,
            redeemed_by_admin=request.user,
            notes=notes,
        )

        Reward.objects.filter(coupon=coupon).update(
            status=RewardStatus.REDEEMED,
            collected_at=now,
            collected_by_admin=request.user,
        )

        log_admin_action(
            request,
            action="COUPON_REDEEMED",
            target_model="Coupon",
            target_id=coupon.code,
            details={
                "player_code": coupon.player.player_code,
                "title": coupon.title,
                "source_game": coupon.source_game,
                "notes": notes,
            },
        )

    return Response(
        {
            "detail": f"Coupon {coupon.code} redeemed successfully.",
            "coupon": {
                "code": coupon.code,
                "title": coupon.title,
                "source_game": coupon.source_game,
                "status": coupon.status,
                "player_code": coupon.player.player_code,
                "player_name": coupon.player.public_display_name,
                "redeemed_at": redemption.redeemed_at,
            },
        }
    )

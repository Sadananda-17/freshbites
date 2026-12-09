from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response

from arcade.models import EntryStatus, GameEntry, GameType, Payment, PaymentStatus
from arcade.services.audit_service import log_admin_action


def _max_attempts_for_game(game_type: str) -> int:
    if game_type == GameType.BEAT_THE_TIMER:
        return 3
    return 1


def _serialize_admin_payment(p: Payment) -> dict:
    return {
        "id": p.id,
        "player": {
            "id": p.player_id,
            "player_code": p.player.player_code,
            "full_name": p.player.full_name,
            "nickname": p.player.nickname,
            "mobile_number": p.player.mobile_number,
        },
        "game_type": p.game_type,
        "game_label": p.get_game_type_display(),
        "amount": str(p.amount),
        "upi_reference": p.upi_reference,
        "is_self_declared": p.is_self_declared,
        "declaration_note": p.declaration_note,
        "status": p.status,
        "rejection_reason": p.rejection_reason,
        "submitted_at": p.submitted_at,
        "verified_at": p.verified_at,
        "verified_by": p.verified_by.username if p.verified_by else None,
        "game_entry_id": p.game_entry.id if hasattr(p, "game_entry") else None,
    }


@api_view(["GET"])
@permission_classes([IsAdminUser])
def admin_list_payments(request):
    qs = Payment.objects.select_related("player", "verified_by", "game_entry").order_by("-submitted_at")

    status_filter = (request.query_params.get("status") or "").strip().upper()
    if status_filter in PaymentStatus.values:
        qs = qs.filter(status=status_filter)

    game_filter = (request.query_params.get("game_type") or "").strip().upper()
    if game_filter in GameType.values:
        qs = qs.filter(game_type=game_filter)

    search = (request.query_params.get("search") or "").strip()
    if search:
        qs = qs.filter(
            Q(upi_reference__icontains=search)
            | Q(player__player_code__icontains=search)
            | Q(player__full_name__icontains=search)
            | Q(player__mobile_number__icontains=search)
            | Q(player__nickname__icontains=search)
        )

    paginator = PageNumberPagination()
    paginator.page_size = min(int(request.query_params.get("page_size", 25)), 100)
    page = paginator.paginate_queryset(qs, request)
    return paginator.get_paginated_response([_serialize_admin_payment(p) for p in page])


@api_view(["POST"])
@permission_classes([IsAdminUser])
def admin_verify_payment(request, payment_id: int):
    with transaction.atomic():
        payment = (
            Payment.objects.select_for_update()
            .select_related("player")
            .filter(pk=payment_id)
            .first()
        )
        if not payment:
            return Response({"detail": "Payment not found."}, status=status.HTTP_404_NOT_FOUND)

        if payment.status != PaymentStatus.PENDING:
            return Response(
                {"detail": f"Payment is already {payment.status}. Duplicate approvals are blocked."},
                status=status.HTTP_409_CONFLICT,
            )

        payment.status = PaymentStatus.VERIFIED
        payment.verified_at = timezone.now()
        payment.verified_by = request.user
        payment.rejection_reason = ""
        payment.save(update_fields=["status", "verified_at", "verified_by", "rejection_reason"])

        entry = GameEntry.objects.create(
            player=payment.player,
            payment=payment,
            game_type=payment.game_type,
            status=EntryStatus.ACTIVE,
            max_attempts=_max_attempts_for_game(payment.game_type),
            attempts_used=0,
        )

        log_admin_action(
            request,
            action="PAYMENT_VERIFIED",
            target_model="Payment",
            target_id=str(payment.pk),
            details={
                "player_code": payment.player.player_code,
                "upi_reference": payment.upi_reference,
                "game_type": payment.game_type,
                "amount": str(payment.amount),
                "game_entry_id": entry.pk,
            },
        )

    return Response(
        {
            "detail": "Payment verified and game unlocked for player.",
            "payment": _serialize_admin_payment(payment),
        }
    )


@api_view(["POST"])
@permission_classes([IsAdminUser])
def admin_reject_payment(request, payment_id: int):
    reason = (request.data.get("reason") or "UPI reference not found in statement.").strip()[:255]

    with transaction.atomic():
        payment = (
            Payment.objects.select_for_update()
            .select_related("player")
            .filter(pk=payment_id)
            .first()
        )
        if not payment:
            return Response({"detail": "Payment not found."}, status=status.HTTP_404_NOT_FOUND)

        if payment.status != PaymentStatus.PENDING:
            return Response(
                {"detail": f"Payment is already {payment.status}."},
                status=status.HTTP_409_CONFLICT,
            )

        payment.status = PaymentStatus.REJECTED
        payment.verified_at = timezone.now()
        payment.verified_by = request.user
        payment.rejection_reason = reason
        payment.save(update_fields=["status", "verified_at", "verified_by", "rejection_reason"])

        log_admin_action(
            request,
            action="PAYMENT_REJECTED",
            target_model="Payment",
            target_id=str(payment.pk),
            details={
                "player_code": payment.player.player_code,
                "upi_reference": payment.upi_reference,
                "reason": reason,
            },
        )

    return Response(
        {
            "detail": "Payment marked as REJECTED.",
            "payment": _serialize_admin_payment(payment),
        }
    )


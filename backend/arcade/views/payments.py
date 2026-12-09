from django.db import IntegrityError, transaction
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle

from arcade.auth import get_request_player
from arcade.models import ArcadeConfig, EntryStatus, GameEntry, Payment, PaymentStatus
from arcade.serializers.payment import GameEntrySummarySerializer, PaymentDeclareSerializer, PaymentSerializer
from arcade.services.config_service import ensure_game_available


class PaymentSubmitThrottle(ScopedRateThrottle):
    scope = "payment_submit"


@api_view(["POST"])
@permission_classes([AllowAny])
@throttle_classes([PaymentSubmitThrottle])
def submit_payment(request):
    """Create a self-declared ₹5 UPI payment record and immediately unlock one game entry."""
    player = get_request_player(request)
    serializer = PaymentDeclareSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    game_type = serializer.validated_data["game_type"]
    upi_reference = serializer.validated_data["upi_reference"] or None

    config = ArcadeConfig.get_solo()
    expected_amount = ensure_game_available(config, game_type)

    if upi_reference and Payment.objects.filter(upi_reference=upi_reference).exists():
        return Response(
            {"detail": "This UPI reference was already used. Leave reference blank or enter a new transaction reference."},
            status=status.HTTP_409_CONFLICT,
        )

    try:
        with transaction.atomic():
            # Prevent accidental double-pay declaration if player already has an unused entry ready
            existing_entry = (
                GameEntry.objects.select_for_update()
                .filter(
                    player=player,
                    game_type=game_type,
                    status=EntryStatus.ACTIVE,
                    attempts_used=0,
                )
                .order_by("created_at")
                .first()
            )
            if existing_entry:
                return Response(
                    {
                        "detail": "You already have an unlocked attempt ready for this game!",
                        "entry": GameEntrySummarySerializer(existing_entry).data,
                        "already_unlocked": True,
                    },
                    status=status.HTTP_200_OK,
                )

            payment = Payment.objects.create(
                player=player,
                game_type=game_type,
                amount=expected_amount,
                upi_reference=upi_reference,
                is_self_declared=True,
                declaration_note="Self-declared UPI payment (unverified static QR)",
                status=PaymentStatus.DECLARED,
            )
            entry = GameEntry.objects.create(
                player=player,
                payment=payment,
                game_type=game_type,
                status=EntryStatus.ACTIVE,
                max_attempts=1,
                attempts_used=0,
            )
    except IntegrityError:
        return Response(
            {"detail": "Duplicate UPI reference detected."},
            status=status.HTTP_409_CONFLICT,
        )

    return Response(
        {
            "detail": "Payment declaration recorded. Your game attempt is unlocked!",
            "payment": PaymentSerializer(payment).data,
            "entry": GameEntrySummarySerializer(entry).data,
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(["GET"])
@permission_classes([AllowAny])
def my_payments(request):
    player = get_request_player(request)
    payments = (
        Payment.objects.filter(player=player)
        .select_related("game_entry")
        .order_by("-submitted_at")
    )
    return Response(PaymentSerializer(payments, many=True).data)

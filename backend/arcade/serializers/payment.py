import re
from rest_framework import serializers
from arcade.models import GameEntry, GameType, Payment


class PaymentDeclareSerializer(serializers.Serializer):
    game_type = serializers.ChoiceField(choices=GameType.choices)
    upi_reference = serializers.CharField(
        max_length=64,
        required=False,
        allow_blank=True,
        default="",
        trim_whitespace=True,
    )

    def validate_upi_reference(self, value: str) -> str:
        cleaned = re.sub(r"\s+", "", value or "").upper()
        if not cleaned:
            return ""
        if not re.fullmatch(r"[A-Z0-9._-]{4,40}", cleaned):
            raise serializers.ValidationError(
                "Optional UPI reference must be 4 to 40 letters or digits."
            )
        return cleaned


class GameEntrySummarySerializer(serializers.ModelSerializer):
    remaining_attempts = serializers.SerializerMethodField()

    class Meta:
        model = GameEntry
        fields = [
            "id",
            "game_type",
            "status",
            "max_attempts",
            "attempts_used",
            "remaining_attempts",
            "created_at",
            "completed_at",
        ]

    def get_remaining_attempts(self, obj: GameEntry) -> int:
        return max(0, obj.max_attempts - obj.attempts_used)


class PaymentSerializer(serializers.ModelSerializer):
    game_label = serializers.CharField(source="get_game_type_display", read_only=True)
    game_entry = GameEntrySummarySerializer(read_only=True)

    class Meta:
        model = Payment
        fields = [
            "id",
            "game_type",
            "game_label",
            "amount",
            "upi_reference",
            "is_self_declared",
            "declaration_note",
            "status",
            "submitted_at",
            "game_entry",
        ]

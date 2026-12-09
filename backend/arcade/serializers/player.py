from rest_framework import serializers
from arcade.models import Player, Registration


class PlayerRegistrationSerializer(serializers.Serializer):
    display_name = serializers.CharField(max_length=50, required=False, allow_blank=True, trim_whitespace=True)
    full_name = serializers.CharField(max_length=120, required=False, allow_blank=True, trim_whitespace=True)
    nickname = serializers.CharField(max_length=50, required=False, allow_blank=True, trim_whitespace=True)
    browser_key = serializers.CharField(max_length=64, required=False, allow_blank=True, default="", trim_whitespace=True)

    def validate(self, attrs):
        raw_name = (
            attrs.get("display_name")
            or attrs.get("nickname")
            or attrs.get("full_name")
            or ""
        )
        cleaned = " ".join(raw_name.split())
        if len(cleaned) < 2:
            raise serializers.ValidationError(
                {"display_name": "Please enter your display name or nickname (at least 2 characters)."}
            )
        attrs["resolved_name"] = cleaned[:50]
        return attrs


class PlayerResumeSerializer(serializers.Serializer):
    player_code = serializers.CharField(max_length=16, trim_whitespace=True)

    def validate_player_code(self, value: str) -> str:
        return value.strip().upper()


class PlayerSelfSerializer(serializers.ModelSerializer):
    public_display_name = serializers.ReadOnlyField()
    registered_at = serializers.SerializerMethodField()

    class Meta:
        model = Player
        fields = [
            "id",
            "player_code",
            "full_name",
            "nickname",
            "public_display_name",
            "created_at",
            "registered_at",
        ]

    def get_registered_at(self, obj: Player):
        reg = Registration.objects.filter(player=obj).order_by("-registered_at").first()
        return reg.registered_at if reg else obj.created_at

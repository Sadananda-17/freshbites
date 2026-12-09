import secrets
import re
from django.conf import settings
from django.db import models

_PLAYER_CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def normalize_mobile_number(raw: str | None) -> str | None:
    """Normalize optional mobile input to digits, or None if blank."""
    digits = re.sub(r"\D", "", raw or "")
    if not digits:
        return None
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    return digits


def generate_player_code() -> str:
    suffix = "".join(secrets.choice(_PLAYER_CODE_ALPHABET) for _ in range(6))
    return f"FB-{suffix}"


class Player(models.Model):
    player_code = models.CharField(max_length=16, unique=True, db_index=True, editable=False)
    full_name = models.CharField(max_length=120)
    mobile_number = models.CharField(
        max_length=15,
        unique=True,
        null=True,
        blank=True,
        db_index=True,
    )
    nickname = models.CharField(max_length=50, blank=True, default="")
    browser_key = models.CharField(max_length=64, null=True, blank=True, db_index=True)
    is_active = models.BooleanField(default=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["full_name"], name="idx_player_full_name"),
            models.Index(fields=["nickname"], name="idx_player_nickname"),
        ]

    def save(self, *args, **kwargs):
        self.mobile_number = normalize_mobile_number(self.mobile_number)
        if not self.nickname.strip() and self.full_name.strip():
            self.nickname = self.full_name.strip()[:50]
        if not self.player_code:
            for _ in range(10):
                candidate = generate_player_code()
                if not Player.objects.filter(player_code=candidate).exists():
                    self.player_code = candidate
                    break
            else:
                raise RuntimeError("Could not allocate unique player_code")
        super().save(*args, **kwargs)

    @property
    def public_display_name(self) -> str:
        if self.nickname.strip():
            return self.nickname.strip()
        if self.full_name.strip():
            return self.full_name.strip()
        return self.player_code

    @property
    def masked_mobile(self) -> str:
        if self.mobile_number and len(self.mobile_number) >= 4:
            return f"******{self.mobile_number[-4:]}"
        return "Not provided"

    def __str__(self) -> str:
        return f"{self.player_code} - {self.public_display_name}"


class Registration(models.Model):
    player = models.ForeignKey(Player, on_delete=models.CASCADE, related_name="registrations")
    event_code = models.CharField(
        max_length=40,
        default=getattr(settings, "EVENT_CODE", "FRESH_BITES_2026"),
        db_index=True,
    )
    registered_at = models.DateTimeField(auto_now_add=True, db_index=True)
    notes = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["-registered_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["player", "event_code"],
                name="uniq_player_event_registration",
            )
        ]

    def __str__(self) -> str:
        return f"{self.player.player_code} ({self.event_code})"

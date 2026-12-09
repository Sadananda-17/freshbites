from django.conf import settings
from django.db import models
from .choices import EntryStatus, GameType, PaymentStatus
from .player import Player


class Payment(models.Model):
    player = models.ForeignKey(Player, on_delete=models.PROTECT, related_name="payments")
    game_type = models.CharField(max_length=30, choices=GameType.choices, db_index=True)
    amount = models.DecimalField(max_digits=8, decimal_places=2)
    upi_reference = models.CharField(
        max_length=64,
        unique=True,
        null=True,
        blank=True,
        db_index=True,
    )
    is_self_declared = models.BooleanField(default=True, db_index=True)
    declaration_note = models.CharField(
        max_length=160,
        blank=True,
        default="Self-declared UPI payment (unverified static QR)",
    )
    status = models.CharField(
        max_length=20,
        choices=PaymentStatus.choices,
        default=PaymentStatus.DECLARED,
        db_index=True,
    )
    submitted_at = models.DateTimeField(auto_now_add=True, db_index=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="verified_payments",
    )
    rejection_reason = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["-submitted_at"]
        indexes = [
            models.Index(fields=["status", "submitted_at"], name="idx_payment_status_submitted"),
            models.Index(fields=["player", "game_type", "status"], name="idx_payment_player_game_status"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gte=0),
                name="chk_payment_amount_non_negative",
            )
        ]

    def save(self, *args, **kwargs):
        if self.upi_reference:
            cleaned = self.upi_reference.strip().upper()
            self.upi_reference = cleaned if cleaned else None
        else:
            self.upi_reference = None
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.player.player_code} {self.game_type} ({self.status})"


class GameEntry(models.Model):
    player = models.ForeignKey(Player, on_delete=models.PROTECT, related_name="game_entries")
    payment = models.OneToOneField(
        Payment,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="game_entry",
    )
    game_type = models.CharField(max_length=30, choices=GameType.choices, db_index=True)
    status = models.CharField(
        max_length=20,
        choices=EntryStatus.choices,
        default=EntryStatus.ACTIVE,
        db_index=True,
    )
    max_attempts = models.PositiveSmallIntegerField(default=1)
    attempts_used = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["player", "game_type", "status"], name="idx_entry_player_game_status"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(attempts_used__lte=models.F("max_attempts")),
                name="chk_entry_attempts_within_max",
            )
        ]

    def __str__(self) -> str:
        return f"Entry #{self.pk} {self.player.player_code} - {self.game_type} ({self.status})"

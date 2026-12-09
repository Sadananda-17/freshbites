from django.conf import settings
from django.db import models
from .choices import GameType, RewardStatus
from .payment import GameEntry
from .player import Player
from .spin import Coupon


class DontTapRedAttempt(models.Model):
    game_entry = models.OneToOneField(
        GameEntry,
        on_delete=models.PROTECT,
        related_name="red_attempt",
    )
    player = models.ForeignKey(Player, on_delete=models.PROTECT, related_name="red_attempts")
    score = models.PositiveIntegerField(default=0, db_index=True)
    hit_red = models.BooleanField(default=False)
    duration_ms = models.PositiveIntegerField(default=0)
    status = models.CharField(
        max_length=20,
        choices=[("IN_PROGRESS", "In Progress"), ("COMPLETED", "Completed")],
        default="IN_PROGRESS",
        db_index=True,
    )
    is_valid = models.BooleanField(default=True, db_index=True)
    started_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-started_at"]

    def __str__(self) -> str:
        return f"{self.player.player_code} Don't Tap Red: {self.score} pts"


class Reward(models.Model):
    player = models.ForeignKey(Player, on_delete=models.PROTECT, related_name="rewards")
    source_game = models.CharField(max_length=30, choices=GameType.choices, db_index=True)
    red_attempt = models.OneToOneField(
        DontTapRedAttempt,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name="reward",
    )
    coupon = models.OneToOneField(
        Coupon,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="reward",
    )
    reward_type = models.CharField(max_length=30)
    title = models.CharField(max_length=150)
    chikki_value = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    status = models.CharField(
        max_length=30,
        choices=RewardStatus.choices,
        default=RewardStatus.ISSUED,
        db_index=True,
    )
    issued_at = models.DateTimeField(auto_now_add=True, db_index=True)
    collected_at = models.DateTimeField(null=True, blank=True)
    collected_by_admin = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="collected_rewards",
    )

    class Meta:
        ordering = ["-issued_at"]

    def __str__(self) -> str:
        return f"{self.player.player_code} - {self.title} ({self.status})"


class StockReplenishmentLog(models.Model):
    STOCK_ITEM_CHOICES = [
        ("CHIKKI_20", "₹20 Chikki"),
        ("CHIKKI_10", "₹10 Chikki"),
        ("CHIKKI_5", "₹5 Chikki"),
        ("FREE_JUICE", "Free Juice Milestone Stock"),
    ]
    item_type = models.CharField(max_length=20, choices=STOCK_ITEM_CHOICES, db_index=True)
    quantity_added = models.PositiveIntegerField()
    new_stock_level = models.PositiveIntegerField()
    notes = models.CharField(max_length=200, blank=True, default="")
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="stock_logs",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

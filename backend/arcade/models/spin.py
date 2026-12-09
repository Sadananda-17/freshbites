import secrets
from decimal import Decimal
from django.conf import settings
from django.db import models
from .choices import CouponStatus, GameType
from .payment import GameEntry
from .player import Player

_COUPON_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def generate_coupon_code(prefix: str = "FB") -> str:
    token = "".join(secrets.choice(_COUPON_ALPHABET) for _ in range(7))
    return f"{prefix}-{token}"


class SpinPrize(models.Model):
    slot_number = models.PositiveSmallIntegerField(unique=True)
    label = models.CharField(max_length=150)
    is_winning_prize = models.BooleanField(default=False)
    is_milestone_only = models.BooleanField(default=False)
    discount_percent = models.PositiveSmallIntegerField(null=True, blank=True)
    original_price = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    combo_price = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    probability_weight = models.PositiveIntegerField(default=10)
    total_stock = models.PositiveIntegerField(default=0)
    remaining_stock = models.PositiveIntegerField(default=0)
    coupon_expiry_hours = models.PositiveIntegerField(default=72)
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["slot_number"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(slot_number__gte=1, slot_number__lte=8),
                name="chk_spin_slot_1_to_8",
            ),
            models.CheckConstraint(
                condition=models.Q(remaining_stock__lte=models.F("total_stock")),
                name="chk_spin_remaining_lte_total",
            ),
        ]

    @property
    def savings_amount(self) -> Decimal | None:
        if self.original_price is not None and self.combo_price is not None:
            return max(Decimal("0.00"), self.original_price - self.combo_price)
        return None

    def __str__(self) -> str:
        return f"Slot {self.slot_number}: {self.label}"


class Coupon(models.Model):
    code = models.CharField(max_length=24, unique=True, db_index=True, editable=False)
    player = models.ForeignKey(Player, on_delete=models.PROTECT, related_name="coupons")
    source_game = models.CharField(max_length=30, choices=GameType.choices, db_index=True)
    title = models.CharField(max_length=150)
    description = models.TextField(blank=True, default="")
    discount_percent = models.PositiveSmallIntegerField(null=True, blank=True)
    original_price = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    final_price = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    reward_value = models.DecimalField(max_digits=8, decimal_places=2, null=True, blank=True)
    status = models.CharField(
        max_length=20,
        choices=CouponStatus.choices,
        default=CouponStatus.ACTIVE,
        db_index=True,
    )
    expires_at = models.DateTimeField(null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["player", "status"], name="idx_coupon_player_status"),
        ]

    def save(self, *args, **kwargs):
        if not self.code:
            prefix = "FB-SP" if self.source_game == GameType.SPIN_AND_WIN else "FB-CH"
            for _ in range(10):
                candidate = generate_coupon_code(prefix)
                if not Coupon.objects.filter(code=candidate).exists():
                    self.code = candidate
                    break
            else:
                raise RuntimeError("Could not allocate unique coupon code")
        super().save(*args, **kwargs)

    def __str__(self) -> str:
        return f"{self.code} ({self.status})"


class CouponRedemption(models.Model):
    coupon = models.OneToOneField(Coupon, on_delete=models.PROTECT, related_name="redemption")
    redeemed_by_admin = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="redeemed_coupons",
    )
    redeemed_at = models.DateTimeField(auto_now_add=True, db_index=True)
    notes = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["-redeemed_at"]

    def __str__(self) -> str:
        return f"Redeemed {self.coupon.code}"


class SpinResult(models.Model):
    game_entry = models.OneToOneField(
        GameEntry,
        on_delete=models.PROTECT,
        related_name="spin_result",
    )
    player = models.ForeignKey(Player, on_delete=models.PROTECT, related_name="spin_results")
    prize = models.ForeignKey(SpinPrize, on_delete=models.PROTECT, related_name="spin_results")
    slot_number = models.PositiveSmallIntegerField()
    prize_label = models.CharField(max_length=150)
    is_win = models.BooleanField(default=False)
    global_spin_number = models.PositiveIntegerField(null=True, blank=True, db_index=True)
    is_milestone_win = models.BooleanField(default=False)
    coupon = models.OneToOneField(
        Coupon,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="spin_result",
    )
    spun_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-spun_at"]

    def __str__(self) -> str:
        return f"Spin #{self.global_spin_number or self.pk} {self.player.player_code}: {self.prize_label}"

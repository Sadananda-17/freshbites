from django.db import models


class GameType(models.TextChoices):
    BEAT_THE_TIMER = "BEAT_THE_TIMER", "Beat the Time"
    SPIN_AND_WIN = "SPIN_AND_WIN", "Spin It & Save It!"
    DONT_TAP_RED = "DONT_TAP_RED", "Don't Tap Red"


class PaymentStatus(models.TextChoices):
    DECLARED = "DECLARED", "Self-Declared"
    PENDING = "PENDING", "Pending"
    VERIFIED = "VERIFIED", "Verified"
    REJECTED = "REJECTED", "Rejected"


class EntryStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "Active"
    IN_PROGRESS = "IN_PROGRESS", "In Progress"
    COMPLETED = "COMPLETED", "Completed"
    EXPIRED = "EXPIRED", "Expired"


class CouponStatus(models.TextChoices):
    ACTIVE = "ACTIVE", "Active"
    REDEEMED = "REDEEMED", "Redeemed"
    EXPIRED = "EXPIRED", "Expired"
    CANCELLED = "CANCELLED", "Cancelled"


class RewardStatus(models.TextChoices):
    ISSUED = "ISSUED", "Ready to Collect"
    REDEEMED = "REDEEMED", "Collected"
    OUT_OF_STOCK = "OUT_OF_STOCK", "Out of Stock"

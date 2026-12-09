from django.db import models


class ArcadeConfig(models.Model):
    event_name = models.CharField(
        max_length=120,
        default="FRESH BITES — Mukka Srinivas University",
    )
    event_code = models.CharField(max_length=40, default="FRESH_BITES_2026")
    event_start_date = models.DateTimeField(null=True, blank=True)
    event_end_date = models.DateTimeField(null=True, blank=True)
    is_event_active = models.BooleanField(default=True)

    upi_id = models.CharField(max_length=100, blank=True, default="ashwinishalikeri@okhdfcbank")
    upi_display_name = models.CharField(max_length=100, default="FRESH BITES")
    upi_qr_image = models.ImageField(upload_to="qr_codes/", null=True, blank=True)

    beat_timer_enabled = models.BooleanField(default=True)
    beat_timer_price = models.DecimalField(max_digits=8, decimal_places=2, default=5.00)

    spin_win_enabled = models.BooleanField(default=True)
    spin_win_price = models.DecimalField(max_digits=8, decimal_places=2, default=5.00)
    spin_max_per_player = models.PositiveSmallIntegerField(default=50)
    global_spin_counter = models.PositiveIntegerField(default=0)
    free_juice_milestone_interval = models.PositiveIntegerField(default=100)
    free_juice_stock = models.PositiveIntegerField(default=10)

    dont_tap_red_enabled = models.BooleanField(default=True)
    dont_tap_red_price = models.DecimalField(max_digits=8, decimal_places=2, default=5.00)
    dont_tap_red_duration_seconds = models.PositiveSmallIntegerField(default=45)

    # Initial Chikki prize stock = 35 pieces (₹300 value)
    chikki_stock_20 = models.PositiveIntegerField(default=5)
    chikki_stock_10 = models.PositiveIntegerField(default=10)
    chikki_stock_5 = models.PositiveIntegerField(default=20)

    # Configurable score thresholds for Don't Tap Red
    red_tier_20_min = models.PositiveIntegerField(default=80)
    red_tier_10_min = models.PositiveIntegerField(default=60)
    red_tier_5_min = models.PositiveIntegerField(default=40)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Arcade Configuration"
        verbose_name_plural = "Arcade Configuration"

    @classmethod
    def get_solo(cls) -> "ArcadeConfig":
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj

    def __str__(self) -> str:
        return f"{self.event_name} ({self.event_code})"

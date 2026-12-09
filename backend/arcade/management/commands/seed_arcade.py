import os
from decimal import Decimal
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from arcade.models import ArcadeConfig, SpinPrize


DEFAULT_SPIN_SLOTS = [
    {
        "slot_number": 1,
        "label": "1 JUICE – PAY ₹20 instead of ₹30",
        "is_winning_prize": True,
        "is_milestone_only": False,
        "discount_percent": 33,
        "original_price": Decimal("30.00"),
        "combo_price": Decimal("20.00"),
        "probability_weight": 20,
        "total_stock": 200,
        "remaining_stock": 200,
    },
    {
        "slot_number": 2,
        "label": "1 TWISTER + 1 JUICE – PAY ₹60 instead of ₹90",
        "is_winning_prize": True,
        "is_milestone_only": False,
        "discount_percent": 33,
        "original_price": Decimal("90.00"),
        "combo_price": Decimal("60.00"),
        "probability_weight": 18,
        "total_stock": 200,
        "remaining_stock": 200,
    },
    {
        "slot_number": 3,
        "label": "2 TWISTERS + 1 JUICE – PAY ₹120 instead of ₹150",
        "is_winning_prize": True,
        "is_milestone_only": False,
        "discount_percent": 20,
        "original_price": Decimal("150.00"),
        "combo_price": Decimal("120.00"),
        "probability_weight": 15,
        "total_stock": 200,
        "remaining_stock": 200,
    },
    {
        "slot_number": 4,
        "label": "2 JUICES – PAY ₹50 instead of ₹60",
        "is_winning_prize": True,
        "is_milestone_only": False,
        "discount_percent": 17,
        "original_price": Decimal("60.00"),
        "combo_price": Decimal("50.00"),
        "probability_weight": 18,
        "total_stock": 200,
        "remaining_stock": 200,
    },
    {
        "slot_number": 5,
        "label": "3 TWISTERS – PAY ₹140 instead of ₹180",
        "is_winning_prize": True,
        "is_milestone_only": False,
        "discount_percent": 22,
        "original_price": Decimal("180.00"),
        "combo_price": Decimal("140.00"),
        "probability_weight": 12,
        "total_stock": 200,
        "remaining_stock": 200,
    },
    {
        "slot_number": 6,
        "label": "2 TWISTERS + 2 JUICES – PAY ₹150 instead of ₹180",
        "is_winning_prize": True,
        "is_milestone_only": False,
        "discount_percent": 17,
        "original_price": Decimal("180.00"),
        "combo_price": Decimal("150.00"),
        "probability_weight": 10,
        "total_stock": 200,
        "remaining_stock": 200,
    },
    {
        "slot_number": 7,
        "label": "FREE JUICE – SPECIAL MILESTONE",
        "is_winning_prize": True,
        "is_milestone_only": True,
        "discount_percent": 100,
        "original_price": Decimal("30.00"),
        "combo_price": Decimal("0.00"),
        "probability_weight": 0,
        "total_stock": 100,
        "remaining_stock": 100,
    },
    {
        "slot_number": 8,
        "label": "BETTER LUCK NEXT TIME",
        "is_winning_prize": False,
        "is_milestone_only": False,
        "discount_percent": None,
        "original_price": None,
        "combo_price": None,
        "probability_weight": 17,
        "total_stock": 0,
        "remaining_stock": 0,
    },
]


class Command(BaseCommand):
    help = "Seed/sync ArcadeConfig and exact 8 Spin It & Save It wheel slots."

    def handle(self, *args, **options):
        config = ArcadeConfig.get_solo()
        config.event_name = "FRESH BITES — Mukka Srinivas University"
        config.upi_id = "ashwinishalikeri@okhdfcbank"
        config.upi_display_name = "FRESH BITES"
        if not config.upi_qr_image:
            config.upi_qr_image = "qr_codes/freshbites_upi_qr.jpg"
        config.beat_timer_price = Decimal("5.00")
        config.spin_win_price = Decimal("5.00")
        config.dont_tap_red_price = Decimal("5.00")
        if (
            config.dont_tap_red_duration_seconds == 45
            and config.red_tier_20_min == 80
            and config.red_tier_10_min == 60
            and config.red_tier_5_min == 40
        ):
            config.dont_tap_red_duration_seconds = 10
            config.red_tier_20_min = 90
            config.red_tier_10_min = 80
            config.red_tier_5_min = 60
        config.save()

        for item in DEFAULT_SPIN_SLOTS:
            SpinPrize.objects.update_or_create(
                slot_number=item["slot_number"],
                defaults=item,
            )

        User = get_user_model()
        admin_user = os.getenv("ADMIN_USERNAME", "").strip()
        admin_pass = os.getenv("ADMIN_PASSWORD", "").strip()
        if admin_user and admin_pass:
            existing_admin = User.objects.filter(username=admin_user).first()
            if not existing_admin:
                User.objects.create_superuser(admin_user, "admin@freshbites.local", admin_pass)
                self.stdout.write(self.style.SUCCESS(f"Created admin user: {admin_user}"))
            elif not existing_admin.check_password(admin_pass):
                existing_admin.set_password(admin_pass)
                existing_admin.is_staff = True
                existing_admin.is_superuser = True
                existing_admin.save()
                self.stdout.write(self.style.SUCCESS(f"Synced admin password for: {admin_user}"))

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {config.event_name} & 8 Spin It & Save It slots."
            )
        )

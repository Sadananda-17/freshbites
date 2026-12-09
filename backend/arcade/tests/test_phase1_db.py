from django.test import TestCase
from rest_framework.test import APIClient
from django.db import IntegrityError
from arcade.models import ArcadeConfig, Player, Registration, SpinPrize


class Phase1DatabaseTests(TestCase):
    def test_health_endpoint_connects_to_postgres(self):
        client = APIClient()
        res = client.get("/api/health/")
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.data["database"])
        self.assertEqual(res.data["vendor"], "postgresql")

    def test_nickname_only_players_and_optional_mobile_uniqueness(self):
        p1 = Player.objects.create(full_name="Sigma Boy", nickname="Sigma Boy")
        p2 = Player.objects.create(full_name="King 07", nickname="King 07")
        self.assertTrue(p1.player_code.startswith("FB-"))
        self.assertTrue(p2.player_code.startswith("FB-"))
        self.assertIsNone(p1.mobile_number)
        self.assertIsNone(p2.mobile_number)

        # If two players do supply the same non-empty mobile, DB enforces uniqueness
        Player.objects.create(full_name="A", mobile_number="9876543210")
        with self.assertRaises(IntegrityError):
            Player.objects.create(full_name="B", mobile_number="9876543210")

    def test_arcade_config_solo_and_spin_prize_constraints(self):
        cfg = ArcadeConfig.get_solo()
        self.assertEqual(cfg.beat_timer_price, 5.00)
        self.assertEqual(cfg.chikki_stock_20, 5)
        self.assertEqual(cfg.chikki_stock_10, 10)
        self.assertEqual(cfg.chikki_stock_5, 20)
        prize = SpinPrize.objects.create(
            slot_number=1,
            label="1 JUICE – PAY ₹20 instead of ₹30",
            is_winning_prize=True,
            probability_weight=20,
            total_stock=50,
            remaining_stock=50,
        )
        self.assertEqual(prize.slot_number, 1)
        reg = Registration.objects.create(player=Player.objects.create(full_name="Shadow"))
        self.assertEqual(reg.event_code, "FRESH_BITES_2026")

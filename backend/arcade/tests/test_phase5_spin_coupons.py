from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient
from arcade.models import ArcadeConfig, CouponStatus, GameType, SpinPrize, SpinResult

User = get_user_model()


class Phase5SpinAndCouponsTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        call_command("seed_arcade")
        self.admin = User.objects.create_superuser("admin_s", "s@fb.local", "AdminPass123!")
        login = self.client.post(
            "/api/admin/login/",
            {"username": "admin_s", "password": "AdminPass123!"},
            format="json",
        )
        self.admin_token = login.data["token"]

    def _unlock_spin(self, name="Cool Guy"):
        reg = self.client.post("/api/players/register/", {"display_name": name}, format="json")
        p_token = reg.data["player_token"]
        self.client.post(
            "/api/payments/declare/",
            {"game_type": GameType.SPIN_AND_WIN},
            HTTP_X_PLAYER_TOKEN=p_token,
            format="json",
        )
        return p_token

    def test_all_8_slots_and_free_juice_only_on_100th_and_200th_spins(self):
        self.assertEqual(SpinPrize.objects.count(), 8)
        p_token = self._unlock_spin("Spinner 1")

        # Spins 1..99 never award Free Juice milestone (Slot 7)
        cfg = ArcadeConfig.get_solo()
        cfg.global_spin_counter = 98
        cfg.free_juice_stock = 2
        cfg.save()

        # Spin 99 -> normal outcome (not Slot 7)
        r99 = self.client.post("/api/games/spin/play/", HTTP_X_PLAYER_TOKEN=p_token)
        self.assertEqual(r99.status_code, 201)
        self.assertEqual(r99.data["result"]["global_spin_number"], 99)
        self.assertNotEqual(r99.data["result"]["slot_number"], 7)
        self.assertFalse(r99.data["result"]["is_milestone_win"])

        # Spin 100 -> MUST award FREE JUICE (Slot 7) and decrement stock from 2 to 1
        self.client.post(
            "/api/payments/declare/",
            {"game_type": GameType.SPIN_AND_WIN},
            HTTP_X_PLAYER_TOKEN=p_token,
            format="json",
        )
        r100 = self.client.post("/api/games/spin/play/", HTTP_X_PLAYER_TOKEN=p_token)
        self.assertEqual(r100.status_code, 201)
        self.assertEqual(r100.data["result"]["global_spin_number"], 100)
        self.assertEqual(r100.data["result"]["slot_number"], 7)
        self.assertTrue(r100.data["result"]["is_milestone_win"])
        coupon_100 = r100.data["result"]["coupon"]["code"]

        cfg.refresh_from_db()
        self.assertEqual(cfg.free_juice_stock, 1)

        # Fast-forward to Spin 199 -> Spin 200 awards FREE JUICE again
        cfg.global_spin_counter = 199
        cfg.save()
        self.client.post(
            "/api/payments/declare/",
            {"game_type": GameType.SPIN_AND_WIN},
            HTTP_X_PLAYER_TOKEN=p_token,
            format="json",
        )
        r200 = self.client.post("/api/games/spin/play/", HTTP_X_PLAYER_TOKEN=p_token)
        self.assertEqual(r200.data["result"]["global_spin_number"], 200)
        self.assertEqual(r200.data["result"]["slot_number"], 7)
        self.assertTrue(r200.data["result"]["is_milestone_win"])

        # Redeem coupon once, block reuse
        red = self.client.post(
            "/api/admin/coupons/redeem/",
            {"code": coupon_100},
            HTTP_AUTHORIZATION=f"Token {self.admin_token}",
            format="json",
        )
        self.assertEqual(red.status_code, 200)
        self.assertEqual(red.data["coupon"]["status"], CouponStatus.REDEEMED)

        reuse = self.client.post(
            "/api/admin/coupons/redeem/",
            {"code": coupon_100},
            HTTP_AUTHORIZATION=f"Token {self.admin_token}",
            format="json",
        )
        self.assertEqual(reuse.status_code, 409)
        self.assertEqual(SpinResult.objects.count(), 3)

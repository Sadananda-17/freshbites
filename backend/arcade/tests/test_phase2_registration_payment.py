from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APIClient
from arcade.models import GameEntry, GameType, Payment, PaymentStatus


class Phase2RegistrationAndPaymentTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        call_command("seed_arcade")

    def test_nickname_only_registration_and_refresh_dedup(self):
        res = self.client.post(
            "/api/players/register/",
            {"display_name": "Sigma Boy", "browser_key": "browser-xyz-1"},
            format="json",
        )
        self.assertEqual(res.status_code, 201)
        code = res.data["player"]["player_code"]
        token = res.data["player_token"]
        self.assertTrue(code.startswith("FB-"))
        self.assertEqual(res.data["player"]["public_display_name"], "Sigma Boy")

        # Refresh / accidental duplicate submit with same browser_key returns same player
        res2 = self.client.post(
            "/api/players/register/",
            {"display_name": "Sigma Boy", "browser_key": "browser-xyz-1"},
            format="json",
        )
        self.assertEqual(res2.status_code, 200)
        self.assertTrue(res2.data["resumed_existing"])
        self.assertEqual(res2.data["player"]["player_code"], code)

        # Resume on another device via Player ID
        resume = self.client.post(
            "/api/players/resume/",
            {"player_code": code},
            format="json",
        )
        self.assertEqual(resume.status_code, 200)
        self.assertEqual(resume.data["player"]["player_code"], code)
        self.assertTrue(bool(token))

    def test_public_config_qr_and_self_declared_payment_unlocks_one_entry(self):
        cfg_res = self.client.get("/api/config/public/")
        self.assertEqual(cfg_res.status_code, 200)
        self.assertEqual(cfg_res.data["upi"]["upi_id"], "ashwinishalikeri@okhdfcbank")
        self.assertEqual(cfg_res.data["tagline"], "PLAY • EAT • WIN")

        reg = self.client.post(
            "/api/players/register/",
            {"display_name": "King 07"},
            format="json",
        )
        token = reg.data["player_token"]

        # Unauthenticated declaration blocked
        unauth = self.client.post(
            "/api/payments/declare/",
            {"game_type": GameType.BEAT_THE_TIMER},
            format="json",
        )
        self.assertEqual(unauth.status_code, 401)

        # Self-declared payment creates DECLARED record + 1 active GameEntry
        pay = self.client.post(
            "/api/payments/declare/",
            {"game_type": GameType.BEAT_THE_TIMER, "upi_reference": ""},
            HTTP_X_PLAYER_TOKEN=token,
            format="json",
        )
        self.assertEqual(pay.status_code, 201)
        self.assertEqual(pay.data["payment"]["status"], PaymentStatus.DECLARED)
        self.assertTrue(pay.data["payment"]["is_self_declared"])
        self.assertEqual(pay.data["payment"]["amount"], "5.00")
        self.assertEqual(GameEntry.objects.count(), 1)

        # Clicking again while an active entry is unused returns already_unlocked without creating duplicate payment
        pay2 = self.client.post(
            "/api/payments/declare/",
            {"game_type": GameType.BEAT_THE_TIMER},
            HTTP_X_PLAYER_TOKEN=token,
            format="json",
        )
        self.assertEqual(pay2.status_code, 200)
        self.assertTrue(pay2.data["already_unlocked"])
        self.assertEqual(Payment.objects.count(), 1)

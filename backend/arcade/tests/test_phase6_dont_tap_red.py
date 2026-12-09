from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from arcade.models import ArcadeConfig, DontTapRedAttempt, GameType, Reward, RewardStatus

User = get_user_model()


class Phase6DontTapRedTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        call_command("seed_arcade")
        self.admin = User.objects.create_superuser("admin_r", "r@fb.local", "AdminPass123!")
        login = self.client.post(
            "/api/admin/login/",
            {"username": "admin_r", "password": "AdminPass123!"},
            format="json",
        )
        self.admin_token = login.data["token"]

    def _register_and_unlock_red(self, name):
        reg = self.client.post("/api/players/register/", {"display_name": name}, format="json")
        p_token = reg.data["player_token"]
        self.client.post(
            "/api/payments/declare/",
            {"game_type": GameType.DONT_TAP_RED},
            HTTP_X_PLAYER_TOKEN=p_token,
            format="json",
        )
        return p_token

    def _play_red_score(self, p_token, score, hit_red=False):
        start = self.client.post("/api/games/red/start/", HTTP_X_PLAYER_TOKEN=p_token)
        attempt_id = start.data["attempt"]["attempt_id"]
        att = DontTapRedAttempt.objects.get(pk=attempt_id)
        att.started_at = timezone.now() - timedelta(seconds=20)
        att.save(update_fields=["started_at"])
        return self.client.post(
            "/api/games/red/finish/",
            {"attempt_id": attempt_id, "score": score, "hit_red": hit_red},
            HTTP_X_PLAYER_TOKEN=p_token,
            format="json",
        )

    def test_chikki_score_categories_fallback_exhaustion_replenish_and_single_claim(self):
        # Verify initial 35 chikkis: 5x20, 10x10, 20x5
        cfg = ArcadeConfig.get_solo()
        self.assertEqual((cfg.chikki_stock_20, cfg.chikki_stock_10, cfg.chikki_stock_5), (5, 10, 20))

        # Score < 40 -> No prize
        t_low = self._register_and_unlock_red("LowScorer")
        r_low = self._play_red_score(t_low, 35, hit_red=True)
        self.assertIsNone(r_low.data["result"]["reward"])

        # Score 85 -> ₹20 Chikki, stock 5 -> 4
        t_high = self._register_and_unlock_red("HighScorer")
        r_high = self._play_red_score(t_high, 85)
        self.assertEqual(r_high.data["result"]["reward"]["reward_type"], "CHIKKI_20")
        reward_id = r_high.data["result"]["reward"]["id"]

        # Same player plays again & scores 90 -> max 1 Chikki per player prevented duplicate win!
        self.client.post(
            "/api/payments/declare/",
            {"game_type": GameType.DONT_TAP_RED},
            HTTP_X_PLAYER_TOKEN=t_high,
            format="json",
        )
        r_dup = self._play_red_score(t_high, 90)
        self.assertIsNone(r_dup.data["result"]["reward"])
        self.assertIn("maximum 1 Chikki", r_dup.data["prize_message"])

        # Mark Chikki collected by admin
        col = self.client.post(
            f"/api/admin/rewards/{reward_id}/collect/",
            HTTP_AUTHORIZATION=f"Token {self.admin_token}",
        )
        self.assertEqual(col.status_code, 200)
        self.assertEqual(Reward.objects.get(pk=reward_id).status, RewardStatus.REDEEMED)

        # Exhaust ₹20 stock to 0, keep ₹10 stock=1 -> score 88 cascades to ₹10 Chikki!
        cfg.refresh_from_db()
        cfg.chikki_stock_20 = 0
        cfg.chikki_stock_10 = 1
        cfg.chikki_stock_5 = 0
        cfg.save()

        t_fb = self._register_and_unlock_red("FallbackHero")
        r_fb = self._play_red_score(t_fb, 88)
        self.assertEqual(r_fb.data["result"]["reward"]["reward_type"], "CHIKKI_10")

        # Now ALL Chikki stock = 0 -> score 95 receives NO unavailable prize!
        t_empty = self._register_and_unlock_red("OutOfStockPlayer")
        r_empty = self._play_red_score(t_empty, 95)
        self.assertIsNone(r_empty.data["result"]["reward"])

        # Admin replenishes +5 to ₹20 Chikki -> distribution resumes automatically!
        rep = self.client.post(
            "/api/admin/stock/replenish/",
            {"item_type": "CHIKKI_20", "quantity": 5, "notes": "Day 2 restock"},
            HTTP_AUTHORIZATION=f"Token {self.admin_token}",
            format="json",
        )
        self.assertEqual(rep.status_code, 200)
        self.assertEqual(rep.data["new_stock_level"], 5)

        t_resumed = self._register_and_unlock_red("ResumedWinner")
        r_resumed = self._play_red_score(t_resumed, 82)
        self.assertEqual(r_resumed.data["result"]["reward"]["reward_type"], "CHIKKI_20")

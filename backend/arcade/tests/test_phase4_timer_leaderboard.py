from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from arcade.models import GameType, LeaderboardScore, TimerAttempt

User = get_user_model()


class Phase4TimerAndLeaderboardTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        call_command("seed_arcade")
        self.admin = User.objects.create_superuser("admin_t", "a@fb.local", "AdminPass123!")
        login = self.client.post(
            "/api/admin/login/",
            {"username": "admin_t", "password": "AdminPass123!"},
            format="json",
        )
        self.admin_token = login.data["token"]

    def _unlock_timer(self, nickname):
        reg = self.client.post("/api/players/register/", {"display_name": nickname}, format="json")
        p_token = reg.data["player_token"]
        self.client.post(
            "/api/payments/declare/",
            {"game_type": GameType.BEAT_THE_TIMER},
            HTTP_X_PLAYER_TOKEN=p_token,
            format="json",
        )
        return p_token

    def test_reaction_challenge_false_start_ranking_and_admin_flag(self):
        p1_token = self._unlock_timer("Shadow")
        p2_token = self._unlock_timer("RockStar")

        # Player 1 false starts (taps early)
        s1 = self.client.post("/api/games/timer/start/", HTTP_X_PLAYER_TOKEN=p1_token)
        self.assertEqual(s1.status_code, 201)
        a1_id = s1.data["attempt"]["id"]
        fs = self.client.post(
            "/api/games/timer/stop/",
            {"attempt_id": a1_id, "false_start": True},
            HTTP_X_PLAYER_TOKEN=p1_token,
            format="json",
        )
        self.assertEqual(fs.status_code, 200)
        self.assertTrue(fs.data["attempt"]["is_false_start"])
        self.assertEqual(LeaderboardScore.objects.count(), 0)

        # Player 1 declares another ₹5 entry & gets 240 ms
        self.client.post(
            "/api/payments/declare/",
            {"game_type": GameType.BEAT_THE_TIMER},
            HTTP_X_PLAYER_TOKEN=p1_token,
            format="json",
        )
        s1b = self.client.post("/api/games/timer/start/", HTTP_X_PLAYER_TOKEN=p1_token)
        a1b = TimerAttempt.objects.get(pk=s1b.data["attempt"]["id"])
        a1b.started_at = timezone.now() - timedelta(milliseconds=a1b.delay_ms + 240)
        a1b.save(update_fields=["started_at"])
        r1 = self.client.post(
            "/api/games/timer/stop/",
            {"attempt_id": a1b.id, "reaction_ms": 240},
            HTTP_X_PLAYER_TOKEN=p1_token,
            format="json",
        )
        self.assertEqual(r1.status_code, 200)
        self.assertEqual(r1.data["attempt"]["reaction_time_ms"], 240)

        # Player 2 gets faster 185 ms -> ranks #1
        s2 = self.client.post("/api/games/timer/start/", HTTP_X_PLAYER_TOKEN=p2_token)
        a2 = TimerAttempt.objects.get(pk=s2.data["attempt"]["id"])
        a2.started_at = timezone.now() - timedelta(milliseconds=a2.delay_ms + 185)
        a2.save(update_fields=["started_at"])
        self.client.post(
            "/api/games/timer/stop/",
            {"attempt_id": a2.id, "reaction_ms": 185},
            HTTP_X_PLAYER_TOKEN=p2_token,
            format="json",
        )

        lb = self.client.get("/api/leaderboard/")
        self.assertEqual(lb.status_code, 200)
        self.assertEqual(lb.data["results"][0]["display_name"], "RockStar")
        self.assertEqual(lb.data["results"][0]["reaction_ms"], 185)
        self.assertEqual(lb.data["results"][1]["display_name"], "Shadow")

        # Admin flags RockStar's score -> Shadow moves to #1
        lb_id = LeaderboardScore.objects.get(best_time_ms=185).id
        flag = self.client.post(
            f"/api/admin/leaderboard-scores/{lb_id}/flag/",
            HTTP_AUTHORIZATION=f"Token {self.admin_token}",
        )
        self.assertEqual(flag.status_code, 200)
        lb_after = self.client.get("/api/leaderboard/")
        self.assertEqual(lb_after.data["results"][0]["display_name"], "Shadow")

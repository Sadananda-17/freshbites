import time
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient
from arcade.models import (
    ArcadeConfig,
    EntryStatus,
    GameEntry,
    GameType,
    LeaderboardScore,
    Player,
    Registration,
    TimerAttempt,
)

User = get_user_model()


class Phase8ScaleAndPerformanceTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        ArcadeConfig.get_solo()
        self.admin = User.objects.create_superuser("admin_scale", "scale@fb.local", "AdminPass123!")
        login = self.client.post(
            "/api/admin/login/",
            {"username": "admin_scale", "password": "AdminPass123!"},
            format="json",
        )
        self.admin_token = login.data["token"]

    def test_1050_players_query_performance(self):
        now = timezone.now()
        players = [
            Player(
                player_code=f"FB-SIM{i:04d}",
                full_name=f"Gamer{i}",
                nickname=f"Gamer{i}",
            )
            for i in range(1050)
        ]
        Player.objects.bulk_create(players, batch_size=500)
        players = list(Player.objects.order_by("id"))

        Registration.objects.bulk_create([Registration(player=p) for p in players], batch_size=500)
        entries = [
            GameEntry(
                player=p,
                game_type=GameType.BEAT_THE_TIMER,
                status=EntryStatus.COMPLETED,
                max_attempts=1,
                attempts_used=1,
            )
            for p in players
        ]
        GameEntry.objects.bulk_create(entries, batch_size=500)
        entries = list(GameEntry.objects.order_by("id"))

        attempts = [
            TimerAttempt(
                game_entry=entries[i],
                player=players[i],
                attempt_number=1,
                reaction_time_ms=160 + (i % 350),
                recorded_time_ms=160 + (i % 350),
                difference_ms=160 + (i % 350),
            )
            for i in range(1050)
        ]
        TimerAttempt.objects.bulk_create(attempts, batch_size=500)
        attempts = list(TimerAttempt.objects.order_by("id"))

        lb_rows = [
            LeaderboardScore(
                player=players[i],
                best_attempt=attempts[i],
                best_time_ms=attempts[i].reaction_time_ms,
                best_difference_ms=attempts[i].reaction_time_ms,
                is_flagged=False,
                achieved_at=now - timedelta(seconds=1050 - i),
            )
            for i in range(1050)
        ]
        LeaderboardScore.objects.bulk_create(lb_rows, batch_size=500)

        t0 = time.perf_counter()
        with self.assertNumQueries(2):
            lb_res = self.client.get("/api/leaderboard/?page=20&page_size=25")
        lb_ms = (time.perf_counter() - t0) * 1000
        self.assertEqual(lb_res.status_code, 200)
        self.assertEqual(lb_res.data["count"], 1050)
        self.assertLess(lb_ms, 500)

        t1 = time.perf_counter()
        ov_res = self.client.get("/api/admin/overview/", HTTP_AUTHORIZATION=f"Token {self.admin_token}")
        ov_ms = (time.perf_counter() - t1) * 1000
        self.assertEqual(ov_res.status_code, 200)
        self.assertEqual(ov_res.data["players_total"], 1050)
        self.assertLess(ov_ms, 500)

        print(f"\n[SCALE BENCHMARK: 1050 players] Leaderboard(p20)={lb_ms:.1f}ms | Overview={ov_ms:.1f}ms")

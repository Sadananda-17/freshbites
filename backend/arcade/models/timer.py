from django.db import models
from .payment import GameEntry
from .player import Player


class TimerAttempt(models.Model):
    TARGET_TIME_MS = 5000

    game_entry = models.ForeignKey(
        GameEntry,
        on_delete=models.CASCADE,
        related_name="timer_attempts",
    )
    player = models.ForeignKey(
        Player,
        on_delete=models.PROTECT,
        related_name="timer_attempts",
    )
    attempt_number = models.PositiveSmallIntegerField(default=1)
    delay_ms = models.PositiveIntegerField(default=2500)
    started_at = models.DateTimeField(auto_now_add=True)
    stopped_at = models.DateTimeField(null=True, blank=True)
    client_elapsed_ms = models.PositiveIntegerField(null=True, blank=True)
    recorded_time_ms = models.PositiveIntegerField(null=True, blank=True)
    difference_ms = models.PositiveIntegerField(null=True, blank=True, db_index=True)
    reaction_time_ms = models.PositiveIntegerField(null=True, blank=True, db_index=True)
    is_false_start = models.BooleanField(default=False, db_index=True)
    is_suspicious = models.BooleanField(default=False, db_index=True)
    suspicious_reason = models.CharField(max_length=150, blank=True, default="")
    is_valid = models.BooleanField(default=True, db_index=True)

    class Meta:
        ordering = ["-started_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["game_entry", "attempt_number"],
                name="uniq_timer_entry_attempt_num",
            ),
            models.CheckConstraint(
                condition=models.Q(attempt_number__gte=1, attempt_number__lte=3),
                name="chk_timer_attempt_num_1_to_3",
            ),
        ]

    def __str__(self) -> str:
        if self.is_false_start:
            return f"{self.player.player_code} False Start"
        return f"{self.player.player_code} Reaction: {self.reaction_time_ms or self.recorded_time_ms}ms"


class LeaderboardScore(models.Model):
    player = models.OneToOneField(
        Player,
        on_delete=models.CASCADE,
        related_name="leaderboard_score",
    )
    best_attempt = models.ForeignKey(
        TimerAttempt,
        on_delete=models.PROTECT,
        related_name="leaderboard_entries",
    )
    best_time_ms = models.PositiveIntegerField()
    best_difference_ms = models.PositiveIntegerField(db_index=True)
    is_flagged = models.BooleanField(default=False, db_index=True)
    achieved_at = models.DateTimeField(db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["best_difference_ms", "achieved_at", "player_id"]
        indexes = [
            models.Index(
                fields=["is_flagged", "best_difference_ms", "achieved_at", "player"],
                name="idx_lb_flag_rank_order",
            )
        ]

    def __str__(self) -> str:
        return f"{self.player.public_display_name}: {self.best_time_ms}ms"

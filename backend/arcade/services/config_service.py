from decimal import Decimal
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from arcade.models import ArcadeConfig, GameType


def is_event_open(config: ArcadeConfig) -> tuple[bool, str]:
    if not config.is_event_active:
        return False, "The Fresh Bites Gaming Zone event is currently paused by the organizer."
    now = timezone.now()
    if config.event_start_date and now < config.event_start_date:
        return False, "The Fresh Bites Gaming Zone event has not started yet."
    if config.event_end_date and now > config.event_end_date:
        return False, "The Fresh Bites Gaming Zone event has ended."
    return True, ""


def get_game_settings(config: ArcadeConfig, game_type: str) -> tuple[bool, Decimal]:
    if game_type == GameType.BEAT_THE_TIMER:
        return config.beat_timer_enabled, config.beat_timer_price
    if game_type == GameType.SPIN_AND_WIN:
        return config.spin_win_enabled, config.spin_win_price
    if game_type == GameType.DONT_TAP_RED:
        return config.dont_tap_red_enabled, config.dont_tap_red_price
    raise ValidationError({"game_type": "Unsupported game type."})


def ensure_game_available(config: ArcadeConfig, game_type: str) -> Decimal:
    event_open, reason = is_event_open(config)
    if not event_open:
        raise ValidationError({"detail": reason})
    enabled, price = get_game_settings(config, game_type)
    if not enabled:
        raise ValidationError({"detail": "This game is currently unavailable."})
    return price

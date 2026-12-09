from django.db import connection
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from arcade.models import ArcadeConfig, GameType, SpinPrize
from arcade.services.config_service import is_event_open


@api_view(["GET"])
@permission_classes([AllowAny])
def health_check(request):
    """Verify API and PostgreSQL database connectivity."""
    db_ok = False
    db_vendor = connection.vendor
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1;")
            row = cursor.fetchone()
            db_ok = bool(row and row[0] == 1)
    except Exception as exc:
        return Response(
            {"status": "error", "database": False, "vendor": db_vendor, "detail": str(exc)},
            status=503,
        )
    return Response({"status": "ok", "database": db_ok, "vendor": db_vendor})


@api_view(["GET"])
@permission_classes([AllowAny])
def public_config(request):
    """Return event settings, UPI QR URL, game prices, and Spin wheel offers."""
    config = ArcadeConfig.get_solo()
    event_open, event_message = is_event_open(config)
    qr_url = request.build_absolute_uri(config.upi_qr_image.url) if config.upi_qr_image else None

    prizes = list(
        SpinPrize.objects.filter(is_active=True)
        .order_by("slot_number")
        .values(
            "slot_number",
            "label",
            "is_winning_prize",
            "is_milestone_only",
            "discount_percent",
            "original_price",
            "combo_price",
            "probability_weight",
            "remaining_stock",
        )
    )
    for p in prizes:
        orig = p["original_price"]
        win = p["combo_price"]
        p["savings"] = str(orig - win) if (orig is not None and win is not None) else None

    interval = config.free_juice_milestone_interval or 100
    next_milestone = ((config.global_spin_counter // interval) + 1) * interval

    return Response(
        {
            "event_name": config.event_name,
            "tagline": "PLAY • EAT • WIN",
            "campus": "Mukka Srinivas University",
            "event_code": config.event_code,
            "is_event_active": config.is_event_active,
            "is_event_open": event_open,
            "event_message": event_message,
            "event_start_date": config.event_start_date,
            "event_end_date": config.event_end_date,
            "upi": {
                "upi_id": config.upi_id,
                "display_name": config.upi_display_name,
                "qr_image_url": qr_url,
            },
            "games": {
                GameType.BEAT_THE_TIMER: {
                    "enabled": config.beat_timer_enabled,
                    "price": str(config.beat_timer_price),
                    "attempts_per_entry": 1,
                },
                GameType.SPIN_AND_WIN: {
                    "enabled": config.spin_win_enabled,
                    "price": str(config.spin_win_price),
                    "global_spin_counter": config.global_spin_counter,
                    "milestone_interval": interval,
                    "next_free_juice_spin": next_milestone,
                    "free_juice_available": config.free_juice_stock > 0,
                },
                GameType.DONT_TAP_RED: {
                    "enabled": config.dont_tap_red_enabled,
                    "price": str(config.dont_tap_red_price),
                    "duration_seconds": config.dont_tap_red_duration_seconds,
                    "tiers": {
                        "20": config.red_tier_20_min,
                        "10": config.red_tier_10_min,
                        "5": config.red_tier_5_min,
                    },
                },
            },
            "chikki_stock": {
                "20": config.chikki_stock_20,
                "10": config.chikki_stock_10,
                "5": config.chikki_stock_5,
                "total": config.chikki_stock_20 + config.chikki_stock_10 + config.chikki_stock_5,
            },
            "spin_slots": prizes,
        }
    )

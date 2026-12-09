from decimal import Decimal, InvalidOperation
from PIL import Image, UnidentifiedImageError
from django.db import transaction
from django.db.models import Q, Sum
from rest_framework import status
from rest_framework.decorators import api_view, parser_classes, permission_classes
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response

from arcade.models import (
    ArcadeConfig,
    Payment,
    PaymentStatus,
    SalesExpenseEntry,
    SpinPrize,
    StockReplenishmentLog,
)
from arcade.services.audit_service import log_admin_action


@api_view(["GET", "PUT"])
@permission_classes([IsAdminUser])
def admin_config(request):
    config = ArcadeConfig.get_solo()
    if request.method == "GET":
        qr_url = request.build_absolute_uri(config.upi_qr_image.url) if config.upi_qr_image else None
        return Response(
            {
                "event_name": config.event_name,
                "event_code": config.event_code,
                "event_start_date": config.event_start_date,
                "event_end_date": config.event_end_date,
                "is_event_active": config.is_event_active,
                "upi_id": config.upi_id,
                "upi_display_name": config.upi_display_name,
                "upi_qr_url": qr_url,
                "beat_timer_enabled": config.beat_timer_enabled,
                "beat_timer_price": str(config.beat_timer_price),
                "spin_win_enabled": config.spin_win_enabled,
                "spin_win_price": str(config.spin_win_price),
                "spin_max_per_player": config.spin_max_per_player,
                "global_spin_counter": config.global_spin_counter,
                "free_juice_milestone_interval": config.free_juice_milestone_interval,
                "free_juice_stock": config.free_juice_stock,
                "dont_tap_red_enabled": config.dont_tap_red_enabled,
                "dont_tap_red_price": str(config.dont_tap_red_price),
                "dont_tap_red_duration_seconds": config.dont_tap_red_duration_seconds,
                "chikki_stock_20": config.chikki_stock_20,
                "chikki_stock_10": config.chikki_stock_10,
                "chikki_stock_5": config.chikki_stock_5,
                "red_tier_20_min": config.red_tier_20_min,
                "red_tier_10_min": config.red_tier_10_min,
                "red_tier_5_min": config.red_tier_5_min,
            }
        )

    data = request.data
    for f in ["event_name", "event_code", "upi_id", "upi_display_name"]:
        if f in data:
            setattr(config, f, str(data[f]).strip())

    for f in ["is_event_active", "beat_timer_enabled", "spin_win_enabled", "dont_tap_red_enabled"]:
        if f in data:
            setattr(config, f, bool(data[f]))

    for dt_field in ["event_start_date", "event_end_date"]:
        if dt_field in data:
            setattr(config, dt_field, data[dt_field] or None)

    for price_field in ["beat_timer_price", "spin_win_price", "dont_tap_red_price"]:
        if price_field in data:
            try:
                val = Decimal(str(data[price_field]))
                if val < 0:
                    raise ValueError
                setattr(config, price_field, val)
            except (InvalidOperation, ValueError):
                return Response({price_field: "Must be a valid non-negative price."}, status=400)

    int_fields = [
        "spin_max_per_player",
        "free_juice_milestone_interval",
        "free_juice_stock",
        "dont_tap_red_duration_seconds",
        "chikki_stock_20",
        "chikki_stock_10",
        "chikki_stock_5",
        "red_tier_20_min",
        "red_tier_10_min",
        "red_tier_5_min",
    ]
    for int_field in int_fields:
        if int_field in data:
            try:
                val = int(data[int_field])
                if val < 0:
                    raise ValueError
                setattr(config, int_field, val)
            except (TypeError, ValueError):
                return Response({int_field: "Must be a non-negative integer."}, status=400)

    config.save()
    log_admin_action(
        request,
        action="CONFIG_UPDATED",
        target_model="ArcadeConfig",
        target_id="1",
        details={"updated_keys": list(data.keys())},
    )
    return Response({"detail": "Arcade configuration updated successfully."})


@api_view(["POST"])
@permission_classes([IsAdminUser])
def admin_replenish_stock(request):
    item_type = (request.data.get("item_type") or "").strip().upper()
    notes = (request.data.get("notes") or "").strip()[:200]
    try:
        qty = int(request.data.get("quantity", 0))
        if qty <= 0 or qty > 5000:
            raise ValueError
    except (TypeError, ValueError):
        return Response({"detail": "Enter a positive quantity (1 to 5000)."}, status=400)

    field_map = {
        "CHIKKI_20": "chikki_stock_20",
        "CHIKKI_10": "chikki_stock_10",
        "CHIKKI_5": "chikki_stock_5",
        "FREE_JUICE": "free_juice_stock",
    }
    if item_type not in field_map:
        return Response({"detail": "Invalid stock item_type."}, status=400)

    field = field_map[item_type]
    with transaction.atomic():
        config = ArcadeConfig.objects.select_for_update().get(pk=1)
        new_level = getattr(config, field) + qty
        setattr(config, field, new_level)
        config.save(update_fields=[field, "updated_at"])

        StockReplenishmentLog.objects.create(
            item_type=item_type,
            quantity_added=qty,
            new_stock_level=new_level,
            notes=notes,
            added_by=request.user,
        )
        log_admin_action(
            request,
            action="STOCK_REPLENISHED",
            target_model="ArcadeConfig",
            target_id="1",
            details={"item_type": item_type, "quantity_added": qty, "new_stock": new_level},
        )

    return Response(
        {
            "detail": f"Added +{qty} to {item_type}. New remaining stock: {new_level}",
            "item_type": item_type,
            "new_stock_level": new_level,
        }
    )


@api_view(["POST"])
@permission_classes([IsAdminUser])
@parser_classes([MultiPartParser, FormParser])
def admin_upload_qr(request):
    image_file = request.FILES.get("qr_image")
    if not image_file:
        return Response({"detail": "Please choose an image file ('qr_image')."}, status=400)
    if image_file.size > 2 * 1024 * 1024:
        return Response({"detail": "QR image must be 2 MB or smaller."}, status=400)

    try:
        img = Image.open(image_file)
        img.verify()
        image_file.seek(0)
    except (UnidentifiedImageError, Exception):
        return Response({"detail": "Invalid image file. Upload a PNG, JPG, or WebP QR code."}, status=400)

    config = ArcadeConfig.get_solo()
    if config.upi_qr_image:
        config.upi_qr_image.delete(save=False)
    config.upi_qr_image = image_file
    config.save(update_fields=["upi_qr_image", "updated_at"])

    log_admin_action(
        request,
        action="QR_UPDATED",
        target_model="ArcadeConfig",
        target_id="1",
        details={"filename": config.upi_qr_image.name},
    )
    return Response(
        {
            "detail": "UPI QR image updated successfully.",
            "upi_qr_url": request.build_absolute_uri(config.upi_qr_image.url),
        }
    )


@api_view(["GET", "PUT"])
@permission_classes([IsAdminUser])
def admin_spin_prizes(request):
    if request.method == "GET":
        prizes = SpinPrize.objects.order_by("slot_number")
        return Response(
            [
                {
                    "id": p.id,
                    "slot_number": p.slot_number,
                    "label": p.label,
                    "is_winning_prize": p.is_winning_prize,
                    "is_milestone_only": p.is_milestone_only,
                    "discount_percent": p.discount_percent,
                    "original_price": str(p.original_price) if p.original_price is not None else None,
                    "combo_price": str(p.combo_price) if p.combo_price is not None else None,
                    "probability_weight": p.probability_weight,
                    "total_stock": p.total_stock,
                    "remaining_stock": p.remaining_stock,
                    "coupon_expiry_hours": p.coupon_expiry_hours,
                    "is_active": p.is_active,
                }
                for p in prizes
            ]
        )

    items = request.data if isinstance(request.data, list) else request.data.get("prizes", [])
    if not isinstance(items, list) or not items:
        return Response({"detail": "Provide a list of spin prize configurations."}, status=400)

    for item in items:
        slot_num = item.get("slot_number")
        prize = SpinPrize.objects.filter(slot_number=slot_num).first()
        if not prize:
            continue
        if "label" in item:
            prize.label = str(item["label"]).strip()[:150]
        if "is_winning_prize" in item:
            prize.is_winning_prize = bool(item["is_winning_prize"])
        if "is_active" in item:
            prize.is_active = bool(item["is_active"])
        if "probability_weight" in item:
            prize.probability_weight = max(0, int(item["probability_weight"]))
        if "total_stock" in item:
            prize.total_stock = max(0, int(item["total_stock"]))
        if "remaining_stock" in item:
            prize.remaining_stock = min(prize.total_stock, max(0, int(item["remaining_stock"])))
        if "original_price" in item:
            raw_orig = item["original_price"]
            prize.original_price = Decimal(str(raw_orig)) if raw_orig not in (None, "") else None
        if "combo_price" in item:
            raw_price = item["combo_price"]
            prize.combo_price = Decimal(str(raw_price)) if raw_price not in (None, "") else None
        if "discount_percent" in item:
            raw_disc = item["discount_percent"]
            prize.discount_percent = int(raw_disc) if raw_disc not in (None, "") else None
        if "coupon_expiry_hours" in item:
            prize.coupon_expiry_hours = max(1, int(item["coupon_expiry_hours"]))
        prize.save()

    log_admin_action(
        request,
        action="SPIN_PRIZES_UPDATED",
        target_model="SpinPrize",
        target_id="all",
        details={"count": len(items)},
    )
    return Response({"detail": "Spin wheel prizes updated."})


@api_view(["GET", "POST"])
@permission_classes([IsAdminUser])
def admin_ledger(request):
    if request.method == "GET":
        entries = SalesExpenseEntry.objects.order_by("-recorded_at", "-created_at")
        paginator = PageNumberPagination()
        paginator.page_size = 50
        page = paginator.paginate_queryset(entries, request)

        sales_agg = SalesExpenseEntry.objects.aggregate(
            twister_sales=Sum("amount", filter=Q(entry_type="SALE", category="TWISTER_SALES")),
            juice_sales=Sum("amount", filter=Q(entry_type="SALE", category="JUICE_SALES")),
            combo_sales=Sum("amount", filter=Q(entry_type="SALE", category="COMBO_SALES")),
            prize_expenses=Sum("amount", filter=Q(entry_type="EXPENSE", category="PRIZE_EXPENSE")),
            inventory_purchases=Sum("amount", filter=Q(entry_type="EXPENSE", category="INVENTORY_PURCHASE")),
            other_expenses=Sum("amount", filter=Q(entry_type="EXPENSE", category="OTHER_EXPENSE")),
            total_food_sales=Sum("amount", filter=Q(entry_type="SALE")),
            total_expenses=Sum("amount", filter=Q(entry_type="EXPENSE")),
        )
        game_collections = Decimal(
            Payment.objects.filter(status__in=[PaymentStatus.DECLARED, PaymentStatus.VERIFIED]).aggregate(
                total=Sum("amount")
            )["total"]
            or 0
        )
        food_sales = Decimal(sales_agg["total_food_sales"] or 0)
        total_expenses = Decimal(sales_agg["total_expenses"] or 0)
        total_sales = food_sales + game_collections
        gross_profit = total_sales
        net_profit = total_sales - total_expenses

        res = paginator.get_paginated_response(
            [
                {
                    "id": e.id,
                    "entry_type": e.entry_type,
                    "category": e.category,
                    "category_label": e.get_category_display(),
                    "description": e.description,
                    "quantity": e.quantity,
                    "amount": str(e.amount),
                    "recorded_at": e.recorded_at,
                }
                for e in page
            ]
        )
        res.data["summary"] = {
            "twister_sales": f"{Decimal(sales_agg['twister_sales'] or 0):.2f}",
            "juice_sales": f"{Decimal(sales_agg['juice_sales'] or 0):.2f}",
            "combo_sales": f"{Decimal(sales_agg['combo_sales'] or 0):.2f}",
            "food_sales_total": f"{food_sales:.2f}",
            "game_collections": f"{game_collections:.2f}",
            "total_sales": f"{total_sales:.2f}",
            "prize_expenses": f"{Decimal(sales_agg['prize_expenses'] or 0):.2f}",
            "inventory_purchases": f"{Decimal(sales_agg['inventory_purchases'] or 0):.2f}",
            "other_expenses": f"{Decimal(sales_agg['other_expenses'] or 0):.2f}",
            "total_expenses": f"{total_expenses:.2f}",
            "gross_profit": f"{gross_profit:.2f}",
            "estimated_net_profit": f"{net_profit:.2f}",
        }
        return res

    data = request.data
    category = (data.get("category") or "").strip().upper()
    valid_cats = dict(SalesExpenseEntry.CATEGORY_CHOICES)
    if category not in valid_cats:
        return Response({"category": "Invalid sales/expense category."}, status=400)

    entry_type = "SALE" if category.endswith("_SALES") else "EXPENSE"
    try:
        amount = Decimal(str(data.get("amount")))
        if amount < 0:
            raise ValueError
    except (InvalidOperation, ValueError, TypeError):
        return Response({"amount": "Enter a valid non-negative amount."}, status=400)

    try:
        quantity = max(1, int(data.get("quantity", 1)))
    except (TypeError, ValueError):
        quantity = 1

    entry = SalesExpenseEntry.objects.create(
        entry_type=entry_type,
        category=category,
        description=(data.get("description") or "").strip()[:200],
        quantity=quantity,
        amount=amount,
        recorded_by=request.user,
    )
    log_admin_action(
        request,
        action="LEDGER_ENTRY_ADDED",
        target_model="SalesExpenseEntry",
        target_id=str(entry.id),
        details={"category": category, "amount": str(amount)},
    )
    return Response({"id": entry.id, "detail": f"Saved {entry.get_category_display()} ₹{amount}."}, status=201)


@api_view(["DELETE"])
@permission_classes([IsAdminUser])
def admin_ledger_delete(request, entry_id: int):
    entry = SalesExpenseEntry.objects.filter(pk=entry_id).first()
    if not entry:
        return Response({"detail": "Entry not found."}, status=404)
    entry.delete()
    log_admin_action(request, "LEDGER_ENTRY_DELETED", "SalesExpenseEntry", str(entry_id))
    return Response({"detail": "Entry removed."})

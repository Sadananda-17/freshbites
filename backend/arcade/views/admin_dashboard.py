import csv
from decimal import Decimal
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAdminUser
from rest_framework.response import Response

from arcade.models import (
    AdminAuditLog,
    ArcadeConfig,
    Coupon,
    CouponStatus,
    DontTapRedAttempt,
    GameEntry,
    GameType,
    LeaderboardScore,
    Payment,
    PaymentStatus,
    Player,
    Reward,
    RewardStatus,
    SalesExpenseEntry,
    SpinResult,
    StockReplenishmentLog,
    TimerAttempt,
)
from arcade.views.players import compute_reaction_rank


def _paginate(request, queryset, serializer_fn, default_size=25):
    paginator = PageNumberPagination()
    try:
        paginator.page_size = min(max(1, int(request.query_params.get("page_size", default_size))), 100)
    except (TypeError, ValueError):
        paginator.page_size = default_size
    page = paginator.paginate_queryset(queryset, request)
    return paginator.get_paginated_response([serializer_fn(item) for item in page])


@api_view(["GET"])
@permission_classes([IsAdminUser])
def admin_overview(request):
    config = ArcadeConfig.get_solo()

    payment_stats = Payment.objects.aggregate(
        total=Count("id"),
        declared=Count("id", filter=Q(status__in=[PaymentStatus.DECLARED, PaymentStatus.VERIFIED])),
        pending=Count("id", filter=Q(status=PaymentStatus.PENDING)),
        rejected=Count("id", filter=Q(status=PaymentStatus.REJECTED)),
        game_collections=Sum("amount", filter=Q(status__in=[PaymentStatus.DECLARED, PaymentStatus.VERIFIED])),
    )

    entries_by_game = {
        row["game_type"]: row["count"]
        for row in GameEntry.objects.values("game_type").annotate(count=Count("id"))
    }

    coupon_stats = Coupon.objects.aggregate(
        issued=Count("id"),
        redeemed=Count("id", filter=Q(status=CouponStatus.REDEEMED)),
        active=Count("id", filter=Q(status=CouponStatus.ACTIVE)),
    )

    chikki_dist = Reward.objects.filter(
        source_game=GameType.DONT_TAP_RED,
        status__in=[RewardStatus.ISSUED, RewardStatus.REDEEMED],
    ).aggregate(
        total=Count("id"),
        collected=Count("id", filter=Q(status=RewardStatus.REDEEMED)),
        c20=Count("id", filter=Q(reward_type="CHIKKI_20")),
        c10=Count("id", filter=Q(reward_type="CHIKKI_10")),
        c5=Count("id", filter=Q(reward_type="CHIKKI_5")),
    )
    free_juice_dist = Reward.objects.filter(
        reward_type="FREE_JUICE",
        status__in=[RewardStatus.ISSUED, RewardStatus.REDEEMED],
    ).count()

    # Sales & Profit calculations (never count discounts as cash revenue!)
    sales_agg = SalesExpenseEntry.objects.aggregate(
        food_sales=Sum("amount", filter=Q(entry_type="SALE")),
        expenses=Sum("amount", filter=Q(entry_type="EXPENSE")),
    )
    game_collections = Decimal(payment_stats["game_collections"] or 0)
    food_sales = Decimal(sales_agg["food_sales"] or 0)
    expenses = Decimal(sales_agg["expenses"] or 0)
    total_sales = food_sales + game_collections
    gross_profit = total_sales
    estimated_net_profit = total_sales - expenses

    interval = config.free_juice_milestone_interval or 100
    next_milestone = ((config.global_spin_counter // interval) + 1) * interval

    return Response(
        {
            "players_total": Player.objects.count(),
            "payments": {
                "total_declarations": payment_stats["total"] or 0,
                "active_or_declared": payment_stats["declared"] or 0,
                "pending": payment_stats["pending"] or 0,
                "rejected": payment_stats["rejected"] or 0,
                "game_collections": f"{game_collections:.2f}",
            },
            "participation": {
                "total_entries": GameEntry.objects.count(),
                "timer_entries": entries_by_game.get(GameType.BEAT_THE_TIMER, 0),
                "timer_attempts": TimerAttempt.objects.count(),
                "spin_entries": entries_by_game.get(GameType.SPIN_AND_WIN, 0),
                "spins_played": SpinResult.objects.count(),
                "red_entries": entries_by_game.get(GameType.DONT_TAP_RED, 0),
                "red_completed": DontTapRedAttempt.objects.filter(status="COMPLETED").count(),
            },
            "milestone": {
                "global_spin_counter": config.global_spin_counter,
                "interval": interval,
                "next_free_juice_spin": next_milestone,
                "free_juice_stock": config.free_juice_stock,
                "free_juice_distributed": free_juice_dist,
            },
            "chikki_inventory": {
                "remaining": {
                    "20": config.chikki_stock_20,
                    "10": config.chikki_stock_10,
                    "5": config.chikki_stock_5,
                    "total": config.chikki_stock_20 + config.chikki_stock_10 + config.chikki_stock_5,
                },
                "distributed": {
                    "20": chikki_dist["c20"] or 0,
                    "10": chikki_dist["c10"] or 0,
                    "5": chikki_dist["c5"] or 0,
                    "total": chikki_dist["total"] or 0,
                    "collected": chikki_dist["collected"] or 0,
                },
            },
            "coupons": coupon_stats,
            "financials": {
                "food_sales": f"{food_sales:.2f}",
                "game_collections": f"{game_collections:.2f}",
                "total_sales": f"{total_sales:.2f}",
                "total_expenses": f"{expenses:.2f}",
                "gross_profit": f"{gross_profit:.2f}",
                "estimated_net_profit": f"{estimated_net_profit:.2f}",
            },
        }
    )


@api_view(["GET"])
@permission_classes([IsAdminUser])
def admin_players_list(request):
    qs = Player.objects.select_related("leaderboard_score").annotate(
        payments_count=Count("payments", distinct=True),
        entries_count=Count("game_entries", distinct=True),
        coupons_count=Count("coupons", distinct=True),
    ).order_by("-created_at")

    search = (request.query_params.get("search") or "").strip()
    if search:
        qs = qs.filter(
            Q(player_code__icontains=search)
            | Q(full_name__icontains=search)
            | Q(nickname__icontains=search)
        )

    def serialize(p: Player):
        lb = getattr(p, "leaderboard_score", None)
        return {
            "id": p.id,
            "player_code": p.player_code,
            "display_name": p.public_display_name,
            "full_name": p.full_name,
            "nickname": p.nickname,
            "created_at": p.created_at,
            "payments_count": p.payments_count,
            "entries_count": p.entries_count,
            "coupons_count": p.coupons_count,
            "best_reaction_ms": lb.best_time_ms if lb else None,
            "is_flagged": lb.is_flagged if lb else False,
        }

    return _paginate(request, qs, serialize)


@api_view(["GET"])
@permission_classes([IsAdminUser])
def admin_player_detail(request, player_code: str):
    player = Player.objects.filter(player_code=player_code.upper()).first()
    if not player:
        return Response({"detail": "Player not found."}, status=status.HTTP_404_NOT_FOUND)

    payments = Payment.objects.filter(player=player).order_by("-submitted_at")
    attempts = TimerAttempt.objects.filter(player=player).order_by("-started_at")
    spins = SpinResult.objects.filter(player=player).select_related("coupon").order_by("-spun_at")
    reds = DontTapRedAttempt.objects.filter(player=player).select_related("reward__coupon").order_by("-started_at")
    coupons = Coupon.objects.filter(player=player).select_related("redemption").order_by("-created_at")
    best = LeaderboardScore.objects.filter(player=player).first()

    return Response(
        {
            "player": {
                "id": player.id,
                "player_code": player.player_code,
                "display_name": player.public_display_name,
                "created_at": player.created_at,
                "rank": compute_reaction_rank(player.id) if (best and not best.is_flagged) else None,
                "best_reaction_ms": best.best_time_ms if best else None,
            },
            "payments": [
                {
                    "id": p.id,
                    "game_type": p.game_type,
                    "amount": str(p.amount),
                    "upi_reference": p.upi_reference,
                    "status": p.status,
                    "is_self_declared": p.is_self_declared,
                    "submitted_at": p.submitted_at,
                }
                for p in payments
            ],
            "reaction_attempts": [
                {
                    "id": a.id,
                    "reaction_time_ms": a.reaction_time_ms,
                    "is_false_start": a.is_false_start,
                    "is_suspicious": a.is_suspicious,
                    "started_at": a.started_at,
                }
                for a in attempts
            ],
            "spins": [
                {
                    "id": s.id,
                    "global_spin_number": s.global_spin_number,
                    "prize_label": s.prize_label,
                    "is_win": s.is_win,
                    "coupon_code": s.coupon.code if s.coupon else None,
                    "spun_at": s.spun_at,
                }
                for s in spins
            ],
            "dont_tap_red": [
                {
                    "id": r.id,
                    "score": r.score,
                    "hit_red": r.hit_red,
                    "status": r.status,
                    "reward_title": r.reward.title if hasattr(r, "reward") and r.reward else None,
                    "completed_at": r.completed_at,
                }
                for r in reds
            ],
            "coupons": [
                {
                    "code": c.code,
                    "source_game": c.source_game,
                    "title": c.title,
                    "status": c.status,
                    "redeemed_at": c.redemption.redeemed_at if hasattr(c, "redemption") else None,
                }
                for c in coupons
            ],
        }
    )


@api_view(["GET"])
@permission_classes([IsAdminUser])
def admin_leaderboard_scores(request):
    qs = LeaderboardScore.objects.select_related("player", "best_attempt").order_by(
        "is_flagged", "best_time_ms", "achieved_at", "player_id"
    )

    def serialize(lb: LeaderboardScore):
        return {
            "id": lb.id,
            "player_code": lb.player.player_code,
            "display_name": lb.player.public_display_name,
            "best_reaction_ms": lb.best_time_ms,
            "is_flagged": lb.is_flagged,
            "is_suspicious": lb.best_attempt.is_suspicious if lb.best_attempt else False,
            "suspicious_reason": lb.best_attempt.suspicious_reason if lb.best_attempt else "",
            "achieved_at": lb.achieved_at,
        }

    return _paginate(request, qs, serialize)


@api_view(["GET"])
@permission_classes([IsAdminUser])
def admin_timer_attempts(request):
    qs = TimerAttempt.objects.select_related("player").order_by("-started_at")
    search = (request.query_params.get("search") or "").strip()
    if search:
        qs = qs.filter(
            Q(player__player_code__icontains=search)
            | Q(player__full_name__icontains=search)
            | Q(player__nickname__icontains=search)
        )

    def serialize(a: TimerAttempt):
        return {
            "id": a.id,
            "player_code": a.player.player_code,
            "display_name": a.player.public_display_name,
            "reaction_time_ms": a.reaction_time_ms,
            "is_false_start": a.is_false_start,
            "is_suspicious": a.is_suspicious,
            "suspicious_reason": a.suspicious_reason,
            "started_at": a.started_at,
        }

    return _paginate(request, qs, serialize)


@api_view(["GET"])
@permission_classes([IsAdminUser])
def admin_spins_list(request):
    qs = SpinResult.objects.select_related("player", "coupon").order_by("-spun_at")

    def serialize(s: SpinResult):
        return {
            "id": s.id,
            "global_spin_number": s.global_spin_number,
            "player_code": s.player.player_code,
            "display_name": s.player.public_display_name,
            "slot_number": s.slot_number,
            "prize_label": s.prize_label,
            "is_win": s.is_win,
            "is_milestone_win": s.is_milestone_win,
            "spun_at": s.spun_at,
            "coupon_code": s.coupon.code if s.coupon else None,
            "coupon_status": s.coupon.status if s.coupon else None,
        }

    return _paginate(request, qs, serialize)


@api_view(["GET"])
@permission_classes([IsAdminUser])
def admin_red_attempts_list(request):
    qs = DontTapRedAttempt.objects.select_related("player", "reward__coupon").order_by("-started_at")

    def serialize(r: DontTapRedAttempt):
        rew = getattr(r, "reward", None)
        return {
            "id": r.id,
            "player_code": r.player.player_code,
            "display_name": r.player.public_display_name,
            "score": r.score,
            "hit_red": r.hit_red,
            "duration_ms": r.duration_ms,
            "status": r.status,
            "is_valid": r.is_valid,
            "completed_at": r.completed_at,
            "reward": {
                "id": rew.id,
                "title": rew.title,
                "chikki_value": str(rew.chikki_value),
                "status": rew.status,
                "coupon_code": rew.coupon.code if rew.coupon else None,
            }
            if rew
            else None,
        }

    return _paginate(request, qs, serialize)


@api_view(["GET"])
@permission_classes([IsAdminUser])
def admin_rewards_list(request):
    qs = Reward.objects.select_related("player", "coupon").order_by("-issued_at")
    status_filter = (request.query_params.get("status") or "").strip().upper()
    if status_filter in RewardStatus.values:
        qs = qs.filter(status=status_filter)

    def serialize(r: Reward):
        return {
            "id": r.id,
            "player_code": r.player.player_code,
            "display_name": r.player.public_display_name,
            "source_game": r.source_game,
            "reward_type": r.reward_type,
            "title": r.title,
            "chikki_value": str(r.chikki_value),
            "status": r.status,
            "coupon_code": r.coupon.code if r.coupon else None,
            "issued_at": r.issued_at,
            "collected_at": r.collected_at,
        }

    return _paginate(request, qs, serialize)


@api_view(["GET"])
@permission_classes([IsAdminUser])
def admin_coupons_list(request):
    qs = Coupon.objects.select_related("player", "redemption", "redemption__redeemed_by_admin").order_by("-created_at")
    status_filter = (request.query_params.get("status") or "").strip().upper()
    if status_filter in CouponStatus.values:
        qs = qs.filter(status=status_filter)
    search = (request.query_params.get("search") or "").strip()
    if search:
        qs = qs.filter(
            Q(code__icontains=search)
            | Q(player__player_code__icontains=search)
            | Q(player__nickname__icontains=search)
        )

    def serialize(c: Coupon):
        red = getattr(c, "redemption", None)
        return {
            "id": c.id,
            "code": c.code,
            "player_code": c.player.player_code,
            "display_name": c.player.public_display_name,
            "source_game": c.source_game,
            "title": c.title,
            "original_price": str(c.original_price) if c.original_price is not None else None,
            "final_price": str(c.final_price) if c.final_price is not None else None,
            "reward_value": str(c.reward_value) if c.reward_value is not None else None,
            "status": c.status,
            "expires_at": c.expires_at,
            "created_at": c.created_at,
            "redeemed_at": red.redeemed_at if red else None,
        }

    return _paginate(request, qs, serialize)


@api_view(["GET"])
@permission_classes([IsAdminUser])
def admin_stock_logs(request):
    qs = StockReplenishmentLog.objects.select_related("added_by").order_by("-created_at")

    def serialize(l: StockReplenishmentLog):
        return {
            "id": l.id,
            "item_type": l.item_type,
            "item_label": l.get_item_type_display(),
            "quantity_added": l.quantity_added,
            "new_stock_level": l.new_stock_level,
            "notes": l.notes,
            "added_by": l.added_by.username if l.added_by else "system",
            "created_at": l.created_at,
        }

    return _paginate(request, qs, serialize)


@api_view(["GET"])
@permission_classes([IsAdminUser])
def admin_audit_logs(request):
    qs = AdminAuditLog.objects.select_related("admin_user").order_by("-created_at")

    def serialize(log: AdminAuditLog):
        return {
            "id": log.id,
            "admin_username": log.admin_user.username if log.admin_user else "system",
            "action": log.action,
            "target_model": log.target_model,
            "target_id": log.target_id,
            "details": log.details,
            "ip_address": log.ip_address,
            "created_at": log.created_at,
        }

    return _paginate(request, qs, serialize)


@api_view(["GET"])
@permission_classes([IsAdminUser])
def export_registrations_csv(request):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="freshbites_players.csv"'
    writer = csv.writer(response)
    writer.writerow(["Player ID", "Display Name", "Registered At", "Best Reaction (ms)"])
    players = Player.objects.select_related("leaderboard_score").order_by("-created_at").iterator(chunk_size=500)
    for p in players:
        lb = getattr(p, "leaderboard_score", None)
        writer.writerow(
            [
                p.player_code,
                p.public_display_name,
                p.created_at.isoformat(),
                lb.best_time_ms if lb else "",
            ]
        )
    return response


@api_view(["GET"])
@permission_classes([IsAdminUser])
def export_scores_csv(request):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="freshbites_reaction_leaderboard.csv"'
    writer = csv.writer(response)
    writer.writerow(["Rank", "Player ID", "Display Name", "Reaction Time (ms)", "Flagged", "Achieved At"])
    scores = (
        LeaderboardScore.objects.select_related("player")
        .order_by("is_flagged", "best_time_ms", "achieved_at", "player_id")
        .iterator(chunk_size=500)
    )
    for rank, s in enumerate(scores, start=1):
        writer.writerow(
            [
                rank,
                s.player.player_code,
                s.player.public_display_name,
                s.best_time_ms,
                "YES" if s.is_flagged else "NO",
                s.achieved_at.isoformat(),
            ]
        )
    return response

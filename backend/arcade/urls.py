from django.urls import path
from arcade.views.admin_auth import admin_login, admin_logout, admin_me
from arcade.views.admin_dashboard import (
    admin_audit_logs,
    admin_coupons_list,
    admin_leaderboard_scores,
    admin_overview,
    admin_player_detail,
    admin_players_list,
    admin_red_attempts_list,
    admin_rewards_list,
    admin_spins_list,
    admin_stock_logs,
    admin_timer_attempts,
    export_registrations_csv,
    export_scores_csv,
)
from arcade.views.admin_management import (
    admin_config,
    admin_ledger,
    admin_ledger_delete,
    admin_replenish_stock,
    admin_spin_prizes,
    admin_upload_qr,
)
from arcade.views.admin_payments import (
    admin_list_payments,
    admin_reject_payment,
    admin_verify_payment,
)
from arcade.views.payments import my_payments, submit_payment
from arcade.views.players import player_me, register_player, resume_player
from arcade.views.public import health_check, public_config
from arcade.views.red_game import admin_collect_reward, red_finish, red_start, red_status
from arcade.views.spin_game import admin_redeem_coupon, play_spin, spin_status
from arcade.views.timer_game import (
    admin_toggle_flag_score,
    leaderboard_list,
    timer_start,
    timer_status,
    timer_stop,
)

urlpatterns = [
    path("health/", health_check, name="api-health"),
    path("config/public/", public_config, name="public-config"),
    path("players/register/", register_player, name="player-register"),
    path("players/resume/", resume_player, name="player-resume"),
    path("players/me/", player_me, name="player-me"),
    path("payments/declare/", submit_payment, name="payment-declare"),
    path("payments/submit/", submit_payment, name="payment-submit"),
    path("payments/mine/", my_payments, name="payment-mine"),
    # Game 1: Beat the Time (Reaction Challenge) & Leaderboard
    path("games/timer/status/", timer_status, name="timer-status"),
    path("games/timer/start/", timer_start, name="timer-start"),
    path("games/timer/stop/", timer_stop, name="timer-stop"),
    path("leaderboard/", leaderboard_list, name="leaderboard-list"),
    # Game 2: Spin It & Save It! + Coupons
    path("games/spin/status/", spin_status, name="spin-status"),
    path("games/spin/play/", play_spin, name="spin-play"),
    path("admin/coupons/redeem/", admin_redeem_coupon, name="admin-redeem-coupon"),
    # Game 3: Don't Tap Red + Chikki Rewards
    path("games/red/status/", red_status, name="red-status"),
    path("games/red/start/", red_start, name="red-start"),
    path("games/red/finish/", red_finish, name="red-finish"),
    # Admin Auth & Operations
    path("admin/login/", admin_login, name="admin-login"),
    path("admin/logout/", admin_logout, name="admin-logout"),
    path("admin/me/", admin_me, name="admin-me"),
    path("admin/overview/", admin_overview, name="admin-overview"),
    path("admin/payments/", admin_list_payments, name="admin-list-payments"),
    path("admin/payments/<int:payment_id>/verify/", admin_verify_payment, name="admin-verify-payment"),
    path("admin/payments/<int:payment_id>/reject/", admin_reject_payment, name="admin-reject-payment"),
    path("admin/players/", admin_players_list, name="admin-players"),
    path("admin/players/<str:player_code>/", admin_player_detail, name="admin-player-detail"),
    path("admin/leaderboard-scores/", admin_leaderboard_scores, name="admin-leaderboard-scores"),
    path("admin/leaderboard-scores/<int:score_id>/flag/", admin_toggle_flag_score, name="admin-flag-score"),
    path("admin/timer-attempts/", admin_timer_attempts, name="admin-timer-attempts"),
    path("admin/spins/", admin_spins_list, name="admin-spins"),
    path("admin/red-attempts/", admin_red_attempts_list, name="admin-red-attempts"),
    path("admin/rewards/", admin_rewards_list, name="admin-rewards"),
    path("admin/rewards/<int:reward_id>/collect/", admin_collect_reward, name="admin-collect-reward"),
    path("admin/coupons/", admin_coupons_list, name="admin-coupons"),
    path("admin/stock/replenish/", admin_replenish_stock, name="admin-replenish-stock"),
    path("admin/stock/logs/", admin_stock_logs, name="admin-stock-logs"),
    path("admin/ledger/", admin_ledger, name="admin-ledger"),
    path("admin/ledger/<int:entry_id>/", admin_ledger_delete, name="admin-ledger-delete"),
    path("admin/audit-logs/", admin_audit_logs, name="admin-audit-logs"),
    path("admin/config/", admin_config, name="admin-config"),
    path("admin/config/qr/", admin_upload_qr, name="admin-upload-qr"),
    path("admin/spin-prizes/", admin_spin_prizes, name="admin-spin-prizes"),
    path("admin/export/registrations.csv", export_registrations_csv, name="export-registrations-csv"),
    path("admin/export/scores.csv", export_scores_csv, name="export-scores-csv"),
]

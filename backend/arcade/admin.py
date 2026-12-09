from django.contrib import admin
from .models import (
    AdminAuditLog,
    ArcadeConfig,
    Coupon,
    CouponRedemption,
    DontTapRedAttempt,
    GameEntry,
    LeaderboardScore,
    Payment,
    Player,
    Registration,
    Reward,
    SalesExpenseEntry,
    SpinPrize,
    SpinResult,
    StockReplenishmentLog,
    TimerAttempt,
)

admin.site.register(Player)
admin.site.register(Registration)
admin.site.register(Payment)
admin.site.register(GameEntry)
admin.site.register(TimerAttempt)
admin.site.register(LeaderboardScore)
admin.site.register(SpinPrize)
admin.site.register(SpinResult)
admin.site.register(Coupon)
admin.site.register(CouponRedemption)
admin.site.register(DontTapRedAttempt)
admin.site.register(Reward)
admin.site.register(StockReplenishmentLog)
admin.site.register(SalesExpenseEntry)
admin.site.register(ArcadeConfig)
admin.site.register(AdminAuditLog)

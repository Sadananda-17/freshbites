from django.conf import settings
from django.db import models
from django.utils import timezone


class SalesExpenseEntry(models.Model):
    ENTRY_TYPE_CHOICES = [
        ("SALE", "Cash Sale"),
        ("EXPENSE", "Expense"),
    ]
    CATEGORY_CHOICES = [
        ("TWISTER_SALES", "Twister Sales"),
        ("JUICE_SALES", "Juice Sales"),
        ("COMBO_SALES", "Combo Sales"),
        ("PRIZE_EXPENSE", "Prize Expenses"),
        ("INVENTORY_PURCHASE", "Inventory Purchases"),
        ("OTHER_EXPENSE", "Other Event Expenses"),
    ]

    entry_type = models.CharField(max_length=10, choices=ENTRY_TYPE_CHOICES, db_index=True)
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, db_index=True)
    description = models.CharField(max_length=200, blank=True, default="")
    quantity = models.PositiveIntegerField(default=1)
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    recorded_at = models.DateTimeField(default=timezone.now, db_index=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="ledger_entries",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-recorded_at", "-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(amount__gte=0),
                name="chk_ledger_amount_non_negative",
            )
        ]

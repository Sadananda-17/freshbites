from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from arcade.models import AdminAuditLog, ArcadeConfig, GameEntry, GameType, Payment, PaymentStatus, Player

User = get_user_model()


class Phase3AdminPaymentTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        ArcadeConfig.get_solo()
        self.admin = User.objects.create_superuser(
            username="stall_admin",
            email="admin@freshbites.local",
            password="StrongAdminPassword123!",
        )
        self.regular_user = User.objects.create_user(
            username="not_admin",
            password="UserPassword123!",
        )

    def test_admin_auth_guards_and_legacy_pending_payment_controls(self):
        player = Player.objects.create(full_name="Kiran", nickname="Kiran")
        pending_payment = Payment.objects.create(
            player=player,
            game_type=GameType.BEAT_THE_TIMER,
            amount="5.00",
            upi_reference="UTRLEGACY001",
            is_self_declared=False,
            status=PaymentStatus.PENDING,
        )

        # Non-staff user cannot log in to admin
        bad_login = self.client.post(
            "/api/admin/login/",
            {"username": "not_admin", "password": "UserPassword123!"},
            format="json",
        )
        self.assertEqual(bad_login.status_code, 401)

        # Unauthenticated admin action blocked
        unauth = self.client.post(f"/api/admin/payments/{pending_payment.id}/verify/")
        self.assertEqual(unauth.status_code, 401)

        login = self.client.post(
            "/api/admin/login/",
            {"username": "stall_admin", "password": "StrongAdminPassword123!"},
            format="json",
        )
        self.assertEqual(login.status_code, 200)
        admin_token = login.data["token"]

        verify = self.client.post(
            f"/api/admin/payments/{pending_payment.id}/verify/",
            HTTP_AUTHORIZATION=f"Token {admin_token}",
        )
        self.assertEqual(verify.status_code, 200)
        self.assertEqual(verify.data["payment"]["status"], PaymentStatus.VERIFIED)
        self.assertEqual(GameEntry.objects.count(), 1)

        # Duplicate verification blocked
        dup = self.client.post(
            f"/api/admin/payments/{pending_payment.id}/verify/",
            HTTP_AUTHORIZATION=f"Token {admin_token}",
        )
        self.assertEqual(dup.status_code, 409)
        self.assertTrue(AdminAuditLog.objects.filter(action="PAYMENT_VERIFIED").exists())

    def test_admin_reject_pending_payment_does_not_unlock_game(self):
        player = Player.objects.create(full_name="Riya", nickname="Riya")
        pending_payment = Payment.objects.create(
            player=player,
            game_type=GameType.BEAT_THE_TIMER,
            amount="5.00",
            upi_reference="UTRREJECT001",
            is_self_declared=False,
            status=PaymentStatus.PENDING,
        )
        login = self.client.post(
            "/api/admin/login/",
            {"username": "stall_admin", "password": "StrongAdminPassword123!"},
            format="json",
        )
        admin_token = login.data["token"]

        rej = self.client.post(
            f"/api/admin/payments/{pending_payment.id}/reject/",
            {"reason": "Not received"},
            HTTP_AUTHORIZATION=f"Token {admin_token}",
            format="json",
        )
        self.assertEqual(rej.status_code, 200)
        self.assertEqual(rej.data["payment"]["status"], PaymentStatus.REJECTED)
        self.assertEqual(GameEntry.objects.count(), 0)

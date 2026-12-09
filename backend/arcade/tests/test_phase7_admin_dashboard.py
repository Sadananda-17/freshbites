import io
import shutil
import tempfile
from PIL import Image
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from arcade.models import GameType

User = get_user_model()
_TMP_MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=_TMP_MEDIA)
class Phase7AdminDashboardTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(_TMP_MEDIA, ignore_errors=True)
    def setUp(self):
        self.client = APIClient()
        call_command("seed_arcade")
        self.admin = User.objects.create_superuser("admin_d", "d@fb.local", "AdminPass123!")
        login = self.client.post(
            "/api/admin/login/",
            {"username": "admin_d", "password": "AdminPass123!"},
            format="json",
        )
        self.admin_token = login.data["token"]

    def test_admin_overview_sales_profit_ledger_qr_and_csv(self):
        reg = self.client.post("/api/players/register/", {"display_name": "Deepak"}, format="json")
        p_code = reg.data["player"]["player_code"]
        p_token = reg.data["player_token"]
        self.client.post(
            "/api/payments/declare/",
            {"game_type": GameType.BEAT_THE_TIMER},
            HTTP_X_PLAYER_TOKEN=p_token,
            format="json",
        )

        # Record real food sales and expenses
        self.client.post(
            "/api/admin/ledger/",
            {"category": "TWISTER_SALES", "quantity": 10, "amount": "500.00"},
            HTTP_AUTHORIZATION=f"Token {self.admin_token}",
            format="json",
        )
        self.client.post(
            "/api/admin/ledger/",
            {"category": "INVENTORY_PURCHASE", "quantity": 1, "amount": "200.00"},
            HTTP_AUTHORIZATION=f"Token {self.admin_token}",
            format="json",
        )

        ov = self.client.get("/api/admin/overview/", HTTP_AUTHORIZATION=f"Token {self.admin_token}")
        self.assertEqual(ov.status_code, 200)
        self.assertEqual(ov.data["players_total"], 1)
        self.assertEqual(ov.data["payments"]["game_collections"], "5.00")
        self.assertEqual(ov.data["financials"]["food_sales"], "500.00")
        self.assertEqual(ov.data["financials"]["total_expenses"], "200.00")
        self.assertEqual(ov.data["financials"]["estimated_net_profit"], "305.00")

        # CSV export
        csv_reg = self.client.get(
            "/api/admin/export/registrations.csv",
            HTTP_AUTHORIZATION=f"Token {self.admin_token}",
        )
        self.assertEqual(csv_reg.status_code, 200)
        self.assertIn(p_code, csv_reg.content.decode())

        # QR upload
        buf = io.BytesIO()
        Image.new("RGB", (120, 120), color=(255, 107, 0)).save(buf, format="PNG")
        buf.seek(0)
        qr_file = SimpleUploadedFile("upi_qr.png", buf.read(), content_type="image/png")
        qr_res = self.client.post(
            "/api/admin/config/qr/",
            {"qr_image": qr_file},
            HTTP_AUTHORIZATION=f"Token {self.admin_token}",
        )
        self.assertEqual(qr_res.status_code, 200)

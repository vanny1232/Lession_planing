from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import override_settings
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import AcledaPayment
from .services import AcledaGateway

User = get_user_model()


@override_settings(
    ACLEDA_BASE_URL="https://epaymentuat.acledabank.com.kh",
    ACLEDA_MERCHANT_NAME="MERCHANTNAME",
    ACLEDA_MERCHANT_ID="merchant-id",
    ACLEDA_LOGIN_ID="merchant-login",
    ACLEDA_PASSWORD="merchant-password",
    ACLEDA_SECRET_KEY="top-secret",
    ACLEDA_DEFAULT_SUCCESS_URL="https://merchant.example.com/success",
    ACLEDA_DEFAULT_ERROR_URL="https://merchant.example.com/error",
    ACLEDA_DEFAULT_CALLBACK_URL="https://merchant.example.com/callback",
)
class AcledaPaymentApiTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username="teacher-pay",
            email="teacher-pay@example.com",
            password="strongpass123",
            role=User.Roles.TEACHER,
        )
        self.client.force_authenticate(self.user)

    def test_create_mpgs_payment_only_saves_local_record(self):
        response = self.client.post(
            reverse("acleda-payment-list"),
            {
                "integration_type": AcledaPayment.IntegrationType.MPGS_CARD,
                "purchase_amount": "12.50",
                "purchase_currency": "usd",
                "purchase_description": "Lesson subscription",
                "item": "1",
                "quantity": 1,
                "expiry_time": 5,
            },
            format="json",
        )

        payment = AcledaPayment.objects.get()
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(payment.status, AcledaPayment.Status.CREATED)
        self.assertEqual(payment.payment_card, 1)
        self.assertEqual(payment.session_id, "")
        self.assertIsNone(payment.payment_token_id)
        self.assertIsNone(response.data["redirect_data"])

    @patch("payments.services.AcledaGateway._post_json")
    def test_open_session_for_mpgs_payment_returns_redirect_data(self, mocked_post_json):
        payment = AcledaPayment.objects.create(
            created_by=self.user,
            integration_type=AcledaPayment.IntegrationType.MPGS_CARD,
            status=AcledaPayment.Status.CREATED,
            txid="TXOPENMPGS",
            invoice_id="INVOPENMPGS",
            purchase_amount="12.50",
            purchase_currency="USD",
            purchase_date="2026-04-06",
            purchase_description="Lesson subscription",
            item="1",
            quantity=1,
            expiry_time=5,
            success_url="https://merchant.example.com/success",
            error_url="https://merchant.example.com/error",
        )
        mocked_post_json.return_value = {
            "result": {
                "code": 0,
                "errorDetails": "SUCCESS",
                "sessionid": "session-123",
                "xTran": {"paymentTokenid": "token-123"},
            }
        }

        response = self.client.post(
            reverse("acleda-payment-open-session", args=[payment.id]),
            format="json",
        )

        payment.refresh_from_db()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(payment.status, AcledaPayment.Status.SESSION_OPENED)
        self.assertEqual(response.data["redirect_data"]["fields"]["paymentCard"], "1")
        self.assertEqual(mocked_post_json.call_args.args[0], AcledaGateway().open_session_url)
        self.assertEqual(
            mocked_post_json.call_args.args[1]["xpayTransaction"]["paymentCard"],
            "1",
        )

    @patch("payments.services.AcledaGateway._post_json")
    def test_open_session_for_direct_khqr_returns_qr_value(self, mocked_post_json):
        payment = AcledaPayment.objects.create(
            created_by=self.user,
            integration_type=AcledaPayment.IntegrationType.DIRECT_KHQR,
            status=AcledaPayment.Status.CREATED,
            txid="TXDIRECTKHQR",
            invoice_id="INVDIRECTKHQR",
            purchase_amount="25.00",
            purchase_currency="USD",
            purchase_date="2026-04-06",
            purchase_description="Direct KHQR",
            item="1",
            quantity=1,
            expiry_time=5,
            operation_type=5,
            terminal_id="ABC",
            counter_id="Counter 1",
        )
        mocked_post_json.return_value = {
            "result": {
                "code": 0,
                "errorDetails": "SUCCESS",
                "sessionid": "session-456",
                "xTran": {"paymentTokenid": "token-456"},
            },
            "qrValue": "000201010212TESTQR",
        }

        response = self.client.post(
            reverse("acleda-payment-open-session", args=[payment.id]),
            format="json",
        )

        payment.refresh_from_db()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(payment.operation_type, 5)
        self.assertEqual(response.data["qr_value"], "000201010212TESTQR")
        self.assertIsNone(response.data["redirect_data"])
        self.assertEqual(
            mocked_post_json.call_args.args[1]["xpayTransaction"]["operationType"],
            "5",
        )

    def test_open_session_cannot_be_called_twice(self):
        payment = AcledaPayment.objects.create(
            created_by=self.user,
            integration_type=AcledaPayment.IntegrationType.ACCOUNT_WALLET,
            status=AcledaPayment.Status.SESSION_OPENED,
            txid="TXOPENED",
            invoice_id="INVOPENED",
            purchase_amount="1.00",
            purchase_currency="USD",
            purchase_date="2026-04-06",
            purchase_description="Opened payment",
            item="1",
            quantity=1,
            expiry_time=5,
            success_url="https://merchant.example.com/success",
            error_url="https://merchant.example.com/error",
            session_id="session-opened",
            payment_token_id="token-opened",
        )

        response = self.client.post(
            reverse("acleda-payment-open-session", args=[payment.id]),
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("already been called", response.data["detail"])

    def test_create_deeplink_requires_callback_url_and_device(self):
        response = self.client.post(
            reverse("acleda-payment-list"),
            {
                "integration_type": AcledaPayment.IntegrationType.DEEPLINK,
                "purchase_amount": "10.00",
                "purchase_currency": "USD",
                "purchase_description": "DeepLink purchase",
                "item": "1",
                "quantity": 1,
                "expiry_time": 5,
            },
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("opr_device", str(response.data))

    @patch("payments.services.AcledaGateway._post_json")
    def test_refresh_status_updates_successful_payment(self, mocked_post_json):
        payment = AcledaPayment.objects.create(
            created_by=self.user,
            integration_type=AcledaPayment.IntegrationType.ACCOUNT_WALLET,
            status=AcledaPayment.Status.SESSION_OPENED,
            txid="TX123",
            invoice_id="INV123",
            purchase_amount="1.00",
            purchase_currency="USD",
            purchase_date="2026-04-06",
            purchase_description="Wallet payment",
            item="1",
            quantity=1,
            expiry_time=5,
            success_url="https://merchant.example.com/success",
            error_url="https://merchant.example.com/error",
            payment_token_id="token-789",
            session_id="session-789",
        )
        mocked_post_json.return_value = {
            "code": 0,
            "errorDetails": "SUCCESS",
            "coreRefNum": "FT221190F2J9PNL2",
            "xTran": {
                "paymentTokenid": "token-789",
                "confirmDate": 1770000000000,
            },
        }

        response = self.client.post(
            reverse("acleda-payment-refresh-status", args=[payment.id]),
            format="json",
        )

        payment.refresh_from_db()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(payment.status, AcledaPayment.Status.SUCCESS)
        self.assertEqual(payment.core_ref_num, "FT221190F2J9PNL2")
        self.assertIsNotNone(payment.confirmed_at)

    def test_callback_updates_payment_status(self):
        payment = AcledaPayment.objects.create(
            created_by=self.user,
            integration_type=AcledaPayment.IntegrationType.MPGS_CARD,
            status=AcledaPayment.Status.SESSION_OPENED,
            txid="TXCALLBACK",
            invoice_id="INVCALLBACK",
            purchase_amount="50.00",
            purchase_currency="USD",
            purchase_date="2026-04-06",
            purchase_description="Callback payment",
            item="1",
            quantity=1,
            expiry_time=5,
            success_url="https://merchant.example.com/success",
            error_url="https://merchant.example.com/error",
            payment_token_id="token-callback",
            session_id="session-callback",
        )

        response = self.client.post(
            reverse("acleda-payment-callback"),
            {
                "_maskedCard": "385555xxxx0005",
                "_paymenttokenid": "token-callback",
                "_resultCode": 0,
                "_paymentresult": "SUCCESS",
                "_paymenttype": "DINERS_CLUB CREDIT",
                "_amount": "5000",
                "_transactionid": "998437435",
            },
            format="json",
        )

        payment.refresh_from_db()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(payment.status, AcledaPayment.Status.SUCCESS)
        self.assertEqual(payment.bank_transaction_id, "998437435")
        self.assertEqual(payment.masked_card, "385555xxxx0005")

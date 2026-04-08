import hashlib
import hmac
import json
from dataclasses import dataclass
from decimal import Decimal
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings

from .models import AcledaPayment


class AcledaGatewayError(Exception):
    pass


class AcledaGatewayConfigurationError(AcledaGatewayError):
    pass


class AcledaGatewayRequestError(AcledaGatewayError):
    pass


class AcledaGatewayResponseError(AcledaGatewayError):
    pass


@dataclass
class AcledaGatewayConfig:
    base_url: str
    merchant_name: str
    merchant_id: str
    login_id: str
    password: str
    secret_key: str
    timeout: int


def coalesce(mapping, *keys):
    for key in keys:
        if key in mapping and mapping[key] not in (None, ""):
            return mapping[key]
    return None


def parse_int(value, default=None):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def format_amount(value: Decimal) -> str:
    text = format(value, "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text or "0"


class AcledaGateway:
    def __init__(self):
        self.config = AcledaGatewayConfig(
            base_url=getattr(settings, "ACLEDA_BASE_URL", "").rstrip("/"),
            merchant_name=getattr(settings, "ACLEDA_MERCHANT_NAME", "").strip("/"),
            merchant_id=getattr(settings, "ACLEDA_MERCHANT_ID", ""),
            login_id=getattr(settings, "ACLEDA_LOGIN_ID", ""),
            password=getattr(settings, "ACLEDA_PASSWORD", ""),
            secret_key=getattr(settings, "ACLEDA_SECRET_KEY", ""),
            timeout=int(getattr(settings, "ACLEDA_TIMEOUT", 30)),
        )

    @property
    def payment_page_url(self):
        return f"{self.config.base_url}/{self.config.merchant_name}/paymentPage.jsp"

    @property
    def connector_base_url(self):
        return (
            f"{self.config.base_url}/{self.config.merchant_name}"
            "/XPAYConnectorServiceInterfaceImplV2/XPAYConnectorServiceInterfaceImplV2RS"
        )

    @property
    def open_session_url(self):
        return f"{self.connector_base_url}/openSessionV2"

    @property
    def txn_status_url(self):
        return f"{self.connector_base_url}/getTxnStatus"

    def validate_configuration(self):
        required_values = {
            "ACLEDA_BASE_URL": self.config.base_url,
            "ACLEDA_MERCHANT_NAME": self.config.merchant_name,
            "ACLEDA_MERCHANT_ID": self.config.merchant_id,
            "ACLEDA_LOGIN_ID": self.config.login_id,
            "ACLEDA_PASSWORD": self.config.password,
            "ACLEDA_SECRET_KEY": self.config.secret_key,
        }
        missing = [name for name, value in required_values.items() if not value]
        if missing:
            raise AcledaGatewayConfigurationError(
                f"Missing ACLEDA configuration: {', '.join(sorted(missing))}."
            )

    def generate_hmac_sha512_hex(self, message: str) -> str:
        digest = hmac.new(
            self.config.secret_key.encode("utf-8"),
            message.encode("utf-8"),
            hashlib.sha512,
        ).hexdigest()
        return digest.upper()

    def build_open_session_payload(self, payment: AcledaPayment) -> dict:
        xpay_transaction = {
            "txid": payment.txid,
            "purchaseAmount": format_amount(payment.purchase_amount),
            "purchaseCurrency": payment.purchase_currency,
            "purchaseDate": payment.purchase_date.strftime("%d-%m-%Y"),
            "purchaseDesc": payment.purchase_description,
            "invoiceid": payment.invoice_id,
            "item": payment.item,
            "quantity": str(payment.quantity),
            "expiryTime": str(payment.expiry_time),
        }

        if payment.integration_type == AcledaPayment.IntegrationType.MPGS_CARD:
            xpay_transaction["paymentCard"] = "1"
        elif payment.integration_type == AcledaPayment.IntegrationType.KHQR:
            xpay_transaction["operationType"] = "3"
        elif payment.integration_type == AcledaPayment.IntegrationType.DIRECT_KHQR:
            xpay_transaction["operationType"] = "5"
            xpay_transaction["terminalId"] = payment.terminal_id
            xpay_transaction["counterId"] = payment.counter_id
        elif payment.integration_type == AcledaPayment.IntegrationType.DEEPLINK:
            xpay_transaction["oprDevice"] = payment.opr_device
            xpay_transaction["callBackUrl"] = payment.callback_url

        hash_message = (
            f"{self.config.merchant_id}"
            f"{self.config.login_id}"
            f"{self.config.password}"
            f"{payment.txid}"
        )
        return {
            "loginId": self.config.login_id,
            "password": self.config.password,
            "merchantID": self.config.merchant_id,
            "hash": self.generate_hmac_sha512_hex(hash_message),
            "xpayTransaction": xpay_transaction,
        }

    def build_payment_page_payload(self, payment: AcledaPayment) -> dict:
        fields = {
            "merchantID": self.config.merchant_id,
            "sessionid": payment.session_id,
            "paymenttokenid": payment.payment_token_id,
            "description": payment.purchase_description,
            "expirytime": str(payment.expiry_time),
            "amount": format_amount(payment.purchase_amount),
            "quantity": str(payment.quantity),
            "item": payment.item,
            "invoiceid": payment.invoice_id,
            "currencytype": payment.purchase_currency,
            "transactionID": payment.txid,
            "paymentCard": "1"
            if payment.integration_type == AcledaPayment.IntegrationType.MPGS_CARD
            else "0",
        }

        if payment.success_url:
            fields["successUrlToReturn"] = payment.success_url
        if payment.error_url:
            fields["errorUrl"] = payment.error_url
        if payment.integration_type == AcledaPayment.IntegrationType.KHQR and payment.operation_type:
            fields["operationType"] = str(payment.operation_type)
        return fields

    def open_session(self, payment: AcledaPayment) -> dict:
        self.validate_configuration()
        payload = self.build_open_session_payload(payment)
        response = self._post_json(self.open_session_url, payload)
        result = response.get("result") or {}
        xtran = result.get("xTran") or {}
        code = parse_int(coalesce(result, "code"), default=-1)
        error_details = coalesce(result, "errorDetails") or "Unknown error"
        session_id = coalesce(result, "sessionid", "sessionId")
        payment_token_id = coalesce(xtran, "paymentTokenid", "paymenttokenid")

        if code != 0:
            raise AcledaGatewayResponseError(f"ACLEDA openSessionV2 failed: {error_details}")
        if not session_id or not payment_token_id:
            raise AcledaGatewayResponseError(
                "ACLEDA openSessionV2 response did not include session_id or payment_token_id."
            )

        return {
            "code": code,
            "error_details": error_details,
            "session_id": session_id,
            "payment_token_id": payment_token_id,
            "qr_value": coalesce(response, "qrValue"),
            "deeplink_url": coalesce(response, "deeplinkUrl"),
            "raw": response,
        }

    def get_txn_status(self, payment_token_id: str) -> dict:
        self.validate_configuration()
        hash_message = (
            f"{self.config.merchant_id}"
            f"{self.config.login_id}"
            f"{self.config.password}"
            f"{payment_token_id}"
        )
        payload = {
            "loginId": self.config.login_id,
            "password": self.config.password,
            "merchantID": self.config.merchant_id,
            "hash": self.generate_hmac_sha512_hex(hash_message),
            "paymentTokenid": payment_token_id,
        }
        response = self._post_json(self.txn_status_url, payload)
        code = parse_int(coalesce(response, "code"), default=-1)
        error_details = coalesce(response, "errorDetails") or "Unknown error"
        if code != 0:
            raise AcledaGatewayResponseError(f"ACLEDA getTxnStatus failed: {error_details}")

        return {
            "code": code,
            "error_details": error_details,
            "core_ref_num": coalesce(response, "coreRefNum"),
            "xtran": response.get("xTran") or {},
            "raw": response,
        }

    def _post_json(self, url: str, payload: dict) -> dict:
        request = Request(
            url=url,
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=self.config.timeout) as response:
                raw_body = response.read().decode("utf-8")
        except HTTPError as exc:
            error_body = exc.read().decode("utf-8", errors="replace")
            raise AcledaGatewayRequestError(
                f"ACLEDA request failed with HTTP {exc.code}: {error_body}"
            ) from exc
        except URLError as exc:
            raise AcledaGatewayRequestError(
                f"ACLEDA request failed: {exc.reason}"
            ) from exc

        try:
            return json.loads(raw_body)
        except json.JSONDecodeError as exc:
            raise AcledaGatewayResponseError(
                f"ACLEDA returned invalid JSON: {raw_body}"
            ) from exc

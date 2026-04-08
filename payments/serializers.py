import uuid

from django.conf import settings
from django.utils import timezone
from rest_framework import serializers

from .models import AcledaPayment
from .services import AcledaGateway


class AcledaPaymentCreateSerializer(serializers.ModelSerializer):
    txid = serializers.CharField(required=False, allow_blank=True, max_length=64)
    invoice_id = serializers.CharField(required=False, allow_blank=True, max_length=64)
    purchase_date = serializers.DateField(required=False)
    success_url = serializers.URLField(required=False, allow_blank=True, max_length=500)
    error_url = serializers.URLField(required=False, allow_blank=True, max_length=500)
    callback_url = serializers.URLField(required=False, allow_blank=True, max_length=500)
    metadata = serializers.JSONField(required=False)

    class Meta:
        model = AcledaPayment
        fields = [
            "integration_type",
            "txid",
            "invoice_id",
            "purchase_amount",
            "purchase_currency",
            "purchase_date",
            "purchase_description",
            "item",
            "quantity",
            "expiry_time",
            "success_url",
            "error_url",
            "callback_url",
            "terminal_id",
            "counter_id",
            "opr_device",
            "metadata",
        ]

    def validate_purchase_currency(self, value):
        return value.upper()

    def validate(self, attrs):
        integration_type = attrs["integration_type"]

        attrs["purchase_date"] = attrs.get("purchase_date") or timezone.localdate()
        attrs["txid"] = (attrs.get("txid") or self._build_reference("TX")).upper()
        attrs["invoice_id"] = (attrs.get("invoice_id") or attrs["txid"]).upper()
        attrs["success_url"] = attrs.get("success_url") or getattr(
            settings, "ACLEDA_DEFAULT_SUCCESS_URL", ""
        )
        attrs["error_url"] = attrs.get("error_url") or getattr(
            settings, "ACLEDA_DEFAULT_ERROR_URL", ""
        )
        attrs["callback_url"] = attrs.get("callback_url") or getattr(
            settings, "ACLEDA_DEFAULT_CALLBACK_URL", ""
        )
        attrs["metadata"] = attrs.get("metadata") or {}
        attrs["payment_card"] = 0
        attrs["operation_type"] = None

        browser_integrations = {
            AcledaPayment.IntegrationType.ACCOUNT_WALLET,
            AcledaPayment.IntegrationType.MPGS_CARD,
            AcledaPayment.IntegrationType.KHQR,
        }
        if integration_type in browser_integrations:
            if not attrs["success_url"] or not attrs["error_url"]:
                raise serializers.ValidationError(
                    "success_url and error_url are required for browser-based ACLEDA flows."
                )

        if integration_type == AcledaPayment.IntegrationType.MPGS_CARD:
            attrs["payment_card"] = 1
        elif integration_type == AcledaPayment.IntegrationType.KHQR:
            attrs["operation_type"] = 3
        elif integration_type == AcledaPayment.IntegrationType.DIRECT_KHQR:
            attrs["operation_type"] = 5
            if not attrs.get("terminal_id") or not attrs.get("counter_id"):
                raise serializers.ValidationError(
                    "terminal_id and counter_id are required for direct_khqr."
                )
        elif integration_type == AcledaPayment.IntegrationType.DEEPLINK:
            if not attrs.get("opr_device"):
                raise serializers.ValidationError("opr_device is required for deeplink.")
            if not attrs.get("callback_url"):
                raise serializers.ValidationError("callback_url is required for deeplink.")

        return attrs

    def _build_reference(self, prefix: str) -> str:
        return f"{prefix}{timezone.now():%Y%m%d%H%M%S}{uuid.uuid4().hex[:10]}".upper()


class AcledaPaymentSerializer(serializers.ModelSerializer):
    created_by_username = serializers.CharField(source="created_by.username", read_only=True)
    redirect_data = serializers.SerializerMethodField()

    class Meta:
        model = AcledaPayment
        fields = [
            "id",
            "created_by",
            "created_by_username",
            "integration_type",
            "status",
            "txid",
            "invoice_id",
            "purchase_amount",
            "purchase_currency",
            "purchase_date",
            "purchase_description",
            "item",
            "quantity",
            "expiry_time",
            "success_url",
            "error_url",
            "callback_url",
            "payment_card",
            "operation_type",
            "terminal_id",
            "counter_id",
            "opr_device",
            "session_id",
            "payment_token_id",
            "qr_value",
            "deeplink_url",
            "core_ref_num",
            "provider_result_code",
            "provider_error_details",
            "payment_result",
            "payment_type",
            "masked_card",
            "bank_transaction_id",
            "open_session_response",
            "last_status_response",
            "callback_payload",
            "metadata",
            "last_status_checked_at",
            "confirmed_at",
            "created_at",
            "updated_at",
            "redirect_data",
        ]
        read_only_fields = fields

    def get_redirect_data(self, obj):
        if not obj.supports_browser_redirect or not obj.session_id or not obj.payment_token_id:
            return None

        gateway = AcledaGateway()
        return {
            "url": gateway.payment_page_url,
            "method": "POST",
            "fields": gateway.build_payment_page_payload(obj),
        }


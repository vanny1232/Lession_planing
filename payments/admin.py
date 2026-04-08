from django.contrib import admin

from .models import AcledaPayment


@admin.register(AcledaPayment)
class AcledaPaymentAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "txid",
        "integration_type",
        "status",
        "purchase_amount",
        "purchase_currency",
        "created_by",
        "created_at",
    )
    list_filter = ("integration_type", "status", "purchase_currency", "created_at")
    search_fields = ("txid", "invoice_id", "payment_token_id", "core_ref_num")
    readonly_fields = (
        "session_id",
        "payment_token_id",
        "qr_value",
        "deeplink_url",
        "core_ref_num",
        "provider_result_code",
        "provider_error_details",
        "open_session_response",
        "last_status_response",
        "callback_payload",
        "created_at",
        "updated_at",
    )


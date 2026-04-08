from django.conf import settings
from django.db import models


class AcledaPayment(models.Model):
    class IntegrationType(models.TextChoices):
        ACCOUNT_WALLET = "account_wallet", "Account / Wallet"
        MPGS_CARD = "mpgs_card", "MPGS / Card"
        KHQR = "khqr", "KHQR"
        DIRECT_KHQR = "direct_khqr", "Direct KHQR"
        DEEPLINK = "deeplink", "DeepLink"

    class Status(models.TextChoices):
        CREATED = "created", "Created"
        SESSION_OPENED = "session_opened", "Session Opened"
        PENDING = "pending", "Pending"
        SUCCESS = "success", "Success"
        FAILED = "failed", "Failed"
        ERROR = "error", "Error"

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="acleda_payments",
    )
    integration_type = models.CharField(max_length=30, choices=IntegrationType.choices)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.CREATED,
    )

    txid = models.CharField(max_length=64, unique=True)
    invoice_id = models.CharField(max_length=64, unique=True)
    purchase_amount = models.DecimalField(max_digits=12, decimal_places=2)
    purchase_currency = models.CharField(max_length=3, default="USD")
    purchase_date = models.DateField()
    purchase_description = models.CharField(max_length=255)
    item = models.CharField(max_length=100, default="1")
    quantity = models.PositiveIntegerField(default=1)
    expiry_time = models.PositiveIntegerField(default=5)

    success_url = models.URLField(max_length=500, blank=True)
    error_url = models.URLField(max_length=500, blank=True)
    callback_url = models.URLField(max_length=500, blank=True)

    payment_card = models.PositiveSmallIntegerField(default=0)
    operation_type = models.PositiveSmallIntegerField(null=True, blank=True)
    terminal_id = models.CharField(max_length=100, blank=True)
    counter_id = models.CharField(max_length=100, blank=True)
    opr_device = models.CharField(max_length=50, blank=True)

    session_id = models.CharField(max_length=255, blank=True)
    payment_token_id = models.CharField(max_length=255, unique=True, null=True, blank=True)
    qr_value = models.TextField(blank=True)
    deeplink_url = models.TextField(blank=True)
    core_ref_num = models.CharField(max_length=100, blank=True)

    provider_result_code = models.IntegerField(null=True, blank=True)
    provider_error_details = models.TextField(blank=True)
    payment_result = models.CharField(max_length=100, blank=True)
    payment_type = models.CharField(max_length=100, blank=True)
    masked_card = models.CharField(max_length=50, blank=True)
    bank_transaction_id = models.CharField(max_length=100, blank=True)

    open_session_response = models.JSONField(default=dict, blank=True)
    last_status_response = models.JSONField(default=dict, blank=True)
    callback_payload = models.JSONField(default=dict, blank=True)
    metadata = models.JSONField(default=dict, blank=True)

    last_status_checked_at = models.DateTimeField(null=True, blank=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.txid} ({self.integration_type})"

    @property
    def supports_browser_redirect(self):
        return self.integration_type in {
            self.IntegrationType.ACCOUNT_WALLET,
            self.IntegrationType.MPGS_CARD,
            self.IntegrationType.KHQR,
        }


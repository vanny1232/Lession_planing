from datetime import datetime, timezone as dt_timezone

from django.contrib.auth import get_user_model
from django.http import QueryDict
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import AcledaPayment
from .permissions import IsPaymentOwnerOrAdmin
from .serializers import AcledaPaymentCreateSerializer, AcledaPaymentSerializer
from .services import (
    AcledaGateway,
    AcledaGatewayConfigurationError,
    AcledaGatewayError,
)

User = get_user_model()


def flatten_request_payload(data):
    if isinstance(data, QueryDict):
        return {
            key: values[-1] if len(values) == 1 else values
            for key, values in data.lists()
        }
    if hasattr(data, "lists"):
        return {
            key: values[-1] if len(values) == 1 else values
            for key, values in data.lists()
        }
    return dict(data)


def provider_timestamp_to_datetime(value):
    if not value:
        return None
    try:
        milliseconds = int(value)
    except (TypeError, ValueError):
        return None
    if milliseconds <= 0:
        return None
    return datetime.fromtimestamp(milliseconds / 1000, tz=dt_timezone.utc)


def infer_payment_status(error_details, payment_result="", confirm_date=None):
    payment_result_normalized = (payment_result or "").strip().upper()
    error_details_normalized = (error_details or "").strip().upper()

    if payment_result_normalized:
        if payment_result_normalized == "SUCCESS":
            return AcledaPayment.Status.SUCCESS
        return AcledaPayment.Status.FAILED

    if error_details_normalized == "SUCCESS" and confirm_date:
        return AcledaPayment.Status.SUCCESS
    if error_details_normalized == "SUCCESS":
        return AcledaPayment.Status.PENDING
    if error_details_normalized:
        return AcledaPayment.Status.FAILED
    return AcledaPayment.Status.PENDING


class AcledaPaymentViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    permission_classes = [IsPaymentOwnerOrAdmin]
    filterset_fields = ["integration_type", "status", "purchase_currency"]
    search_fields = [
        "txid",
        "invoice_id",
        "purchase_description",
        "payment_token_id",
        "core_ref_num",
    ]
    ordering_fields = [
        "created_at",
        "updated_at",
        "purchase_amount",
        "confirmed_at",
    ]

    def get_queryset(self):
        queryset = AcledaPayment.objects.select_related("created_by").all()
        if getattr(self.request.user, "role", None) == User.Roles.ADMIN:
            return queryset
        return queryset.filter(created_by=self.request.user)

    def get_serializer_class(self):
        if self.action == "create":
            return AcledaPaymentCreateSerializer
        return AcledaPaymentSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payment = serializer.save(created_by=request.user)

        output_serializer = AcledaPaymentSerializer(
            payment,
            context=self.get_serializer_context(),
        )
        return Response(output_serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="open-session")
    def open_session(self, request, pk=None):
        payment = self.get_object()
        if payment.session_id or payment.payment_token_id:
            return Response(
                {"detail": "openSessionV2 has already been called for this payment."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        gateway = AcledaGateway()
        try:
            result = gateway.open_session(payment)
        except AcledaGatewayConfigurationError as exc:
            payment.status = AcledaPayment.Status.ERROR
            payment.provider_error_details = str(exc)
            payment.save(update_fields=["status", "provider_error_details", "updated_at"])
            return Response(
                {"detail": str(exc), "payment_id": payment.id},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except AcledaGatewayError as exc:
            payment.status = AcledaPayment.Status.ERROR
            payment.provider_error_details = str(exc)
            payment.save(update_fields=["status", "provider_error_details", "updated_at"])
            return Response(
                {"detail": str(exc), "payment_id": payment.id},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        payment.session_id = result["session_id"]
        payment.payment_token_id = result["payment_token_id"]
        payment.qr_value = result["qr_value"] or ""
        payment.deeplink_url = result["deeplink_url"] or ""
        payment.provider_result_code = result["code"]
        payment.provider_error_details = result["error_details"] or ""
        payment.open_session_response = result["raw"]
        payment.status = AcledaPayment.Status.SESSION_OPENED
        payment.save(
            update_fields=[
                "session_id",
                "payment_token_id",
                "qr_value",
                "deeplink_url",
                "provider_result_code",
                "provider_error_details",
                "open_session_response",
                "status",
                "updated_at",
            ]
        )

        serializer = AcledaPaymentSerializer(payment, context=self.get_serializer_context())
        return Response(serializer.data)

    @action(detail=True, methods=["post"], url_path="refresh-status")
    def refresh_status(self, request, pk=None):
        payment = self.get_object()
        if not payment.payment_token_id:
            return Response(
                {"detail": "This payment does not have a payment_token_id yet."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        gateway = AcledaGateway()
        try:
            result = gateway.get_txn_status(payment.payment_token_id)
        except AcledaGatewayConfigurationError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except AcledaGatewayError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        xtran = result["xtran"]
        confirmed_at = provider_timestamp_to_datetime(xtran.get("confirmDate"))
        payment.core_ref_num = result["core_ref_num"] or payment.core_ref_num
        payment.provider_result_code = result["code"]
        payment.provider_error_details = result["error_details"] or ""
        payment.last_status_response = result["raw"]
        payment.last_status_checked_at = timezone.now()
        payment.confirmed_at = confirmed_at or payment.confirmed_at
        payment.status = infer_payment_status(
            result["error_details"],
            payment_result=payment.payment_result,
            confirm_date=payment.confirmed_at,
        )
        payment.save(
            update_fields=[
                "core_ref_num",
                "provider_result_code",
                "provider_error_details",
                "last_status_response",
                "last_status_checked_at",
                "confirmed_at",
                "status",
                "updated_at",
            ]
        )

        serializer = AcledaPaymentSerializer(payment, context=self.get_serializer_context())
        return Response(serializer.data)

    @action(detail=True, methods=["get"], url_path="redirect-data")
    def redirect_data(self, request, pk=None):
        payment = self.get_object()
        if not payment.supports_browser_redirect:
            return Response(
                {"detail": "This ACLEDA payment flow does not use paymentPage.jsp redirection."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        if not payment.session_id or not payment.payment_token_id:
            return Response(
                {"detail": "This payment is missing session information."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        gateway = AcledaGateway()
        return Response(
            {
                "url": gateway.payment_page_url,
                "method": "POST",
                "fields": gateway.build_payment_page_payload(payment),
            }
        )


class AcledaPaymentCallbackView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        payload = flatten_request_payload(request.data)
        payment_token_id = payload.get("_paymenttokenid") or payload.get("paymenttokenid")
        if not payment_token_id:
            return Response(
                {"detail": "paymenttokenid is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            payment = AcledaPayment.objects.get(payment_token_id=payment_token_id)
        except AcledaPayment.DoesNotExist:
            return Response(
                {"detail": "Payment not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        result_code_raw = payload.get("_resultCode") or payload.get("resultCode")
        try:
            result_code = int(result_code_raw) if result_code_raw is not None else None
        except (TypeError, ValueError):
            result_code = None

        payment_result = payload.get("_paymentresult") or payload.get("paymentresult") or ""
        payment.confirmed_at = (
            timezone.now()
            if payment_result.strip().upper() == "SUCCESS" and not payment.confirmed_at
            else payment.confirmed_at
        )
        payment.callback_payload = payload
        payment.provider_result_code = result_code
        payment.payment_result = payment_result
        payment.payment_type = payload.get("_paymenttype") or payload.get("paymenttype") or ""
        payment.masked_card = payload.get("_maskedCard") or payload.get("maskedCard") or ""
        payment.bank_transaction_id = (
            payload.get("_transactionid") or payload.get("transactionid") or ""
        )
        payment.status = infer_payment_status(
            payload.get("_paymentresult") or payload.get("paymentresult") or "",
            payment_result=payment_result,
            confirm_date=payment.confirmed_at,
        )
        payment.save(
            update_fields=[
                "callback_payload",
                "provider_result_code",
                "payment_result",
                "payment_type",
                "masked_card",
                "bank_transaction_id",
                "confirmed_at",
                "status",
                "updated_at",
            ]
        )

        return Response({"status": "ok", "payment_id": payment.id})


class AcledaPaymentReturnView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, outcome):
        return self._build_response(request, outcome)

    def post(self, request, outcome):
        return self._build_response(request, outcome)

    def _build_response(self, request, outcome):
        payload = flatten_request_payload(request.query_params)
        post_payload = flatten_request_payload(request.data)
        payload.update(post_payload)

        payment = None
        payment_token_id = payload.get("_paymenttokenid") or payload.get("paymenttokenid")
        txid = payload.get("_transactionid") or payload.get("transactionID")

        if payment_token_id:
            payment = AcledaPayment.objects.filter(payment_token_id=payment_token_id).first()
        elif txid:
            payment = AcledaPayment.objects.filter(txid=txid).first()

        return Response(
            {
                "outcome": outcome,
                "payment_id": payment.id if payment else None,
                "payment_token_id": payment_token_id,
                "txid": txid,
                "payload": payload,
            }
        )

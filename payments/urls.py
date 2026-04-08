from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import AcledaPaymentCallbackView, AcledaPaymentReturnView, AcledaPaymentViewSet

router = DefaultRouter()
router.register("payments/acleda/transactions", AcledaPaymentViewSet, basename="acleda-payment")

urlpatterns = [
    path("payments/acleda/callback/", AcledaPaymentCallbackView.as_view(), name="acleda-payment-callback"),
    path(
        "payments/acleda/return/<str:outcome>/",
        AcledaPaymentReturnView.as_view(),
        name="acleda-payment-return",
    ),
    path("", include(router.urls)),
]


from django.conf import settings
from django.contrib.auth import get_user_model
from django.urls import reverse
from django.views.generic import TemplateView
from rest_framework import generics, status, viewsets
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework.views import APIView

from .permissions import IsAdminRole
from .serializers import (
    CustomTokenObtainPairSerializer,
    GoogleAuthSerializer,
    ProfileSerializer,
    RegisterSerializer,
    UserAdminSerializer,
    build_auth_response,
)
from .services import GoogleAuthConfigurationError, GoogleAuthError, GoogleAuthService

User = get_user_model()
google_auth_service = GoogleAuthService()


class RegisterView(generics.CreateAPIView):
    queryset = User.objects.all()
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]


class CustomTokenObtainPairView(TokenObtainPairView):
    serializer_class = CustomTokenObtainPairSerializer


class GoogleAuthView(APIView):
    permission_classes = [AllowAny]
    serializer_class = GoogleAuthSerializer

    def post(self, request, *args, **kwargs):
        serializer = self.serializer_class(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            user, created = google_auth_service.authenticate(
                serializer.validated_data["id_token"]
            )
        except GoogleAuthConfigurationError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except GoogleAuthError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        response_data = build_auth_response(user)
        response_data["created"] = created
        response_status = (
            status.HTTP_201_CREATED if created else status.HTTP_200_OK
        )
        return Response(response_data, status=response_status)


class GoogleLoginPageView(TemplateView):
    template_name = "accounts/google_login.html"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["google_client_id"] = settings.GOOGLE_WEB_CLIENT_ID
        context["google_auth_url"] = reverse("google_auth")
        context["profile_url"] = reverse("profile")
        context["token_url"] = reverse("token_obtain_pair")
        return context


class ProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = ProfileSerializer

    def get_object(self):
        return self.request.user


class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all().order_by("username")
    serializer_class = UserAdminSerializer
    permission_classes = [IsAdminRole]

from unittest.mock import patch

from django.test import override_settings
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .services import (
    GoogleAuthConfigurationError,
    GoogleAuthTokenError,
    GoogleIdentity,
)

User = get_user_model()


class AuthenticationTests(APITestCase):
    @override_settings(
        GOOGLE_WEB_CLIENT_ID="web-client-id.apps.googleusercontent.com",
    )
    def test_google_login_page_renders(self):
        response = self.client.get(reverse("google_login_page"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        html = response.content.decode()
        self.assertIn("Continue with Google", html)
        self.assertIn("web-client-id.apps.googleusercontent.com", html)

    def test_registration_creates_teacher_user(self):
        payload = {
            "username": "teacher01",
            "email": "teacher01@example.com",
            "first_name": "Ada",
            "last_name": "Lovelace",
            "password": "strongpass123",
            "password_confirm": "strongpass123",
        }

        response = self.client.post(reverse("register"), payload, format="json")

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(User.objects.count(), 1)
        self.assertEqual(User.objects.first().role, User.Roles.TEACHER)

    @patch("accounts.services.GoogleAuthService._verify_id_token")
    def test_google_auth_creates_teacher_user(self, mock_verify):
        mock_verify.return_value = GoogleIdentity(
            email="teacher01@gmail.com",
            first_name="Ada",
            last_name="Lovelace",
            full_name="Ada Lovelace",
            subject="google-sub-123",
        )

        response = self.client.post(
            reverse("google_auth"),
            {"id_token": "valid-google-token"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(response.data["created"])
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

        user = User.objects.get(email="teacher01@gmail.com")
        self.assertEqual(user.role, User.Roles.TEACHER)
        self.assertFalse(user.has_usable_password())

    @patch("accounts.services.GoogleAuthService._verify_id_token")
    def test_google_auth_reuses_existing_user_by_email(self, mock_verify):
        user = User.objects.create_user(
            username="teacher01",
            email="teacher01@gmail.com",
            password="strongpass123",
        )
        mock_verify.return_value = GoogleIdentity(
            email="Teacher01@Gmail.com",
            first_name="Ada",
            last_name="Lovelace",
            full_name="Ada Lovelace",
            subject="google-sub-123",
        )

        response = self.client.post(
            reverse("google_auth"),
            {"id_token": "valid-google-token"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data["created"])
        self.assertEqual(User.objects.count(), 1)

        user.refresh_from_db()
        self.assertEqual(user.pk, User.objects.first().pk)
        self.assertEqual(user.email, "teacher01@gmail.com")

    @patch(
        "accounts.views.google_auth_service.authenticate",
        side_effect=GoogleAuthTokenError("Invalid Google ID token."),
    )
    def test_google_auth_rejects_invalid_token(self, _mock_authenticate):
        response = self.client.post(
            reverse("google_auth"),
            {"id_token": "invalid-token"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(response.data["detail"], "Invalid Google ID token.")

    @patch(
        "accounts.views.google_auth_service.authenticate",
        side_effect=GoogleAuthConfigurationError(
            "GOOGLE_OAUTH_CLIENT_IDS is not configured."
        ),
    )
    def test_google_auth_returns_service_unavailable_when_not_configured(
        self,
        _mock_authenticate,
    ):
        response = self.client.post(
            reverse("google_auth"),
            {"id_token": "valid-google-token"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_503_SERVICE_UNAVAILABLE)
        self.assertEqual(
            response.data["detail"],
            "GOOGLE_OAUTH_CLIENT_IDS is not configured.",
        )

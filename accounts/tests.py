from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

User = get_user_model()


class AuthenticationTests(APITestCase):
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

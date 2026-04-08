from unittest.mock import patch

from django.conf import settings
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from .models import LessonPlan

User = get_user_model()


class LessonPlanApiTests(APITestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(
            username="teacher1",
            email="teacher1@example.com",
            password="strongpass123",
            role=User.Roles.TEACHER,
        )
        self.other_teacher = User.objects.create_user(
            username="teacher2",
            email="teacher2@example.com",
            password="strongpass123",
            role=User.Roles.TEACHER,
        )
        self.admin = User.objects.create_user(
            username="admin1",
            email="admin1@example.com",
            password="strongpass123",
            role=User.Roles.ADMIN,
        )

    def test_teacher_only_sees_own_lesson_plans(self):
        LessonPlan.objects.create(
            created_by=self.teacher,
            subject="Science",
            grade_level="Grade 6",
            topic="Photosynthesis",
            duration_minutes=45,
            learning_objectives=["Explain the process of photosynthesis."],
        )
        LessonPlan.objects.create(
            created_by=self.other_teacher,
            subject="Math",
            grade_level="Grade 5",
            topic="Fractions",
            duration_minutes=40,
            learning_objectives=["Identify equivalent fractions."],
        )

        self.client.force_authenticate(self.teacher)
        response = self.client.get(reverse("lessonplan-list"))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["count"], 1)

    @patch("lesson_plans.views.LessonPlanGenerationService")
    def test_generate_existing_lesson_plan(self, mocked_service):
        mocked_service.return_value.generate.return_value = {
            "lesson_title": "Introduction to Photosynthesis",
            "summary": "A structured science lesson.",
            "objectives": ["Understand photosynthesis."],
            "materials_needed": ["Chart paper"],
            "lesson_sequence": [
                {
                    "phase": "Warm up",
                    "duration_minutes": 5,
                    "teacher_activity": "Introduce vocabulary.",
                    "student_activity": "Share prior knowledge.",
                }
            ],
            "assessment_methods": ["Exit ticket"],
            "differentiation_strategies": ["Pair work"],
            "closure": "Review key concepts.",
            "homework": ["Draw the photosynthesis cycle."],
            "teacher_notes": ["Keep examples simple."],
        }
        lesson_plan = LessonPlan.objects.create(
            created_by=self.teacher,
            subject="Science",
            grade_level="Grade 6",
            topic="Photosynthesis",
            duration_minutes=45,
            learning_objectives=["Explain the process of photosynthesis."],
        )

        self.client.force_authenticate(self.teacher)
        response = self.client.post(
            reverse("lessonplan-generate", args=[lesson_plan.id]),
            format="json",
        )

        lesson_plan.refresh_from_db()
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(lesson_plan.status, LessonPlan.Status.GENERATED)
        self.assertEqual(lesson_plan.ai_model, settings.OLLAMA_MODEL)

    def test_usage_dashboard_is_admin_only(self):
        self.client.force_authenticate(self.teacher)
        response = self.client.get(reverse("usage-dashboard"))

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

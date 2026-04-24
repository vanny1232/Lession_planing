from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.http import HttpResponse
from django.db.models import Count, Q
from django.utils import timezone
from django.utils.text import slugify
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import IsAdminRole
from .exporters import render_lesson_plan_pdf, render_lesson_plan_text
from .models import LessonPlan, LessonTemplate
from .permissions import IsAdminOrReadOnly, IsOwnerOrAdmin
from .serializers import LessonPlanSerializer, LessonTemplateSerializer
from .services import LessonPlanGenerationError, LessonPlanGenerationService

User = get_user_model()


class HealthCheckView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"status": "ok", "service": "ai-lesson-plan-generator"})


class LessonTemplateViewSet(viewsets.ModelViewSet):
    serializer_class = LessonTemplateSerializer
    permission_classes = [IsAdminOrReadOnly]
    filterset_fields = ["is_active"]
    search_fields = ["name", "description"]
    ordering_fields = ["name", "created_at", "updated_at"]

    def get_queryset(self):
        queryset = LessonTemplate.objects.select_related("created_by").all()
        if getattr(self.request.user, "role", None) == User.Roles.ADMIN:
            return queryset
        return queryset.filter(is_active=True)

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)


class LessonPlanViewSet(viewsets.ModelViewSet):
    serializer_class = LessonPlanSerializer
    permission_classes = [IsOwnerOrAdmin]
    filterset_fields = ["status", "subject", "grade_level", "teaching_style"]
    search_fields = ["topic", "subject", "grade_level"]
    ordering_fields = [
        "created_at",
        "updated_at",
        "last_generated_at",
        "duration_minutes",
    ]

    def get_queryset(self):
        queryset = LessonPlan.objects.select_related("created_by", "template").all()
        if getattr(self.request.user, "role", None) == User.Roles.ADMIN:
            return queryset
        return queryset.filter(created_by=self.request.user)

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    @action(
        detail=False,
        methods=["post"],
        url_path="generate",
        url_name="generate-new",
    )
    def generate_new(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        lesson_plan = serializer.save(created_by=request.user)

        try:
            self._generate_lesson_plan(lesson_plan)
        except LessonPlanGenerationError as exc:
            return Response(
                {
                    "detail": str(exc),
                    "lesson_plan_id": lesson_plan.id,
                },
                status=getattr(
                    exc,
                    "status_code",
                    status.HTTP_503_SERVICE_UNAVAILABLE,
                ),
            )

        output_serializer = self.get_serializer(lesson_plan)
        return Response(output_serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="generate", url_name="generate")
    def generate_existing(self, request, pk=None):
        lesson_plan = self.get_object()

        try:
            self._generate_lesson_plan(lesson_plan)
        except LessonPlanGenerationError as exc:
            return Response(
                {"detail": str(exc)},
                status=getattr(
                    exc,
                    "status_code",
                    status.HTTP_503_SERVICE_UNAVAILABLE,
                ),
            )

        serializer = self.get_serializer(lesson_plan)
        return Response(serializer.data)

    @action(detail=True, methods=["get"], url_path="export/text")
    def export_text(self, request, pk=None):
        lesson_plan = self.get_object()
        content = render_lesson_plan_text(lesson_plan)
        filename = f"{slugify(lesson_plan.topic) or 'lesson-plan'}.txt"
        response = HttpResponse(content, content_type="text/plain")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response

    @action(detail=True, methods=["get"], url_path="export/pdf")
    def export_pdf(self, request, pk=None):
        lesson_plan = self.get_object()
        content = render_lesson_plan_pdf(lesson_plan)
        filename = f"{slugify(lesson_plan.topic) or 'lesson-plan'}.pdf"
        response = HttpResponse(content, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response

    def _generate_lesson_plan(self, lesson_plan):
        generated_plan = LessonPlanGenerationService().generate(lesson_plan)
        lesson_plan.generated_plan = generated_plan
        lesson_plan.status = LessonPlan.Status.GENERATED
        lesson_plan.ai_model = settings.OPENAI_MODEL
        lesson_plan.last_generated_at = timezone.now()
        lesson_plan.save(
            update_fields=[
                "generated_plan",
                "status",
                "ai_model",
                "last_generated_at",
                "updated_at",
            ]
        )


class UsageDashboardView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        last_seven_days = timezone.now() - timedelta(days=7)

        user_stats = User.objects.aggregate(
            total_users=Count("id"),
            active_users=Count("id", filter=Q(is_active=True)),
            teachers=Count("id", filter=Q(role=User.Roles.TEACHER)),
            admins=Count("id", filter=Q(role=User.Roles.ADMIN)),
            recent_signups=Count("id", filter=Q(date_joined__gte=last_seven_days)),
        )
        lesson_plan_stats = LessonPlan.objects.aggregate(
            total_plans=Count("id"),
            drafts=Count("id", filter=Q(status=LessonPlan.Status.DRAFT)),
            generated=Count("id", filter=Q(status=LessonPlan.Status.GENERATED)),
            generated_last_7_days=Count(
                "id",
                filter=Q(last_generated_at__gte=last_seven_days),
            ),
        )
        template_stats = LessonTemplate.objects.aggregate(
            total_templates=Count("id"),
            active_templates=Count("id", filter=Q(is_active=True)),
        )

        return Response(
            {
                "users": user_stats,
                "lesson_plans": lesson_plan_stats,
                "templates": template_stats,
            }
        )

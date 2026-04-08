from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import HealthCheckView, LessonPlanViewSet, LessonTemplateViewSet, UsageDashboardView

router = DefaultRouter()
router.register("lesson-plans", LessonPlanViewSet, basename="lessonplan")
router.register("templates", LessonTemplateViewSet, basename="template")

urlpatterns = [
    path("health/", HealthCheckView.as_view(), name="health"),
    path("dashboard/usage/", UsageDashboardView.as_view(), name="usage-dashboard"),
    path("", include(router.urls)),
]

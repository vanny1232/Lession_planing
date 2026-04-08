from django.contrib import admin

from .models import LessonPlan, LessonTemplate


@admin.register(LessonTemplate)
class LessonTemplateAdmin(admin.ModelAdmin):
    list_display = ("name", "is_active", "created_by", "updated_at")
    list_filter = ("is_active",)
    search_fields = ("name", "description")


@admin.register(LessonPlan)
class LessonPlanAdmin(admin.ModelAdmin):
    list_display = (
        "topic",
        "subject",
        "grade_level",
        "created_by",
        "status",
        "last_generated_at",
    )
    list_filter = ("status", "subject", "grade_level", "teaching_style")
    search_fields = ("topic", "subject", "grade_level", "created_by__username")

# Register your models here.

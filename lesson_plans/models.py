from django.conf import settings
from django.db import models


class LessonTemplate(models.Model):
    name = models.CharField(max_length=120, unique=True)
    description = models.TextField(blank=True)
    structure = models.JSONField(default=dict, blank=True)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        related_name="lesson_templates",
        null=True,
        blank=True,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("name",)

    def __str__(self):
        return self.name


class LessonPlan(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        GENERATED = "generated", "Generated"

    class TeachingStyle(models.TextChoices):
        STANDARD = "standard", "Standard"
        INQUIRY = "inquiry", "Inquiry Based"
        PROJECT_BASED = "project_based", "Project Based"
        DIFFERENTIATED = "differentiated", "Differentiated"
        FLIPPED = "flipped", "Flipped Classroom"

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="lesson_plans",
    )
    template = models.ForeignKey(
        LessonTemplate,
        on_delete=models.SET_NULL,
        related_name="lesson_plans",
        null=True,
        blank=True,
    )
    subject = models.CharField(max_length=120)
    grade_level = models.CharField(max_length=80)
    topic = models.CharField(max_length=255)
    duration_minutes = models.PositiveIntegerField()
    learning_objectives = models.JSONField(default=list, blank=True)
    teaching_style = models.CharField(
        max_length=40,
        choices=TeachingStyle.choices,
        default=TeachingStyle.STANDARD,
    )
    notes = models.TextField(blank=True)
    generated_plan = models.JSONField(default=dict, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    ai_model = models.CharField(max_length=100, blank=True)
    last_generated_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ("-updated_at",)

    def __str__(self):
        return f"{self.subject} - {self.topic} ({self.grade_level})"

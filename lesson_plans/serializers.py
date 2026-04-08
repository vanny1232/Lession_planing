from rest_framework import serializers

from .models import LessonPlan, LessonTemplate


class LessonTemplateSerializer(serializers.ModelSerializer):
    created_by_username = serializers.CharField(
        source="created_by.username",
        read_only=True,
    )

    class Meta:
        model = LessonTemplate
        fields = [
            "id",
            "name",
            "description",
            "structure",
            "is_active",
            "created_by",
            "created_by_username",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "created_by", "created_by_username", "created_at", "updated_at"]


class LessonPlanSerializer(serializers.ModelSerializer):
    created_by_username = serializers.CharField(
        source="created_by.username",
        read_only=True,
    )
    template_name = serializers.CharField(source="template.name", read_only=True)

    class Meta:
        model = LessonPlan
        fields = [
            "id",
            "created_by",
            "created_by_username",
            "template",
            "template_name",
            "subject",
            "grade_level",
            "topic",
            "duration_minutes",
            "learning_objectives",
            "teaching_style",
            "notes",
            "generated_plan",
            "status",
            "ai_model",
            "last_generated_at",
            "created_at",
            "updated_at",
        ]
        read_only_fields = [
            "id",
            "created_by",
            "created_by_username",
            "template_name",
            "status",
            "ai_model",
            "last_generated_at",
            "created_at",
            "updated_at",
        ]

    def validate_duration_minutes(self, value):
        if value <= 0:
            raise serializers.ValidationError("Duration must be greater than zero.")
        return value

    def validate_learning_objectives(self, value):
        if not isinstance(value, list) or not value:
            raise serializers.ValidationError(
                "Learning objectives must be a non-empty list of strings."
            )
        cleaned = [str(item).strip() for item in value if str(item).strip()]
        if not cleaned:
            raise serializers.ValidationError(
                "Learning objectives must contain at least one valid item."
            )
        return cleaned

    def validate_generated_plan(self, value):
        if value in ({}, None):
            return {}
        if not isinstance(value, dict):
            raise serializers.ValidationError("Generated plan must be a JSON object.")
        return value

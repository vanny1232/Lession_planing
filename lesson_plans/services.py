import json
import logging
import time

from django.conf import settings
from openai import (
    APIConnectionError,
    APIStatusError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    OpenAI,
    RateLimitError,
)
from pydantic import BaseModel


logger = logging.getLogger(__name__)


class LessonPlanGenerationError(Exception):
    def __init__(self, message, *, status_code=503):
        super().__init__(message)
        self.status_code = status_code


class LessonSection(BaseModel):
    phase: str
    duration_minutes: int
    teacher_activity: str
    student_activity: str


class GeneratedLessonPlanSchema(BaseModel):
    lesson_title: str
    summary: str
    objectives: list[str]
    materials_needed: list[str]
    lesson_sequence: list[LessonSection]
    assessment_methods: list[str]
    differentiation_strategies: list[str]
    closure: str
    homework: list[str]
    teacher_notes: list[str]


class LessonPlanGenerationService:
    def __init__(self):
        if not settings.OPENAI_API_KEY:
            raise LessonPlanGenerationError(
                "OPENAI_API_KEY is not configured. Create a .env file in the project "
                "root, set OPENAI_API_KEY, and restart the server before generating "
                "lesson plans."
            )

        if not settings.OPENAI_MODEL:
            raise LessonPlanGenerationError(
                "OPENAI_MODEL is not configured. Set OPENAI_MODEL in your .env file "
                "and restart the server before generating lesson plans."
            )

        self.model = settings.OPENAI_MODEL
        self.timeout = settings.OPENAI_TIMEOUT
        self.max_retries = settings.OPENAI_MAX_RETRIES
        self.client = OpenAI(
            api_key=settings.OPENAI_API_KEY,
            timeout=self.timeout,
            max_retries=0,
        )

    def generate(self, lesson_plan):
        for attempt in range(self.max_retries + 1):
            try:
                response = self.client.responses.parse(
                    model=self.model,
                    input=self._build_input_messages(lesson_plan),
                    text_format=GeneratedLessonPlanSchema,
                )
                parsed_output = response.output_parsed

                if parsed_output is None:
                    raise self._build_unparsed_response_error(response)

                return parsed_output.model_dump()
            except (APIConnectionError, APITimeoutError, RateLimitError) as exc:
                if attempt == self.max_retries:
                    self._log_openai_error("transient", exc)
                    raise LessonPlanGenerationError(
                        "OpenAI is temporarily unavailable. Please try again.",
                        status_code=503,
                    ) from exc

                self._sleep_before_retry(attempt, exc)
            except AuthenticationError as exc:
                self._log_openai_error("authentication", exc)
                raise LessonPlanGenerationError(
                    "OpenAI authentication failed. Check OPENAI_API_KEY and try again.",
                    status_code=503,
                ) from exc
            except BadRequestError as exc:
                self._log_openai_error("bad-request", exc)
                raise LessonPlanGenerationError(
                    f"OpenAI request failed: {exc}",
                    status_code=502,
                ) from exc
            except APIStatusError as exc:
                if exc.status_code in {408, 429} or exc.status_code >= 500:
                    if attempt == self.max_retries:
                        self._log_openai_error("status", exc)
                        raise LessonPlanGenerationError(
                            "OpenAI is temporarily unavailable. Please try again.",
                            status_code=503,
                        ) from exc

                    self._sleep_before_retry(attempt, exc)
                    continue

                self._log_openai_error("status", exc)
                raise LessonPlanGenerationError(
                    f"OpenAI request failed: {exc}",
                    status_code=502,
                ) from exc

        raise LessonPlanGenerationError(
            "OpenAI is temporarily unavailable. Please try again.",
            status_code=503,
        )

    def _build_prompt(self, lesson_plan):
        objectives = "\n".join(
            f"- {objective}" for objective in lesson_plan.learning_objectives
        )
        template_guidance = (
            json.dumps(lesson_plan.template.structure, indent=2)
            if lesson_plan.template
            else "No template selected."
        )

        return (
            "Generate a JSON lesson plan for the following teaching request.\n\n"
            f"Subject: {lesson_plan.subject}\n"
            f"Grade level: {lesson_plan.grade_level}\n"
            f"Topic: {lesson_plan.topic}\n"
            f"Duration (minutes): {lesson_plan.duration_minutes}\n"
            f"Teaching style: {lesson_plan.teaching_style}\n"
            f"Learning objectives:\n{objectives}\n\n"
            f"Teacher notes or context:\n{lesson_plan.notes or 'No additional notes.'}\n\n"
            f"Template guidance:\n{template_guidance}\n\n"
            "Requirements:\n"
            "- Keep the plan realistic for the provided duration.\n"
            "- Include clear teacher actions and student actions.\n"
            "- Provide specific assessment methods.\n"
            "- Make the language suitable for teachers.\n"
            "- Return concise but useful classroom-ready content.\n"
            "- Return only the structured lesson plan with no markdown or explanation.\n"
        )

    def _build_input_messages(self, lesson_plan):
        return [
            {
                "role": "system",
                "content": (
                    "You are an expert curriculum designer for K-12 education. "
                    "Create practical, classroom-ready lesson plans that are "
                    "age-appropriate, well-paced, and easy for teachers to follow."
                ),
            },
            {
                "role": "user",
                "content": self._build_prompt(lesson_plan),
            },
        ]

    def _build_unparsed_response_error(self, response):
        refusal = self._extract_refusal(response)
        if refusal:
            return LessonPlanGenerationError(
                f"OpenAI refused to generate the lesson plan: {refusal}",
                status_code=422,
            )

        return LessonPlanGenerationError(
            "OpenAI did not return a valid structured lesson plan. Please try again.",
            status_code=502,
        )

    def _extract_refusal(self, response):
        for output in response.output:
            if getattr(output, "type", "") != "message":
                continue
            for content in getattr(output, "content", []):
                if getattr(content, "type", "") == "refusal":
                    return getattr(content, "refusal", "").strip()
        return ""

    def _sleep_before_retry(self, attempt, exc):
        delay = 2**attempt
        logger.warning(
            "Transient OpenAI error during lesson plan generation on attempt %s/%s. "
            "Retrying in %ss: %s",
            attempt + 1,
            self.max_retries + 1,
            delay,
            exc,
        )
        time.sleep(delay)

    def _log_openai_error(self, error_type, exc):
        logger.warning(
            "OpenAI %s error during lesson plan generation: %s",
            error_type,
            exc,
        )

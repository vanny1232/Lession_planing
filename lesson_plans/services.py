import logging
import json
import socket
from urllib import error, request

from django.conf import settings
from pydantic import BaseModel, ValidationError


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
        if not settings.OLLAMA_MODEL:
            raise LessonPlanGenerationError(
                "OLLAMA_MODEL is not configured. Create a .env file in the project root "
                "(for example: cp .env.example .env), set OLLAMA_MODEL, and restart the "
                "server before generating lesson plans."
            )

        self.api_url = f"{settings.OLLAMA_BASE_URL.rstrip('/')}/chat"
        self.timeout = settings.OLLAMA_TIMEOUT

    def generate(self, lesson_plan):
        try:
            response_data = self._send_chat_request(lesson_plan)
            parsed_output = self._parse_structured_output(response_data)
        except error.HTTPError as exc:
            raise self._handle_http_error(exc) from exc
        except (error.URLError, TimeoutError, socket.timeout) as exc:
            self._log_ollama_error("connection", exc)
            raise LessonPlanGenerationError(
                "Could not connect to Ollama. Make sure Ollama is running locally and try again.",
                status_code=503,
            ) from exc

        return parsed_output.model_dump()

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
            "- Return only JSON with no markdown or explanation.\n\n"
            "Use this JSON schema exactly:\n"
            f"{json.dumps(GeneratedLessonPlanSchema.model_json_schema(), indent=2)}\n"
        )

    def _send_chat_request(self, lesson_plan):
        payload = {
            "model": settings.OLLAMA_MODEL,
            "messages": [
                {
                    "role": "system",
                    "content": (
                        "You are an expert curriculum designer for K-12 education. "
                        "Create practical, classroom-ready lesson plans that are "
                        "age-appropriate, well-paced, and easy for teachers to follow. "
                        "Return only valid JSON."
                    ),
                },
                {
                    "role": "user",
                    "content": self._build_prompt(lesson_plan),
                }
            ],
            "format": GeneratedLessonPlanSchema.model_json_schema(),
            "stream": False,
        }
        http_request = request.Request(
            self.api_url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
            },
            method="POST",
        )

        with request.urlopen(http_request, timeout=self.timeout) as response:
            return json.loads(response.read().decode("utf-8"))

    def _parse_structured_output(self, response_data):
        content = response_data.get("message", {}).get("content", "").strip()
        if not content:
            reason = response_data.get("done_reason", "")
            detail = f" ({reason})" if reason else ""
            raise LessonPlanGenerationError(
                f"Ollama returned an empty lesson plan response{detail}. Please try again.",
                status_code=502,
            )

        try:
            return GeneratedLessonPlanSchema.model_validate_json(content)
        except ValidationError as exc:
            self._log_ollama_error("validation", exc)
            raise LessonPlanGenerationError(
                "Ollama did not return a valid structured lesson plan. Please try again.",
                status_code=502,
            ) from exc

    def _handle_http_error(self, exc):
        error_message = self._extract_http_error_message(exc)
        self._log_ollama_error(
            "http",
            f"status={exc.code} message={error_message or exc.reason}",
        )

        if exc.code == 404:
            return LessonPlanGenerationError(
                f"Ollama model '{settings.OLLAMA_MODEL}' is not available locally. "
                f"Run `ollama pull {settings.OLLAMA_MODEL}` and try again.",
                status_code=503,
            )

        if exc.code >= 500:
            return LessonPlanGenerationError(
                "Ollama returned a server error. Please try again.",
                status_code=502,
            )

        if error_message:
            return LessonPlanGenerationError(
                f"Ollama request failed: {error_message}",
                status_code=502,
            )

        return LessonPlanGenerationError(
            "Ollama request failed. Please try again.",
            status_code=502,
        )

    def _extract_http_error_message(self, exc):
        try:
            response_body = exc.read().decode("utf-8")
        except Exception:
            return ""

        try:
            parsed_body = json.loads(response_body)
        except json.JSONDecodeError:
            return response_body.strip()

        if isinstance(parsed_body, dict):
            error_payload = parsed_body.get("error", "")
            if isinstance(error_payload, dict):
                return str(error_payload.get("message", "")).strip()
            return str(error_payload).strip()

        return ""

    def _log_ollama_error(self, error_type, exc):
        logger.warning(
            "Ollama %s error during lesson plan generation: %s",
            error_type,
            exc,
        )

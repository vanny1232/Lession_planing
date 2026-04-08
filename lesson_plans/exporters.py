from io import BytesIO

from django.conf import settings
from reportlab.lib.pagesizes import letter
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas


def _render_bullets(items):
    if not items:
        return ["Not provided."]
    return [f"- {item}" for item in items]


def render_lesson_plan_text(lesson_plan):
    generated = lesson_plan.generated_plan or {}
    lines = [
        generated.get("lesson_title", lesson_plan.topic),
        "=" * len(generated.get("lesson_title", lesson_plan.topic)),
        f"Subject: {lesson_plan.subject}",
        f"Grade Level: {lesson_plan.grade_level}",
        f"Duration: {lesson_plan.duration_minutes} minutes",
        f"Teaching Style: {lesson_plan.teaching_style}",
        "",
        "Summary",
        generated.get("summary", "No summary available."),
        "",
        "Objectives",
        *_render_bullets(generated.get("objectives")),
        "",
        "Materials Needed",
        *_render_bullets(generated.get("materials_needed")),
        "",
        "Lesson Sequence",
    ]

    for section in generated.get("lesson_sequence", []):
        lines.extend(
            [
                f"- {section.get('phase', 'Activity')} ({section.get('duration_minutes', 0)} minutes)",
                f"  Teacher: {section.get('teacher_activity', '')}",
                f"  Students: {section.get('student_activity', '')}",
            ]
        )

    lines.extend(
        [
            "",
            "Assessment Methods",
            *_render_bullets(generated.get("assessment_methods")),
            "",
            "Differentiation Strategies",
            *_render_bullets(generated.get("differentiation_strategies")),
            "",
            "Closure",
            generated.get("closure", "No closure activity provided."),
            "",
            "Homework",
            *_render_bullets(generated.get("homework")),
            "",
            "Teacher Notes",
            *_render_bullets(generated.get("teacher_notes")),
        ]
    )
    return "\n".join(lines)


def render_lesson_plan_pdf(lesson_plan):
    buffer = BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=letter)
    width, height = letter
    margin = 50
    y = height - margin
    line_height = 16
    max_width = width - (2 * margin)

    def draw_line(text, font_name="Helvetica", font_size=10):
        nonlocal y
        pdf.setFont(font_name, font_size)
        words = text.split()
        current_line = ""

        for word in words:
            candidate = f"{current_line} {word}".strip()
            if stringWidth(candidate, font_name, font_size) <= max_width:
                current_line = candidate
                continue

            if y <= margin:
                pdf.showPage()
                y = height - margin
                pdf.setFont(font_name, font_size)

            pdf.drawString(margin, y, current_line)
            y -= line_height
            current_line = word

        if current_line:
            if y <= margin:
                pdf.showPage()
                y = height - margin
                pdf.setFont(font_name, font_size)
            pdf.drawString(margin, y, current_line)
            y -= line_height

    for line in render_lesson_plan_text(lesson_plan).splitlines():
        if not line:
            y -= 8
            continue
        font_name = "Helvetica-Bold" if not line.startswith(("-", "  ", "Subject:", "Grade")) and len(line) < 60 else "Helvetica"
        font_size = 12 if font_name == "Helvetica-Bold" else 10
        draw_line(line, font_name=font_name, font_size=font_size)

    pdf.setTitle(lesson_plan.topic)
    pdf.setAuthor(settings.EXPORT_COMPANY_NAME)
    pdf.save()
    return buffer.getvalue()

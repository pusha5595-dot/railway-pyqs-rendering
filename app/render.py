"""Branded bilingual HTML/PDF and DOCX renderer."""
from pathlib import Path

from docx import Document
from docx.shared import Inches, Pt
import cairosvg
from jinja2 import Environment, FileSystemLoader
from jinja2 import select_autoescape
from weasyprint import HTML

ROOT = Path(__file__).parent


def solution_sections(raw: dict, language: str) -> list[dict]:
    """Keep the source solution's useful structure instead of flattening it into one paragraph."""
    explanation = raw.get(f"{language}_explanation", {})
    if isinstance(explanation, str):
        return [{"label": "Solution" if language == "english" else "समाधान", "text": explanation}] if explanation else []
    labels = (
        {
            "correct_option_reason": "Correct option",
            "options_review": "Options review",
            "exam_tip": "Exam note",
            "conclusion": "Final answer",
        }
        if language == "english" else {
            "correct_option_reason": "सही विकल्प",
            "options_review": "विकल्पों के बारे में",
            "exam_tip": "परीक्षा के लिए महत्वपूर्ण",
            "conclusion": "अंतिम उत्तर",
        }
    )
    return [{"label": label, "text": explanation.get(key, "").strip()} for key, label in labels.items() if explanation.get(key, "").strip()]


def localized_questions(data: dict, language: str):
    for raw in data["questions"]:
        yield {
            "number": raw["number"],
            "question": raw[f"{language}_question"],
            "options": [{"label": option["label"], "text": option[language]} for option in raw["options"]],
            "answer_label": raw["answer_label"],
            "solution_sections": solution_sections(raw, language),
            # The exam name is deliberately English in both editions, as requested.
            "exam_name": raw.get("exam_name_english") or data.get("exam_name_english", ""),
            "exam_date": raw.get("exam_date_english", ""),
            "exam_shift": raw.get("exam_shift_english", ""),
            "chapter": raw.get(f"chapter_{language}", ""),
            "visual_assets": raw.get("visual_assets", []),
        }


def render_pdf(questions: list[dict], language: str, destination: Path, title: str):
    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=select_autoescape(["html", "xml"]))
    html = env.get_template("question_book.html").render(questions=questions, language=language, title=title)
    HTML(string=html, base_url=str(Path.cwd())).write_pdf(destination)


def render_docx(questions: list[dict], language: str, destination: Path, title: str):
    document = Document()
    section = document.sections[0]
    section.top_margin = Inches(.45); section.bottom_margin = Inches(.45)
    styles = document.styles
    styles["Normal"].font.name = "Noto Sans Devanagari" if language == "hindi" else "Noto Sans"
    styles["Normal"].font.size = Pt(10)
    document.add_heading(title, level=0)
    previous_chapter = None
    for item in questions:
        if item["chapter"] and (not previous_chapter or item["chapter"] != previous_chapter):
            chapter_label = "अध्याय" if language == "hindi" else "Chapter"
            document.add_heading(f"{chapter_label}: {item['chapter']}", level=1)
        document.add_heading(f"{item['number']}. {item['question']}", level=2)
        if item["exam_name"]:
            details = [f"Exam: {item['exam_name']}"]
            if item["exam_date"]:
                details.append(f"Date: {item['exam_date']}")
            if item["exam_shift"]:
                details.append(f"Shift: {item['exam_shift']}")
            document.add_paragraph(" | ".join(details))
        for visual in item["visual_assets"]:
            # DOCX receives a rasterized rendition, but only from the newly created SVG—not the input PDF.
            svg = Path(visual)
            png = svg.with_suffix(".docx.png")
            cairosvg.svg2png(url=str(svg), write_to=str(png), output_width=1400)
            document.add_picture(str(png), width=Inches(5.8))
        table = document.add_table(rows=0, cols=2)
        table.style = "Light Shading Accent 1"
        for option in item["options"]:
            cells = table.add_row().cells
            cells[0].text, cells[1].text = option["label"], option["text"]
        answer_label = "उत्तर: विकल्प" if language == "hindi" else "Answer: Option"
        document.add_paragraph(f"{answer_label} ({item['answer_label']})", style="Heading 3")
        for section_data in item["solution_sections"]:
            document.add_paragraph(section_data["label"], style="Heading 3")
            document.add_paragraph(section_data["text"])
        previous_chapter = item["chapter"]
    document.save(destination)


def render_all(data: dict, output: Path):
    output.mkdir(parents=True, exist_ok=True)
    for language in ("english", "hindi"):
        questions = list(localized_questions(data, language))
        title = next((item["exam_name"] for item in questions if item["exam_name"]), "")
        render_pdf(questions, language, output / f"questions-{language}.pdf", title)
        render_docx(questions, language, output / f"questions-{language}.docx", title)


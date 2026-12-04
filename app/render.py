"""Branded bilingual HTML/PDF and DOCX renderer."""
from pathlib import Path

from docx import Document
from docx.shared import Inches, Pt
import cairosvg
from jinja2 import Environment, FileSystemLoader
from jinja2 import select_autoescape
from weasyprint import HTML

ROOT = Path(__file__).parent


def localized_questions(data: dict, language: str):
    for raw in data["questions"]:
        yield {
            "number": raw["number"],
            "question": raw[f"{language}_question"],
            "options": [{"label": option["label"], "text": option[language]} for option in raw["options"]],
            "answer_label": raw["answer_label"],
            "explanation": raw[f"{language}_explanation"],
            "exam_name": data.get(f"exam_name_{language}") or ("Practice Questions" if language == "english" else "अभ्यास प्रश्न"),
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
    for item in questions:
        document.add_heading(f"{item['number']}. {item['question']}", level=2)
        exam_label = "परीक्षा" if language == "hindi" else "Exam"
        document.add_paragraph(f"{exam_label}: {item['exam_name']}")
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
        solution_label = "समाधान" if language == "hindi" else "Solution"
        document.add_paragraph(f"{answer_label} ({item['answer_label']})", style="Heading 3")
        document.add_paragraph(solution_label, style="Heading 3")
        document.add_paragraph(item["explanation"])
    document.save(destination)


def render_all(data: dict, output: Path):
    output.mkdir(parents=True, exist_ok=True)
    for language in ("english", "hindi"):
        questions = list(localized_questions(data, language))
        title = data.get(f"exam_name_{language}") or ("Practice Questions" if language == "english" else "अभ्यास प्रश्न")
        render_pdf(questions, language, output / f"questions-{language}.pdf", title)
        render_docx(questions, language, output / f"questions-{language}.docx", title)


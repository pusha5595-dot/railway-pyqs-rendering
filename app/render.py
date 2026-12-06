"""Branded bilingual HTML/PDF and DOCX renderer."""
import base64
from io import BytesIO
from pathlib import Path

from docx import Document
from docx.shared import Inches, Pt
import fitz
from jinja2 import Environment, FileSystemLoader
from jinja2 import select_autoescape
from app.math_render import add_word_math, math_parts, prepare_math

ROOT = Path(__file__).parent


class EquationReview(ValueError):
    def __init__(self, issues):
        self.issues = {page: [message] for page, message in issues.items()}
        super().__init__("One or more equations require review")


def cover_theme(subject: str) -> str:
    """Choose artwork from the detected subject, never from the input filename."""
    subject = subject.casefold()
    for theme, terms in {
        "biology": ("biology", "biological", "जीव"),
        "chemistry": ("chemistry", "chemical", "रसायन"),
        "physics": ("physics", "भौतिक"),
        "mathematics": ("mathematics", "math", "गणित"),
        "history": ("history", "इतिहास"),
        "geography": ("geography", "geographical", "भूगोल"),
        "polity": ("polity", "constitution", "राजनीति", "संविधान"),
    }.items():
        if any(term in subject for term in terms):
            return theme
    return "general"


def bundled_cover(theme: str) -> str:
    """Materialize the approved raster cover from repository-safe text chunks."""
    if theme != "biology":
        return ""
    assets = ROOT / "assets"
    destination = assets / "biology-cover-2026-27.jpg"
    if not destination.exists():
        parts = sorted(assets.glob("biology-cover-2026-27.part*"))
        if not parts:
            return ""
        destination.write_bytes(base64.b64decode("".join(part.read_text(encoding="utf-8").strip() for part in parts)))
    return destination.resolve().as_uri()


def is_math_or_reasoning(subject: str) -> bool:
    subject = subject.casefold()
    return any(term in subject for term in ("math", "mathematics", "reasoning", "quantitative", "aptitude", "गणित", "तर्क"))


def solution_sections(raw: dict, language: str, subject: str) -> list[dict]:
    """Keep the source solution's useful structure instead of flattening it into one paragraph."""
    explanation = raw.get(f"{language}_explanation", {})
    if isinstance(explanation, str):
        return [{"label": "Solution" if language == "english" else "समाधान", "parts": math_parts(explanation)}] if explanation else []
    labels = (
        {
            "correct_option_reason": "Correct option",
            "options_review": "Options review",
            "selectionbook_concept": "SelectionBook Concept",
            "exam_tip": "Exam note",
            "conclusion": "Final answer",
        }
        if language == "english" else {
            "correct_option_reason": "सही विकल्प",
            "options_review": "विकल्पों के बारे में",
            "selectionbook_concept": "SelectionBook Concept",
            "exam_tip": "परीक्षा के लिए महत्वपूर्ण",
            "conclusion": "अंतिम उत्तर",
        }
    )
    if is_math_or_reasoning(subject):
        labels = (
            {
                "correct_option_reason": "Solution",
                "selectionbook_concept": "SelectionBook Concept",
                "conclusion": "Final answer",
            }
            if language == "english" else {
                "correct_option_reason": "हल",
                "selectionbook_concept": "SelectionBook Concept",
                "conclusion": "अंतिम उत्तर",
            }
        )
    return [{"label": label, "parts": math_parts(explanation.get(key, "").strip())} for key, label in labels.items() if explanation.get(key, "").strip()]


def localized_questions(data: dict, language: str):
    for raw in data["questions"]:
        figures = raw.get("located_visuals", [])
        yield {
            "number": raw["number"],
            "source_page": raw.get("source_page", 0),
            "parts": math_parts(raw[f"{language}_question"]),
            "options": [{
                "label": option["label"], "parts": math_parts(option[language]),
                "figures": [v["path"] for v in figures if v["role"] == "option"
                            and v["option"] == option["label"].strip(" .()").casefold()],
            } for option in raw["options"]],
            "answer_label": raw["answer_label"],
            "solution_sections": solution_sections(raw, language, data.get("subject_english", "")),
            # The exam name is deliberately English in both editions, as requested.
            "exam_name": raw.get("exam_name_english") or data.get("exam_name_english", ""),
            "exam_line": raw.get("exam_line_english") or raw.get("exam_name_english") or data.get("exam_name_english", ""),
            "exam_level": raw.get("exam_level_english", ""),
            "exam_stage": raw.get("exam_stage_english", ""),
            "exam_date": raw.get("exam_date_english", ""),
            "exam_shift": raw.get("exam_shift_english", ""),
            "chapter": raw.get(f"chapter_{language}", ""),
            "visual_assets": [v["path"] for v in figures if v["role"] == "question"],
            "solution_figures": [v["path"] for v in figures if v["role"] == "solution"],
        }


def build_chapters(questions: list[dict]) -> list[dict]:
    chapters, seen = [], {}
    for item in questions:
        name = item["chapter"] or "Questions"
        if name not in seen:
            seen[name] = {"name": name, "count": 0, "anchor": f"chapter-{len(chapters) + 1}"}
            chapters.append(seen[name])
        seen[name]["count"] += 1
        item["chapter_anchor"] = seen[name]["anchor"]
    return chapters


def render_pdf(questions: list[dict], language: str, destination: Path, subject: str, chapters: list[dict], cover_subject: str):
    from weasyprint import HTML
    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=select_autoescape(["html", "xml"]))
    env.filters["file_uri"] = lambda asset: Path(asset).resolve().as_uri()
    theme = cover_theme(cover_subject)
    html = env.get_template("question_book.html").render(
        questions=questions, language=language, subject=subject, cover_subject=cover_subject, chapters=chapters,
        cover_theme=theme, cover_image=bundled_cover(theme)
    )
    HTML(string=html, base_url=str(Path.cwd())).write_pdf(destination)


def render_docx(questions: list[dict], language: str, destination: Path, subject: str, chapters: list[dict]):
    document = Document()
    section = document.sections[0]
    section.top_margin = Inches(.45); section.bottom_margin = Inches(.45)
    styles = document.styles
    styles["Normal"].font.name = "Noto Sans Devanagari" if language == "hindi" else "Noto Sans"
    styles["Normal"].font.size = Pt(10)
    document.add_heading(f"SelectionBook of RRB - {subject}", level=0)
    document.add_paragraph("By AR Publication")
    document.add_paragraph("Copyright © AR Publication. All rights reserved.")
    document.add_page_break()
    document.add_heading("How to use this book", level=1)
    document.add_paragraph("Questions are arranged chapter-wise. Every question includes exam, date and shift metadata, answer, option review, exam note and final answer.")
    document.add_heading("Contents", level=1)
    for chapter in chapters:
        document.add_paragraph(f"{chapter['name']} ({chapter['count']} questions)")
    document.add_page_break()
    previous_chapter = None
    equations = {}

    def figure(paragraph, visual, width=5.8):
        svg = Path(visual)
        with fitz.open(stream=svg.read_bytes(), filetype="svg") as image:
            page = image[0]
            scale = min(4, 1400 / max(page.rect.width, page.rect.height))
            png = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=True).tobytes("png")
        paragraph.add_run().add_picture(BytesIO(png), width=Inches(width))

    for item in questions:
        if item["chapter"] and (not previous_chapter or item["chapter"] != previous_chapter):
            chapter_label = "अध्याय" if language == "hindi" else "Chapter"
            document.add_heading(f"{chapter_label}: {item['chapter']}", level=1)
        heading = document.add_heading(f"{item['number']}. ", level=2)
        add_word_math(heading, item["parts"], equations)
        if item["exam_line"]:
            document.add_paragraph(item["exam_line"])
        for visual in item["visual_assets"]:
            figure(document.add_paragraph(), visual)
        table = document.add_table(rows=0, cols=2)
        table.style = "Light Shading Accent 1"
        for option in item["options"]:
            cells = table.add_row().cells
            cells[0].text = option["label"]
            add_word_math(cells[1].paragraphs[0], option["parts"], equations)
            for visual in option["figures"]:
                figure(cells[1].add_paragraph(), visual, 2.5)
        answer_label = "उत्तर: विकल्प" if language == "hindi" else "Answer: Option"
        document.add_paragraph(f"{answer_label} ({item['answer_label']})", style="Heading 3")
        for section_data in item["solution_sections"]:
            document.add_paragraph(section_data["label"], style="Heading 3")
            add_word_math(document.add_paragraph(), section_data["parts"], equations)
        for visual in item["solution_figures"]:
            figure(document.add_paragraph(), visual)
        previous_chapter = item["chapter"]
    document.save(destination)


def render_all(data: dict, output: Path):
    output.mkdir(parents=True, exist_ok=True)
    editions = {language: list(localized_questions(data, language)) for language in ("english", "hindi")}
    fields = (
        (item["source_page"], field["parts"])
        for questions in editions.values() for item in questions
        for field in [item, *item["options"], *item["solution_sections"]]
    )
    issues = prepare_math(fields)
    if issues:
        raise EquationReview(issues)
    for language, questions in editions.items():
        chapters = build_chapters(questions)
        subject = data.get(f"subject_{language}") or data.get("subject_english") or "RRB"
        cover_subject = data.get("subject_english") or subject
        render_pdf(questions, language, output / f"selectionbook-rrb-{language}.pdf", subject, chapters, cover_subject)
        render_docx(questions, language, output / f"selectionbook-rrb-{language}.docx", subject, chapters)

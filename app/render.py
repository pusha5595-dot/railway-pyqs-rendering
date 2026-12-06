"""Branded bilingual HTML/PDF and DOCX renderer."""
import base64
import re
from pathlib import Path

from docx import Document
from docx.shared import Inches, Pt
import cairosvg
from jinja2 import Environment, FileSystemLoader
from jinja2 import select_autoescape
from weasyprint import HTML

ROOT = Path(__file__).parent
SUPERSCRIPTS = str.maketrans("0123456789+-=()", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻⁼⁽⁾")


def normalize_math_notation(value: str) -> str:
    """Render common plain-text maths as readable Unicode in both PDF and DOCX."""
    if not isinstance(value, str):
        return value
    value = re.sub(r"(?:\\)?sqrt\s*\{([^{}]+)\}", r"√(\1)", value, flags=re.I)
    value = re.sub(r"(?:\\)?sqrt\s*\(", "√(", value, flags=re.I)
    value = re.sub(r"\^\{([0-9+\-=()]+)\}", lambda match: match.group(1).translate(SUPERSCRIPTS), value)
    return re.sub(r"\^([0-9+\-=()]+)", lambda match: match.group(1).translate(SUPERSCRIPTS), value)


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
        return [{"label": "Solution" if language == "english" else "समाधान", "text": explanation}] if explanation else []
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
    return [{"label": label, "text": normalize_math_notation(explanation.get(key, "").strip())} for key, label in labels.items() if explanation.get(key, "").strip()]


def localized_questions(data: dict, language: str):
    for raw in data["questions"]:
        yield {
            "number": raw["number"],
            "question": normalize_math_notation(raw[f"{language}_question"]),
            "options": [{"label": option["label"], "text": normalize_math_notation(option[language])} for option in raw["options"]],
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
            "visual_assets": raw.get("visual_assets", []),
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
    env = Environment(loader=FileSystemLoader(ROOT / "templates"), autoescape=select_autoescape(["html", "xml"]))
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
    for item in questions:
        if item["chapter"] and (not previous_chapter or item["chapter"] != previous_chapter):
            chapter_label = "अध्याय" if language == "hindi" else "Chapter"
            document.add_heading(f"{chapter_label}: {item['chapter']}", level=1)
        document.add_heading(f"{item['number']}. {item['question']}", level=2)
        if item["exam_line"]:
            document.add_paragraph(item["exam_line"])
        for visual in item["visual_assets"]:
            # DOCX receives a rasterized rendition, but only from the newly created SVG—not the input PDF.
            svg = Path(visual)
            png = svg.with_suffix(".docx.png")
            try:
                cairosvg.svg2png(url=str(svg), write_to=str(png), output_width=1400)
                document.add_picture(str(png), width=Inches(5.8))
            except (ValueError, OSError):
                # One malformed regenerated SVG must not prevent delivery of the complete book.
                continue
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
        chapters = build_chapters(questions)
        subject = data.get(f"subject_{language}") or data.get("subject_english") or "RRB"
        cover_subject = data.get("subject_english") or subject
        render_pdf(questions, language, output / f"selectionbook-rrb-{language}.pdf", subject, chapters, cover_subject)
        render_docx(questions, language, output / f"selectionbook-rrb-{language}.docx", subject, chapters)


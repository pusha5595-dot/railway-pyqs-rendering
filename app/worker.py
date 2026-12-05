"""GitHub Actions job: download, extract structured questions, then render four files."""
import json
import os
import sys
import re
import time
import unicodedata
from urllib.parse import quote
from concurrent.futures import ThreadPoolExecutor, as_completed
from math import ceil
from pathlib import Path
from xml.etree import ElementTree

import fitz
import gdown
import httpx
from google import genai
from google.genai import types

SYSTEM_PROMPT = """Extract every multiple-choice question from the supplied exam PDF.
Return JSON only, matching the schema. Identify subject_english and subject_hindi from the visible
book cover/chapter headers (for example, Biology/जीव विज्ञान). Return JSON only, matching the schema. Identify the exam name exactly from the visible document
header and attach it to every question. Include source_page as the 1-based page number within the
second PDF batch for every question. It must be English: preserve an existing English exam name
verbatim, otherwise translate the visible exam name accurately into English. Never substitute a
generic name, uploaded filename, URL, or source attribution. Every question's source metadata line
must be captured separately as exam_name_english, exam_level_english, exam_stage_english,
exam_year_english, exam_date_english, and exam_shift_english. exam_name_english is never allowed to be a generic
short form when the source gives more detail. For example, for an NTPC line capture RRB NTPC as
the exam, Undergraduate or Graduate as its level, and CBT 1 or CBT 2 as its stage whenever visible.
Do not drop, merge away, or guess any qualifier; leave a field empty only when it is truly absent. Do
not take these values from a cover page when the question has its own line. Identify each visible
chapter/section heading and attach the current chapter to every question beneath it. Preserve the
source ordering and chapter boundaries exactly.
For every question also return exam_line_english: a faithful English rendering of only the visible
question-level exam metadata, in its original information order, using " · " separators. This is
the exact line that will be printed. Never infer or append a qualification from general knowledge.
For example, if the source says only RRB Group D with date/shift, exam_line_english must not add
Graduate, Undergraduate, CBT 1, CBT 2, or any other qualifier. Include a level/stage only when
that exact qualification is visibly present beside that question.
Exam cycle/year and actual test date are different data. Never convert an exam cycle into a test
date, and never replace a visible test-date year. For example, source metadata "RRB NTPC
Undergraduate CBT 1 2024 · 2 September 2025 · Shift 3" must produce exam_year_english="2024",
exam_date_english="02/09/2025", and exam_line_english="RRB NTPC Undergraduate CBT 1 2024 ·
02/09/2025 · Shift 3". Copy every visible number faithfully; do not infer, calculate, or substitute
dates from external knowledge.
Produce two clean, independent editions for every field:
- english_question, each option.english, and english_explanation must contain English only.
- hindi_question, each option.hindi, and hindi_explanation must contain Hindi only.
If the source has only one language, accurately translate it to create the other edition. Do not
copy Hindi into English fields or English into Hindi fields, except unavoidable universally-used
symbols, numbers, formulae, chemical symbols, and proper nouns.
Extract explanations faithfully and in full detail. Do not summarize, shorten, simplify away,
or omit any reasoning, calculation, rule, example, key term, caution, formula, or intermediate
calculation that appears in the source explanation. Preserve source line breaks, equations,
numbered steps, symbols and order of reasoning. For Mathematics and Reasoning questions this is
mandatory: reproduce the source method and step sequence as a faithful typeset translation, never
replace it with a shorter AI solution. Preserve its structure in five fields: correct_option_reason,
options_review, selectionbook_concept, exam_tip, and conclusion. Put source content headed अवधारणा,
Concept, short trick, formula, or method note into selectionbook_concept; the rendered label is
"SelectionBook Concept" (never "अवधारणा"). Produce an equally detailed translation for the other language.
For Mathematics and Reasoning only, options_review must always be an empty string. Do not explain
wrong options and do not add an options-elimination section. Keep all of the source's actual
solution working in correct_option_reason, its concept/short trick in selectionbook_concept, and
do not put a याद रखें/Remember/reminder section in exam_tip. Keep exam_tip empty for Mathematics
and Reasoning. Normalise a visible calendar date to DD/MM/YYYY, for example
20 June 2026 becomes 20/06/2026; retain the visible Shift number/text exactly.
Only where a source genuinely has no explanation, create a complete step-by-step explanation from
the question and its provided answer. Use natural, properly formed Unicode Hindi/English, never
character-by-character OCR fragments.
For every diagram/chart/table/figure used by a question, give its page number and a normalized
bbox [left, top, right, bottom] in the range 0..1000; use an empty array when absent. Never mark
a question statement, its translated duplicate, answer options, explanation, heading, footer, or
ordinary text/formula as a visual. Visuals are only genuine diagrams, graphs, charts, tables,
maps, labelled figures, geometric drawings, or scientific illustrations.
Never invent an answer or explanation. If either is unavailable, use an empty string."""

SCHEMA = {
    "type": "object", "properties": {
        "subject_english": {"type": "string"}, "subject_hindi": {"type": "string"},
        "exam_name_english": {"type": "string"}, "exam_name_hindi": {"type": "string"},
        "questions": {"type": "array", "items": {
        "type": "object", "properties": {
            "number": {"type": "integer"}, "source_page": {"type": "integer"},
            "exam_name_english": {"type": "string"}, "exam_level_english": {"type": "string"}, "exam_stage_english": {"type": "string"}, "exam_year_english": {"type": "string"}, "exam_date_english": {"type": "string"}, "exam_shift_english": {"type": "string"}, "exam_line_english": {"type": "string"},
            "chapter_english": {"type": "string"}, "chapter_hindi": {"type": "string"},
            "english_question": {"type": "string"}, "hindi_question": {"type": "string"},
            "options": {"type": "array", "items": {"type": "object", "properties": {"label": {"type": "string"}, "english": {"type": "string"}, "hindi": {"type": "string"}}, "required": ["label", "english", "hindi"]}},
            "answer_label": {"type": "string"},
            "english_explanation": {"type": "object", "properties": {
                "correct_option_reason": {"type": "string"}, "options_review": {"type": "string"}, "selectionbook_concept": {"type": "string"}, "exam_tip": {"type": "string"}, "conclusion": {"type": "string"}
            }, "required": ["correct_option_reason", "options_review", "selectionbook_concept", "exam_tip", "conclusion"]},
            "hindi_explanation": {"type": "object", "properties": {
                "correct_option_reason": {"type": "string"}, "options_review": {"type": "string"}, "selectionbook_concept": {"type": "string"}, "exam_tip": {"type": "string"}, "conclusion": {"type": "string"}
            }, "required": ["correct_option_reason", "options_review", "selectionbook_concept", "exam_tip", "conclusion"]},
            "visuals": {"type": "array", "items": {"type": "object", "properties": {"page": {"type": "integer"}, "bbox": {"type": "array", "items": {"type": "number"}, "minItems": 4, "maxItems": 4}}, "required": ["page", "bbox"]}}
        }, "required": ["number", "source_page", "exam_name_english", "exam_level_english", "exam_stage_english", "exam_year_english", "exam_date_english", "exam_shift_english", "exam_line_english", "chapter_english", "chapter_hindi", "english_question", "hindi_question", "options", "answer_label", "english_explanation", "hindi_explanation", "visuals"]
    }}}, "required": ["subject_english", "subject_hindi", "exam_name_english", "exam_name_hindi", "questions"]
}


def gemini_keys():
    return [os.environ[f"GEMINI_API_KEY_{index}"] for index in range(1, 8) if os.getenv(f"GEMINI_API_KEY_{index}")]


def available_models(client) -> list[str]:
    """Use every account-visible model that advertises generateContent, not a hard-coded model list."""
    models = []
    for model in client.models.list():
        actions = getattr(model, "supported_actions", []) or getattr(model, "supported_generation_methods", []) or []
        if "generateContent" in actions:
            models.append(model.name.removeprefix("models/"))
    # Prefer document-capable Gemini models first; others remain fallbacks and are attempted too.
    return sorted(set(models), key=lambda name: ("gemini" not in name.lower(), "flash" not in name.lower(), name))


def model_attempts():
    """Yield every usable key/model pair. An unavailable or quota-limited model simply falls through."""
    for key in gemini_keys():
        client = genai.Client(api_key=key)
        try:
            for model in available_models(client):
                yield client, model
        except Exception:
            continue


def extract_chunk(key: str, chunk_path: Path, page_offset: int, context_path: Path) -> dict:
    """A key processes one short page batch; other account-visible models are fallbacks."""
    client, last_error = genai.Client(api_key=key), None
    uploaded = client.files.upload(file=str(chunk_path))
    context = client.files.upload(file=str(context_path))
    for model in available_models(client):
        try:
            response = client.models.generate_content(
                model=model, contents=[
                    "The first PDF is book/chapter context only; do not extract questions from it. Extract questions only from the second PDF.",
                    context, uploaded, SYSTEM_PROMPT,
                ],
                config=types.GenerateContentConfig(response_mime_type="application/json", response_json_schema=SCHEMA, temperature=0, max_output_tokens=16384),
            )
            candidate = json.loads(response.text)
            if isinstance(candidate.get("questions"), list):
                # Canonical Unicode prevents broken Devanagari matra/conjunct sequences in PDF renderers.
                def normalize(value):
                    if isinstance(value, str):
                        return unicodedata.normalize("NFC", value.strip())
                    if isinstance(value, list):
                        return [normalize(item) for item in value]
                    if isinstance(value, dict):
                        return {name: normalize(item) for name, item in value.items()}
                    return value
                candidate = normalize(candidate)
                for question in candidate["questions"]:
                    question["source_page"] += page_offset
                    for visual in question.get("visuals", []):
                        visual["page"] += page_offset
                return candidate
        except Exception as error:
            last_error = error
    raise RuntimeError(f"Batch {chunk_path.name} failed: {last_error}")


def extract(pdf_path: Path) -> dict:
    """Split the PDF across the four keys so document extraction happens in parallel."""
    keys = gemini_keys()
    if not keys:
        raise RuntimeError("No Gemini API keys configured")
    source = fitz.open(pdf_path)
    chunks_dir = Path("work/chunks")
    chunks_dir.mkdir(parents=True, exist_ok=True)
    # Small batches keep detailed bilingual explanations below a model's output limit.
    pages_per_chunk = max(1, int(os.getenv("PAGES_PER_BATCH", "5")))
    context = fitz.open()
    context.insert_pdf(source, from_page=0, to_page=min(2, len(source) - 1))
    context_path = chunks_dir / "book-context.pdf"
    context.save(context_path)
    chunks = []
    for index, start in enumerate(range(0, len(source), pages_per_chunk)):
        chunk = fitz.open()
        chunk.insert_pdf(source, from_page=start, to_page=min(start + pages_per_chunk, len(source)) - 1)
        chunk_path = chunks_dir / f"pages-{index + 1}.pdf"
        chunk.save(chunk_path)
        chunks.append((chunk_path, start))

    candidates = []
    with ThreadPoolExecutor(max_workers=min(len(keys), len(chunks))) as executor:
        futures = [executor.submit(extract_chunk, keys[index % len(keys)], chunk_path, offset, context_path) for index, (chunk_path, offset) in enumerate(chunks)]
        for future in as_completed(futures):
            candidates.append(future.result())

    def has_content(value):
        if isinstance(value, str):
            return bool(value.strip())
        if isinstance(value, dict):
            return any(has_content(item) for item in value.values())
        if isinstance(value, list):
            return any(has_content(item) for item in value)
        return bool(value)

    def completeness(question):
        return sum(has_content(question.get(field)) for field in ("english_question", "hindi_question", "english_explanation", "hindi_explanation")) + len(question.get("options", []))

    merged = {}
    for candidate in candidates:
        for question in candidate["questions"]:
            number, source_page = question.get("number"), question.get("source_page")
            identity = (source_page, number)
            if isinstance(number, int) and isinstance(source_page, int) and (identity not in merged or completeness(question) > completeness(merged[identity])):
                merged[identity] = question
    # Question-level metadata wins; document-level metadata only fills a genuinely missing value.
    def title(field):
        return next((item.get(field, "").strip() for item in candidates if item.get(field, "").strip()), "")

    document_exam_english = title("exam_name_english")
    document_exam_hindi = title("exam_name_hindi")
    questions = [merged[identity] for identity in sorted(merged)]
    for question in questions:
        question["exam_name_english"] = question.get("exam_name_english", "").strip() or document_exam_english

    return {
        "subject_english": title("subject_english"),
        "subject_hindi": title("subject_hindi"),
        "exam_name_english": document_exam_english,
        "exam_name_hindi": document_exam_hindi,
        "questions": questions,
    }


SVG_PROMPT = """Redraw this exam diagram as a precise, clean, standalone SVG.
Keep every label, line, number, arrow, axis, table cell and geometric relation visible. Preserve
the source diagram's proportions exactly: never stretch, squash, or use non-uniform scaling.
Use a true SVG <circle> for a source circle. For a pie chart, use equal-radius circular arcs around
one common centre; never draw a pie chart as an ellipse. Keep charts, maps, geometry and all other
shapes in their original aspect ratio. Set preserveAspectRatio="xMidYMid meet".
Return SVG markup only: no Markdown fences, no explanation, no external image/font/link/script,
and no document title, source filename, URL, watermark, or attribution."""

VISUAL_GATE_PROMPT = """Classify this image crop before it can be put in an exam output.
Return {\"keep\": true} only for a genuine diagram, graph, chart, table, map, labelled figure,
geometric drawing, or scientific illustration that is required to answer the question.
Return {\"keep\": false} for any question statement, bilingual/translated duplicate, answer
option, solution text, heading, footer, watermark, ordinary paragraph, or a crop that is mostly
text. Do not treat text merely because it is boxed or styled as a diagram."""

VISUAL_GATE_SCHEMA = {
    "type": "object",
    "properties": {"keep": {"type": "boolean"}},
    "required": ["keep"],
}


def clean_svg(raw: str) -> str:
    svg = re.sub(r"^```(?:svg|xml)?\s*|\s*```$", "", raw.strip(), flags=re.I)
    if not svg.startswith("<svg") or re.search(r"<(?:script|foreignObject)\b|(?:href|src)=['\"](?:https?:|//)", svg, re.I):
        raise ValueError("Model did not return a safe standalone SVG")
    root = ElementTree.fromstring(svg)  # Reject malformed XML before embedding it into the output.
    root.set("preserveAspectRatio", "xMidYMid meet")
    for element in root.iter():
        transform = element.attrib.get("transform", "")
        for x_scale, y_scale in re.findall(r"scale\(\s*([-+]?\d*\.?\d+)\s*[, ]\s*([-+]?\d*\.?\d+)", transform):
            if abs(float(x_scale) - float(y_scale)) > 0.00001:
                raise ValueError("SVG uses non-uniform scaling")
    return ElementTree.tostring(root, encoding="unicode")


def is_real_visual(image) -> bool:
    """Reject text crops before an SVG model can turn them into malformed duplicate text."""
    for client, model in model_attempts():
        try:
            response = client.models.generate_content(
                model=model,
                contents=[VISUAL_GATE_PROMPT, image],
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_json_schema=VISUAL_GATE_SCHEMA,
                    temperature=0,
                ),
            )
            return bool(json.loads(response.text).get("keep"))
        except Exception:
            continue
    # It is safer to omit an uncertain crop than to insert unreadable duplicated text.
    return False


def redraw_visuals(source: Path, data: dict, asset_dir: Path):
    asset_dir.mkdir(parents=True, exist_ok=True)
    document = fitz.open(source)
    for question in data["questions"]:
        question["visual_assets"] = []
        for index, visual in enumerate(question["visuals"]):
            page_number = visual["page"] - 1
            if not 0 <= page_number < len(document):
                continue
            page = document[page_number]
            rect = page.rect
            l, t, r, b = visual["bbox"]
            clip = fitz.Rect(rect.width*l/1000, rect.height*t/1000, rect.width*r/1000, rect.height*b/1000)
            if clip.is_empty or clip.width < 4 or clip.height < 4:
                continue
            crop = asset_dir / f"q{question['number']}-{index}-reference.png"
            page.get_pixmap(matrix=fitz.Matrix(2, 2), clip=clip, alpha=False).save(crop)
            svg_file = asset_dir / f"q{question['number']}-{index}.svg"
            last_error = None
            image = types.Part.from_bytes(data=crop.read_bytes(), mime_type="image/png")
            if not is_real_visual(image):
                crop.unlink(missing_ok=True)
                continue
            for client, model in model_attempts():
                try:
                    response = client.models.generate_content(model=model, contents=[SVG_PROMPT, image])
                    svg_file.write_text(clean_svg(response.text), encoding="utf-8")
                    question["visual_assets"].append(str(svg_file))
                    break
                except Exception as error:
                    last_error = error
            else:
                raise RuntimeError(f"Could not redraw diagram for question {question['number']}: {last_error}")
            crop.unlink(missing_ok=True)  # The source crop must never become a delivered artifact.


def download_source(file_id: str, source_url: str, destination: Path, token: str):
    if source_url:
        # Use the file ID rather than gdown's newer `fuzzy` option so the prebuilt renderer image
        # works with both older and newer gdown releases.
        match = re.search(r"/(?:file|document)/d/([A-Za-z0-9_-]+)|[?&]id=([A-Za-z0-9_-]+)", source_url)
        if not match:
            raise RuntimeError("Google Drive link must be a shared file link containing a file ID.")
        drive_id = next(group for group in match.groups() if group)
        downloaded = gdown.download(id=drive_id, output=str(destination), quiet=False)
        if not downloaded or not destination.exists() or destination.stat().st_size == 0:
            raise RuntimeError("Google Drive PDF could not be downloaded. Set sharing to Anyone with the link.")
    else:
        file_info = httpx.get(f"https://api.telegram.org/bot{token}/getFile?file_id={file_id}").json()["result"]
        destination.write_bytes(httpx.get(f"https://api.telegram.org/file/bot{token}/{file_info['file_path']}").content)
    with destination.open("rb") as stream:
        signature = stream.read(4)
    if signature != b"%PDF":
        raise RuntimeError("The supplied file is not a readable PDF.")


def send_document_with_retry(token: str, chat_id: str, document: Path, attempts: int = 4):
    """Retry only transient Telegram upload failures without masking permanent API errors."""
    endpoint = f"https://api.telegram.org/bot{token}/sendDocument"
    last_error = None
    for attempt in range(attempts):
        try:
            with document.open("rb") as stream:
                response = httpx.post(endpoint, data={"chat_id": chat_id}, files={"document": stream}, timeout=120)
            response.raise_for_status()
            return
        except httpx.TransportError as error:
            last_error = error
        except httpx.HTTPStatusError as error:
            if error.response.status_code not in (429, 500, 502, 503, 504):
                raise
            last_error = error
        if attempt < attempts - 1:
            time.sleep(2 ** attempt)
    raise RuntimeError(f"Telegram could not receive {document.name} after {attempts} attempts: {last_error}")


def send_message(token: str, chat_id: str, text: str):
    """Send a plain status/link message without exposing input-file metadata."""
    response = httpx.post(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data={"chat_id": chat_id, "text": text, "disable_web_page_preview": True},
        timeout=30,
    )
    response.raise_for_status()


def release_for_large_outputs() -> dict:
    """Create one private GitHub Release for this run and return its upload endpoint.

    Release assets are intentional durable output storage.  Actions artifacts are not used here:
    they are temporary build artifacts and can expire.
    """
    repository = os.environ.get("GITHUB_REPOSITORY", "").strip()
    run_id = os.environ.get("GITHUB_RUN_ID", "").strip()
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    if not repository or not run_id or not token:
        raise RuntimeError("GitHub output storage is not configured for this workflow run.")

    tag = f"selectionbook-output-{run_id}"
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    response = httpx.post(
        f"https://api.github.com/repos/{repository}/releases",
        headers=headers,
        json={
            "tag_name": tag,
            "name": "SelectionBook output",
            "body": "Generated book files.",
            "draft": False,
            "prerelease": False,
            "generate_release_notes": False,
        },
        timeout=60,
    )
    response.raise_for_status()
    release = response.json()
    release["_headers"] = headers
    return release


def upload_release_asset(release: dict, document: Path) -> str:
    """Upload an output document and return GitHub's authenticated download URL."""
    upload_url = release["upload_url"].split("{")[0]
    response = httpx.post(
        f"{upload_url}?name={quote(document.name)}",
        headers={**release["_headers"], "Content-Type": "application/octet-stream"},
        content=document.read_bytes(),
        timeout=600,
    )
    response.raise_for_status()
    return response.json()["browser_download_url"]


def main():
    file_id, chat_id = sys.argv[1], sys.argv[2]
    source_url = sys.argv[3] if len(sys.argv) > 3 else ""
    token = os.environ["TELEGRAM_BOT_TOKEN"]
    work = Path("work"); work.mkdir(exist_ok=True)
    pdf_path = work / "input.pdf"
    download_source(file_id, source_url, pdf_path, token)
    data = extract(pdf_path)
    redraw_visuals(pdf_path, data, work / "assets")
    (work / "questions.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    from app.render import render_all
    render_all(data, Path("output"))
    release = None
    for item in Path("output").glob("*"):
        if item.stat().st_size > 50 * 1024 * 1024:
            if release is None:
                release = release_for_large_outputs()
            url = upload_release_asset(release, item)
            send_message(
                token,
                chat_id,
                "Your SelectionBook output is over Telegram's 50 MB limit. "
                "Download it securely from GitHub:\n" + url,
            )
        else:
            send_document_with_retry(token, chat_id, item)


if __name__ == "__main__":
    main()


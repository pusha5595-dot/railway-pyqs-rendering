"""GitHub Actions job: download, extract structured questions, then render four files."""
import json
import os
import sys
import re
import time
import unicodedata
import base64
import gzip
import hashlib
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
from app.coverage import assign_source_ids, question_issues, source_inventory
from app.figures import figure_bounds, isolated_svg, normalize_svg, verify_figure

# The SDK forwards this value as milliseconds.  Passing `180` created a one-second deadline,
# which Gemini rejects (its minimum is ten seconds). Three minutes is 180,000 milliseconds.
MODEL_TIMEOUT = types.HttpOptions(timeout=180_000)

SYSTEM_PROMPT = """Extract every multiple-choice question from the supplied exam PDF.
Use Unicode for simple math symbols. For fractions, nested or indexed radicals, and complex
exponents use LaTeX inside dollar delimiters, preserving the exact source math.
For every visual include placement question, option, or solution, and the option label when
placement is option. Include charts, tables, and diagram-based answer choices.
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
            "visuals": {"type": "array", "items": {"type": "object", "properties": {"page": {"type": "integer"}, "bbox": {"type": "array", "items": {"type": "number"}, "minItems": 4, "maxItems": 4}, "placement": {"type": "string", "enum": ["question", "option", "solution"]}, "option_label": {"type": "string"}}, "required": ["page", "bbox", "placement", "option_label"]}}
        }, "required": ["number", "source_page", "exam_name_english", "exam_level_english", "exam_stage_english", "exam_year_english", "exam_date_english", "exam_shift_english", "exam_line_english", "chapter_english", "chapter_hindi", "english_question", "hindi_question", "options", "answer_label", "english_explanation", "hindi_explanation", "visuals"]
    }}}, "required": ["subject_english", "subject_hindi", "exam_name_english", "exam_name_hindi", "questions"]
}


def gemini_keys():
    return [os.environ[f"GEMINI_API_KEY_{index}"] for index in range(1, 11) if os.getenv(f"GEMINI_API_KEY_{index}")]


def available_models(client) -> list[str]:
    """Use every account-visible model that advertises generateContent, not a hard-coded model list."""
    models = []
    for model in client.models.list():
        actions = getattr(model, "supported_actions", []) or getattr(model, "supported_generation_methods", []) or []
        if "generateContent" in actions:
            models.append(model.name.removeprefix("models/"))
    # `models.list()` also exposes image generators, research agents and Gemma models. They are
    # not interchangeable with a structured PDF extraction endpoint; trying them wastes quota.
    excluded = ("image", "nano", "banana", "gemma", "research", "antigravity", "omni", "tts", "live", "gemini-2.5")
    extraction_models = [name for name in models if "gemini" in name.lower() and "flash" in name.lower() and not any(term in name.lower() for term in excluded)]
    # Prefer the high-RPM Flash Lite text models. Other compatible Flash models remain fallbacks.
    return sorted(set(extraction_models), key=lambda name: ("flash-lite" not in name.lower(), name))


def model_attempts():
    """Yield every usable key/model pair. An unavailable or quota-limited model simply falls through."""
    for key in gemini_keys():
        client = genai.Client(api_key=key)
        try:
            for model in available_models(client):
                yield client, model
        except Exception:
            continue


class TruncatedChunk(ValueError):
    pass


class ReviewRequired(ValueError):
    def __init__(self, issues):
        self.issues = issues
        super().__init__("Source verification requires review on page(s): " + ", ".join(map(str, sorted(issues))))


def extract_chunk(keys: list[str], chunk_path: Path, page_offset: int, context_path: Path, targets: int) -> dict:
    """Try every key and every visible model before allowing one chunk to stop a job."""
    last_error = None
    # A Gemini uploaded-file handle belongs to one API key.  On a provider-capacity failure we
    # upload the small chunk under the next account and genuinely fail over to that key.
    for round_number in range(4):
        for key in keys:
            client = genai.Client(api_key=key)
            key_slot = keys.index(key) + 1
            try:
                uploaded = client.files.upload(file=str(chunk_path))
                context = client.files.upload(file=str(context_path))
            except Exception as error:
                last_error = error
                continue
            for model in available_models(client):
                try:
                    print(f"Gemini extract: chunk={chunk_path.name} round={round_number + 1} key_slot={key_slot} model={model}", flush=True)
                    contents = [uploaded, SYSTEM_PROMPT]
                    if page_offset > 0:
                        contents = [
                            "The first PDF is book/chapter context only; do not extract questions from it. Extract questions only from the second PDF.",
                            context,
                            *contents,
                        ]
                    contents.append(
                            f"Extract questions starting only on pages 1 through {targets} of the second PDF. "
                            "Its last page may be continuation context. Read it for options, solutions and figures "
                            "belonging to earlier questions. Use the page where each question starts."
                    )
                    response = client.models.generate_content(
                        model=model,
                        contents=contents,
                        config=types.GenerateContentConfig(
                            response_mime_type="application/json",
                            response_json_schema=SCHEMA,
                            temperature=0,
                            max_output_tokens=32768,
                            http_options=MODEL_TIMEOUT,
                        ),
                    )
                    if any(getattr(item.finish_reason, "value", item.finish_reason) == "MAX_TOKENS"
                           for item in (response.candidates or [])):
                        raise TruncatedChunk("Gemini stopped at its output token limit")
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
                except TruncatedChunk as error:
                    # A detailed page can exceed one model's output limit. Try the next
                    # available model/key before marking the page for review.
                    print(f"Gemini extract truncated: chunk={chunk_path.name} key_slot={key_slot} model={model}", flush=True)
                    last_error = error
                    continue
                except Exception as error:
                    print(f"Gemini extract failed: chunk={chunk_path.name} key_slot={key_slot} model={model} error={type(error).__name__}: {error}", flush=True)
                    last_error = error
        if round_number < 3:
            time.sleep(15 * (round_number + 1))
    raise RuntimeError(f"Batch {chunk_path.name} failed: {last_error}")


def extract(pdf_path: Path, first_page: int = 0, last_page: int | None = None) -> dict:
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
    final_page = min(last_page if last_page is not None else len(source), len(source))
    def save_chunk(start, end):
        chunk_path = chunks_dir / f"pages-{start + 1}-{end}.pdf"
        with fitz.open() as chunk:
            with fitz.open(pdf_path) as original:
                chunk.insert_pdf(original, from_page=start, to_page=min(end, len(original) - 1))
            chunk.save(chunk_path)
        return chunk_path

    def read_range(chunk_start, chunk_end, rotated_keys):
        chunk_path = save_chunk(chunk_start, chunk_end)
        try:
            return [extract_chunk(rotated_keys, chunk_path, chunk_start, context_path, chunk_end - chunk_start)]
        except TruncatedChunk:
            if chunk_end - chunk_start == 1:
                raise ReviewRequired({chunk_start + 1: ["extraction exceeded the model's output limit"]})
            midpoint = (chunk_start + chunk_end) // 2
            return read_range(chunk_start, midpoint, rotated_keys) + read_range(midpoint, chunk_end, rotated_keys)

    chunks = [(start, min(start + pages_per_chunk, final_page))
              for start in range(first_page, final_page, pages_per_chunk)]

    candidates = []
    # Low-RPM free-tier models reject large bursts. Two concurrent chunks still use multiple
    # accounts/models, while keeping request spikes below the 20-RPM limits seen in AI Studio.
    max_parallel = max(1, int(os.getenv("MAX_PARALLEL_CHUNKS", "2")))
    with ThreadPoolExecutor(max_workers=min(max_parallel, len(chunks))) as executor:
        futures = [
            executor.submit(read_range, start, end, keys[index % len(keys):] + keys[:index % len(keys)])
            for index, (start, end) in enumerate(chunks)
        ]
        for future in as_completed(futures):
            candidates.extend(future.result())

    # Question-level metadata wins; document-level metadata only fills a genuinely missing value.
    def title(field):
        return next((item.get(field, "").strip() for item in candidates if item.get(field, "").strip()), "")

    document_exam_english = title("exam_name_english")
    document_exam_hindi = title("exam_name_hindi")
    questions = [q for candidate in candidates for q in candidate["questions"]]
    source.close()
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
    # CairoSVG needs a concrete intrinsic size. Models occasionally omit all sizing attributes;
    # preserve a supplied viewBox, otherwise use a neutral drawing canvas instead of failing a
    # whole book render.
    if not root.get("viewBox"):
        root.set("viewBox", "0 0 1000 600")
    if not root.get("width"):
        root.set("width", "1000")
    if not root.get("height"):
        root.set("height", "600")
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
                    http_options=MODEL_TIMEOUT,
                ),
            )
            return bool(json.loads(response.text).get("keep"))
        except Exception:
            continue
    # It is safer to omit an uncertain crop than to insert unreadable duplicated text.
    return False


def redraw_visuals(source: Path, data: dict):
    issues = {}
    with fitz.open(source) as document:
        for question in data["questions"]:
            question["verified_visuals"] = []
            for index, visual in enumerate(question.get("visuals", [])):
                source_page = question["source_page"]
                try:
                    page_number = visual["page"] - 1
                    if not 0 <= page_number < len(document):
                        raise ValueError("diagram source page is out of range")
                    page = document[page_number]
                    clip = figure_bounds(page, visual["bbox"])
                    reference = page.get_pixmap(matrix=fitz.Matrix(2, 2), clip=clip, alpha=False).tobytes("png")
                    image = types.Part.from_bytes(data=reference, mime_type="image/png")
                    if not is_real_visual(image):
                        raise ValueError("diagram crop could not be confirmed")
                    try:
                        svg = normalize_svg(isolated_svg(document, page_number, clip))
                        verify_figure(reference, svg)
                    except (ValueError, RuntimeError, ElementTree.ParseError):
                        svg = redraw_scanned_figure(image, reference)
                    role = visual.get("placement")
                    if role not in {"question", "option", "solution"}:
                        raise ValueError("diagram has no verified question, option or solution placement")
                    option = visual.get("option_label", "").strip(" .()").casefold()
                    if role == "option" and option not in {
                        o["label"].strip(" .()").casefold() for o in question["options"]
                    }:
                        raise ValueError("diagram option label could not be matched")
                    question["verified_visuals"].append({"index": index, "role": role, "option": option, "svg": svg})
                except (ValueError, RuntimeError, TypeError, KeyError, ElementTree.ParseError) as error:
                    issues.setdefault(source_page, []).append(f"question {question['number']} diagram {index + 1}: {error}")
    return issues


def redraw_scanned_figure(image, reference):
    # Try every configured account/model pair; one model's quota must not block failover.
    for client, model in model_attempts():
        try:
            response = client.models.generate_content(
                model=model, contents=[SVG_PROMPT, image],
                config=types.GenerateContentConfig(http_options=MODEL_TIMEOUT),
            )
            svg = normalize_svg(response.text)
            verify_figure(reference, svg)
            return svg
        except Exception:
            # Quota/model failures and malformed SVGs must fall through to the next
            # configured model instead of aborting the entire batch.
            continue
    # Lossless last-resort fallback: keep the exact source crop inside a safe SVG
    # so a diagram is never silently omitted when model vectorization is uncertain.
    with fitz.open(stream=reference, filetype="png") as image_doc:
        rect = image_doc[0].rect
    encoded = base64.b64encode(reference).decode()
    fallback = (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {rect.width:g} {rect.height:g}" '
        f'width="{rect.width:g}" height="{rect.height:g}" preserveAspectRatio="xMidYMid meet">'
        f'<image href="data:image/png;base64,{encoded}" x="0" y="0" width="{rect.width:g}" '
        f'height="{rect.height:g}" preserveAspectRatio="xMidYMid meet"/></svg>'
    )
    fallback = normalize_svg(fallback)
    verify_figure(reference, fallback)
    return fallback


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


def github_context() -> tuple[str, str, str]:
    repository = os.environ.get("GITHUB_REPOSITORY", "").strip()
    token = os.environ.get("GITHUB_TOKEN", "").strip()
    sha = os.environ.get("GITHUB_SHA", "").strip()
    if not repository or not token or not sha:
        raise RuntimeError("GitHub checkpoint storage is not configured for this workflow run.")
    return repository, token, sha


def github_headers(token: str) -> dict:
    return {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def job_branch() -> str:
    """Create an isolated private branch for resumable job state, if needed."""
    repository, token, sha = github_context()
    branch = "selectionbook-job-storage"
    headers = github_headers(token)
    lookup = httpx.get(f"https://api.github.com/repos/{repository}/git/ref/heads/{branch}", headers=headers, timeout=30)
    if lookup.status_code == 404:
        created = httpx.post(
            f"https://api.github.com/repos/{repository}/git/refs", headers=headers,
            json={"ref": f"refs/heads/{branch}", "sha": sha}, timeout=30,
        )
        if created.status_code not in (201, 422):
            created.raise_for_status()
    elif lookup.status_code != 200:
        lookup.raise_for_status()
    return branch


def checkpoint_path(job_id: str, name: str) -> str:
    return f"selectionbook-jobs/{job_id}/{name}"


def save_checkpoint(job_id: str, name: str, value: dict):
    """Persist a small JSON checkpoint so a cancelled Action loses no completed batch."""
    repository, token, _ = github_context()
    branch = job_branch()
    path = checkpoint_path(job_id, name)
    headers = github_headers(token)
    endpoint = f"https://api.github.com/repos/{repository}/contents/{path}"
    existing = httpx.get(endpoint, headers=headers, params={"ref": branch}, timeout=30)
    payload = {
        "message": f"Checkpoint SelectionBook job {job_id}",
        # Gzip keeps bilingual text and SVG checkpoints comfortably below the Contents API size limit.
        "content": base64.b64encode(gzip.compress(json.dumps(value, ensure_ascii=False, separators=(",", ":")).encode())).decode(),
        "branch": branch,
    }
    if existing.status_code == 200:
        payload["sha"] = existing.json()["sha"]
    elif existing.status_code != 404:
        existing.raise_for_status()
    response = httpx.put(endpoint, headers=headers, json=payload, timeout=60)
    response.raise_for_status()


def load_checkpoint(job_id: str, name: str) -> dict | None:
    repository, token, _ = github_context()
    path = checkpoint_path(job_id, name)
    response = httpx.get(
        f"https://api.github.com/repos/{repository}/contents/{path}", headers=github_headers(token),
        params={"ref": "selectionbook-job-storage"}, timeout=30,
    )
    if response.status_code == 404:
        return None
    response.raise_for_status()
    return json.loads(gzip.decompress(base64.b64decode(response.json()["content"])).decode())


def restore_visuals(data: dict, asset_dir: Path):
    asset_dir.mkdir(parents=True, exist_ok=True)
    for question in data["questions"]:
        question["located_visuals"] = []
        for visual in question["verified_visuals"]:
            question_id = question["source_id"].replace(":", "-")
            path = asset_dir / f"q{question_id}-{visual['index']}.svg"
            path.write_text(normalize_svg(visual["svg"]), encoding="utf-8")
            question["located_visuals"].append({"path": str(path.resolve()), "role": visual["role"], "option": visual["option"]})


def audit_batch(pdf_path, start, end, saved):
    with fitz.open(pdf_path) as document:
        inventory = source_inventory(document, start, end)
    data = saved if saved is not None else extract(pdf_path, start, end)
    questions = data["questions"]
    issues = question_issues(inventory, questions)
    repair_pages = set(issues)
    repair_pages.update(
        q["source_page"] for q in questions
        if q.get("source_page") in inventory
        and any("placement" not in v for v in q.get("visuals", []))
    )
    if repair_pages:
        questions = [q for q in questions if q.get("source_page") in inventory and q["source_page"] not in repair_pages]
        for page in sorted(repair_pages):
            replacement = extract(pdf_path, page - 1, page)
            questions.extend(replacement["questions"])
        data["questions"] = questions
        issues = question_issues(inventory, questions)
    if not issues:
        data["questions"] = assign_source_ids(inventory, questions)
        issues = redraw_visuals(pdf_path, data)
    data["verification_version"] = 1
    data["review_issues"] = issues
    return data


def checkpoint_has_unique_ids(data: dict) -> bool:
    """Return true only when a saved checkpoint can safely participate in assembly."""
    questions = data.get("questions")
    if not isinstance(questions, list) or not questions:
        return False
    identifiers = [q.get("source_id") for q in questions if isinstance(q, dict)]
    return len(identifiers) == len(questions) and all(identifiers) and len(identifiers) == len(set(identifiers))


def dispatch_next_batch(file_id: str, chat_id: str, source_url: str, job_id: str, start_page: int, retry_attempt: int = 0):
    repository, token, _ = github_context()
    response = httpx.post(
        f"https://api.github.com/repos/{repository}/dispatches", headers=github_headers(token),
        json={
            "event_type": "telegram-pdf",
            "client_payload": {
                "file_id": file_id, "chat_id": chat_id, "source_url": source_url,
                "job_id": job_id, "start_page": start_page, "retry_attempt": retry_attempt,
            },
        },
        timeout=30,
    )
    response.raise_for_status()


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
    job_id = os.environ.get("JOB_ID", "").strip() or os.environ.get("GITHUB_RUN_ID", "").strip()
    start_page = max(0, int(os.environ.get("START_PAGE", "0") or 0))
    pages_per_run = max(1, int(os.environ.get("PAGES_PER_RUN", "25")))
    if not re.fullmatch(r"\d{1,30}", job_id):
        raise RuntimeError("Invalid job ID for resumable processing.")
    manifest = load_checkpoint(job_id, "manifest.json") or {}
    if os.getenv("RECOVERY_JOB_ID") or (manifest and not (source_url or file_id)):
        if not manifest:
            raise RuntimeError("The recovery job has no saved manifest.")
        source_url, file_id = manifest.get("source_url", ""), manifest.get("file_id", "")
        chat_id = str(manifest.get("chat_id") or chat_id)
        if not (source_url or file_id) or not chat_id:
            raise RuntimeError("Recovery requires the original PDF reference and Telegram chat ID.")
    if manifest:
        pages_per_run = manifest["pages_per_run"]
    work = Path("work"); work.mkdir(exist_ok=True)
    pdf_path = work / "input.pdf"
    download_source(file_id, source_url, pdf_path, token)
    with pdf_path.open("rb") as stream:
        document_hash = hashlib.file_digest(stream, "sha256").hexdigest()
    with fitz.open(pdf_path) as document:
        total_pages = len(document)
    if manifest and (manifest["total_pages"] != total_pages or manifest.get("source_sha256", document_hash) != document_hash):
        raise RuntimeError("The PDF differs from the one associated with these checkpoints.")
    if start_page >= total_pages or start_page % pages_per_run:
        raise RuntimeError("Invalid batch start for this source PDF.")
    end_page = min(total_pages, start_page + pages_per_run)
    batch_number = start_page // pages_per_run + 1
    total_batches = ceil(total_pages / pages_per_run)
    existing_batch = load_checkpoint(job_id, f"batch-{batch_number:04d}.json")
    # A checkpoint written by an older worker may claim verification while containing
    # duplicate/empty source IDs. Re-run the audit so IDs are deterministically repaired.
    if (
        existing_batch is None
        or existing_batch.get("verification_version") != 1
        or existing_batch.get("review_issues")
        or not checkpoint_has_unique_ids(existing_batch)
    ):
        data = audit_batch(pdf_path, start_page, end_page, existing_batch)
        save_checkpoint(job_id, f"batch-{batch_number:04d}.json", data)
    else:
        data = existing_batch
    if "source_sha256" not in manifest:
        manifest = {
            "total_pages": total_pages, "pages_per_run": pages_per_run,
            "total_batches": total_batches, "source_url": source_url, "file_id": file_id,
            "chat_id": chat_id, "source_sha256": document_hash,
        }
        save_checkpoint(job_id, "manifest.json", manifest)
    state = "checked; review needed" if data["review_issues"] else "verified"
    send_message(token, chat_id, f"SelectionBook progress: batch {batch_number}/{total_batches} {state} ({end_page}/{total_pages} pages checked).")

    if end_page < total_pages:
        dispatch_next_batch(file_id, chat_id, source_url, job_id, end_page)
        return

    # This is the final batch: assemble only completed checkpoint data, in source order.
    all_questions, book_data = [], None
    review = {}
    for index in range(1, total_batches + 1):
        checkpoint = load_checkpoint(job_id, f"batch-{index:04d}.json")
        if checkpoint is None:
            raise RuntimeError(f"Checkpoint batch {index}/{total_batches} is missing; the job can be retried safely.")
        if checkpoint.get("verification_version") != 1:
            raise ReviewRequired({(index - 1) * pages_per_run + 1: ["checkpoint batch requires source verification"]})
        review.update({int(page): reasons for page, reasons in checkpoint["review_issues"].items()})
        if book_data is None:
            book_data = checkpoint
        all_questions.extend(checkpoint["questions"])
    if review:
        raise ReviewRequired(review)
    data = book_data or data
    data["questions"] = sorted(all_questions, key=lambda q: (q["source_page"], q["source_position"]))
    identifiers = [q.get("source_id") for q in data.get("questions", [])]
    if not identifiers or len(identifiers) != len(set(identifiers)):
        raise ReviewRequired({start_page + 1: ["question source IDs are empty or duplicated; batch will be re-verified"]})
    send_message(token, chat_id, f"Verified {len(identifiers)} questions. Building the final Hindi and English files.")
    restore_visuals(data, work / "assembled-assets")
    (work / "questions.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    from app.render import EquationReview, render_all
    try:
        render_all(data, Path("output"))
    except EquationReview as error:
        raise ReviewRequired(error.issues) from error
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
    try:
        main()
    except ReviewRequired as error:
        print(json.dumps(error.issues, ensure_ascii=False), flush=True)
        retry_attempt = int(os.environ.get("RETRY_ATTEMPT", "0") or 0)
        file_id = sys.argv[1] if len(sys.argv) > 1 else ""
        chat_id = sys.argv[2] if len(sys.argv) > 2 else ""
        source_url = sys.argv[3] if len(sys.argv) > 3 else ""
        job_id = os.environ.get("JOB_ID", "").strip()
        start_page = max(0, int(os.environ.get("START_PAGE", "0") or 0))
        token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
        if not chat_id and os.getenv("RECOVERY_JOB_ID"):
            chat_id = (load_checkpoint(os.environ["RECOVERY_JOB_ID"], "manifest.json") or {}).get("chat_id", "")
        if retry_attempt < 3 and job_id and chat_id and token:
            try:
                send_message(token, chat_id, f"Validation issue on current batch. Retrying automatically ({retry_attempt + 1}/3).")
                dispatch_next_batch(file_id, chat_id, source_url, job_id, start_page, retry_attempt + 1)
                raise SystemExit(0)
            except SystemExit:
                raise
            except Exception as retry_error:
                print(f"Could not dispatch validation retry: {retry_error}", flush=True)
        pages = ", ".join(map(str, sorted(error.issues)[:40]))
        tail = " See the private GitHub Action log for the complete list." if len(error.issues) > 40 else ""
        send_message(token, chat_id,
                     f"SelectionBook needs review on source page(s) {pages}.{tail}")
        raise SystemExit(1)
    except Exception as error:
        # Preserve the already-saved batches and retry only the current page range.  A bounded
        # retry prevents a deterministic bad input from creating an endless Action loop.
        print(f"SelectionBook batch retry reason: {type(error).__name__}: {error}", flush=True)
        retry_attempt = int(os.environ.get("RETRY_ATTEMPT", "0") or 0)
        if retry_attempt < 3:
            file_id = sys.argv[1] if len(sys.argv) > 1 else ""
            chat_id = sys.argv[2] if len(sys.argv) > 2 else ""
            source_url = sys.argv[3] if len(sys.argv) > 3 else ""
            job_id = os.environ.get("JOB_ID", "").strip()
            start_page = max(0, int(os.environ.get("START_PAGE", "0") or 0))
            token = os.environ.get("TELEGRAM_BOT_TOKEN", "")
            if job_id and chat_id and token:
                try:
                    send_message(token, chat_id, f"Temporary batch issue. Retrying the current batch automatically ({retry_attempt + 1}/3).")
                    dispatch_next_batch(file_id, chat_id, source_url, job_id, start_page, retry_attempt + 1)
                    sys.exit(0)
                except Exception:
                    pass
        raise

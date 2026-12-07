"""Independent source-page checks for checkpoint acceptance."""
import re
from collections import Counter

import fitz


EXPLICIT = re.compile(r"^\s*(?:Q(?:uestion)?\.?\s*|प्रश्न\s*)(\d{1,5})(?=\s|[.)।:]|$)", re.I)
QUESTION = re.compile(r"^\s*(\d{1,5})\s*[.)।:]\s*(?=[^\s\d])")
OPTION = re.compile(r"(?<!\w)\(([A-Ha-h])\)|^\s*([A-Ha-h])(?:[.)]\s+|\s*$)", re.M)
FRONT_MATTER = re.compile(r"\b(?:contents|copyright|preface|index)\b|विषय\s*सूची|प्रस्तावना|सर्वाधिकार", re.I)


def source_inventory(document: fitz.Document, start: int, end: int) -> dict:
    inventory = {}
    for index in range(start, end):
        page = document[index]
        content = page.get_text()
        ocr_failed = False
        if (len(content.strip()) < 35 and not any(EXPLICIT.match(line) for line in content.splitlines())) or content.count("\ufffd") > 3:
            try:
                layer = page.get_textpage_ocr(language="hin+eng", dpi=200, full=True)
                content = page.get_text(textpage=layer)
            except (RuntimeError, ValueError):
                ocr_failed = True
        lines = content.splitlines()
        explicit = [(i, int(m[1])) for i, line in enumerate(lines) if (m := EXPLICIT.match(line))]
        plain = [(i, int(m[1])) for i, line in enumerate(lines) if (m := QUESTION.match(line))]
        markers = explicit or plain
        numbers, labels = [], []
        for index_in_page, (offset, number) in enumerate(markers):
            boundary = markers[index_in_page + 1][0] if index_in_page + 1 < len(markers) else len(lines)
            found = {(m[1] or m[2]).casefold() for m in OPTION.finditer("\n".join(lines[offset:boundary]))}
            if explicit or len(found) >= 2:
                numbers.append(number)
                labels.append(sorted(found))
        has_options = bool(OPTION.search(content))
        if not content.strip() and not ocr_failed:
            pixmap = page.get_pixmap(matrix=fitz.Matrix(.25, .25), colorspace=fitz.csGRAY, alpha=False)
            blank = bool(pixmap.samples) and min(pixmap.samples) >= 245
        else:
            blank = False
        inventory[index + 1] = {
            "numbers": numbers,
            "labels": labels,
            # Explicit Q./प्रश्न anchors are strict; plain OCR numeric anchors are soft evidence.
            "strict_numbers": bool(explicit),
            "ambiguous": ocr_failed or (bool(markers) and not numbers) or (not numbers and not blank and not (
                not has_options and FRONT_MATTER.search(content)
            )),
        }
    return inventory


def question_issues(inventory: dict, questions: list[dict]) -> dict:
    """Compare multisets, preserving duplicate printed numbers as separate source blocks."""
    grouped = {page: [] for page in inventory}
    issues = {}
    for question in questions:
        page = question.get("source_page")
        if type(page) is not int or page not in inventory:
            for source_page in inventory:
                issues.setdefault(source_page, []).append("question has an invalid source page")
        else:
            grouped[page].append(question)
    for page, expected in inventory.items():
        found = grouped[page]
        problems = issues.get(page, [])
        if expected["ambiguous"]:
            problems.append("source question boundaries need review")
        valid_numbers = [q["number"] for q in found if type(q.get("number")) is int]
        if expected.get("strict_numbers") and Counter(expected["numbers"]) != Counter(valid_numbers):
            missing = Counter(expected["numbers"]) - Counter(valid_numbers)
            extra = Counter(valid_numbers) - Counter(expected["numbers"])
            problems.append(f"question numbers differ (missing {dict(missing)}, extra {dict(extra)})")
        expected_options = {}
        for number, labels in zip(expected["numbers"], expected.get("labels", [])):
            expected_options.setdefault(number, []).append(set(labels))
        for q in found:
            options = q.get("options", [])
            labels = [str(o.get("label", "")).strip(" .()").casefold() for o in options]
            answer = str(q.get("answer_label", "")).strip(" .()").casefold()
            source_options = expected_options.get(q.get("number"), [])
            expected_labels = source_options.pop(0) if source_options else set()
            if len(expected_labels) >= 2 and not expected_labels.issubset(labels):
                problems.append(f"question {q.get('number')} is missing source options")
            explanations = [q.get(f"{lang}_explanation") for lang in ("hindi", "english")]
            picture_options = {str(v.get("option_label", "")).strip(" .()").casefold()
                               for v in q.get("visuals", []) if v.get("placement") == "option"}
            if (
                len(labels) < 2 or len(set(labels)) != len(labels) or not all(labels)
                or answer not in labels
                or not all(q.get(f"{lang}_question") and all(o.get(lang) or label in picture_options
                                                           for o, label in zip(options, labels))
                           for lang in ("hindi", "english"))
                or not all(any(ex.values()) if isinstance(ex, dict) else ex for ex in explanations)
            ):
                problems.append(f"question {q.get('number')} has incomplete question, options, answer or solution")
        if problems:
            issues[page] = list(dict.fromkeys(problems))
    return issues


def assign_source_ids(inventory: dict, questions: list[dict]) -> list[dict]:
    positions = {}
    used = {page: set() for page in inventory}
    next_position = {page: 0 for page in inventory}
    for page, expected in inventory.items():
        for position, number in enumerate(expected["numbers"], 1):
            positions.setdefault((page, number), []).append(position)
    for q in questions:
        page = q["source_page"]
        bucket = positions.get((page, q.get("number")), [])
        if bucket:
            position = bucket.pop(0)
            # OCR can map a fallback question onto a position that a later
            # numbered question also claims. Never reuse an occupied position.
            if position in used.setdefault(page, set()):
                position = max(next_position.get(page, 0), len(used[page])) + 1
                while position in used[page]:
                    position += 1
            next_position[page] = max(next_position.get(page, 0), position)
        else:
            # Ambiguous OCR pages still need deterministic IDs; preserve extraction order.
            position = max(next_position.get(page, 0), len(used.setdefault(page, set()))) + 1
            while position in used[page]:
                position += 1
            next_position[page] = position
        used.setdefault(page, set()).add(position)
        q["source_position"] = position
        q["source_id"] = f"{page}:{position}"
    return sorted(questions, key=lambda q: (q["source_page"], q["source_position"]))

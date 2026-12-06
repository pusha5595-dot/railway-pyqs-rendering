"""Keep ordinary symbols as Unicode and typeset structured formula spans."""
import base64
import json
import re
import subprocess
from io import BytesIO
from pathlib import Path
import fitz


SUPERSCRIPTS = str.maketrans("0123456789+-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁺⁻")
DELIMITED = re.compile(r"(?<!\\)\$([^$\n]+)(?<!\\)\$|\\\((.+?)\\\)|\\\[(.+?)\\\]")
COMMAND = re.compile(r"\\(?:[A-Za-z]+)")
BARE = re.compile(r"(?<![\w\\])(?:\\(?:sqrt|d?frac|tfrac|overline|underline|binom)|sqrt)(?![A-Za-z])|[√∛∜](?=\s*\()")
SYMBOLS = {"times": "×", "div": "÷", "le": "≤", "leq": "≤", "ge": "≥", "geq": "≥",
           "ne": "≠", "neq": "≠", "pm": "±", "pi": "π", "cdot": "·"}


def plain_math(value):
    value = re.sub(r"\^\{([+-]?\d+)\}|\^([+-]?\d+)(?!\d)",
                   lambda m: (m[1] or m[2]).translate(SUPERSCRIPTS), value)
    return COMMAND.sub(lambda m: SYMBOLS.get(m[0][1:], m[0]), value)


def take_group(text, start, opener, closer):
    depth = 0
    for index in range(start, len(text)):
        char = text[index]
        if char == opener:
            depth += 1
        elif char == closer:
            depth -= 1
            if depth == 0:
                return index + 1
    return None


def equation_at(text, match):
    start = match.end()
    token = match[0].lstrip("\\")
    unicode_index = {"√": "", "∛": "[3]", "∜": "[4]"}.get(token)
    if unicode_index is not None:
        token = "sqrt"
    cursor = start + len(text[start:]) - len(text[start:].lstrip())
    if token == "sqrt" and text[cursor:cursor + 1] == "[":
        cursor = take_group(text, cursor, "[", "]")
    count = 2 if token in {"frac", "dfrac", "tfrac", "binom"} else 1
    for _ in range(count):
        if cursor is None:
            return None
        while cursor < len(text) and text[cursor].isspace():
            cursor += 1
        opener = text[cursor:cursor + 1]
        if opener not in ("{", "("):
            return None
        cursor = take_group(text, cursor, opener, "}" if opener == "{" else ")")
    if cursor is None:
        return None
    formula = text[match.start():cursor]
    if token == "sqrt":
        if text[start:cursor].strip().startswith("("):
            radicand = text[start:cursor].strip()[1:-1]
            radicand = "".join(part.get("latex", part.get("text", "")) for part in math_parts(radicand))
            formula = r"\sqrt" + (unicode_index or "") + "{" + radicand + "}"
        else:
            formula = re.sub(r"^sqrt", r"\\sqrt", formula)
    return cursor, formula


def math_parts(text):
    if not text:
        return []
    parts, pos = [], 0
    for match in re.finditer(DELIMITED.pattern + "|" + BARE.pattern, text):
        if match.start() < pos:
            continue
        latex = next((value for value in match.groups() if value is not None), None)
        endpoint = match.end()
        if latex is None:
            result = equation_at(text, match)
            if result is None:
                continue
            endpoint, latex = result
        if match.start() > pos:
            parts.append({"text": plain_math(text[pos:match.start()])})
        simple_root = re.fullmatch(r"\\sqrt(?:\[([234])\])?\{\s*(\d+|[a-zA-Z])\s*\}", latex)
        if simple_root:
            parts.append({"text": {"3": "∛", "4": "∜"}.get(simple_root[1], "√") + simple_root[2]})
        elif re.fullmatch(r"[a-zA-Z0-9]+\^(?:\{[+-]?\d+\}|[+-]?\d+)", latex):
            parts.append({"text": plain_math(latex)})
        else:
            parts.append({"latex": latex})
        pos = endpoint
    if pos < len(text):
        parts.append({"text": plain_math(text[pos:])})
    return parts


def prepare_math(fields):
    formulas = {}
    issues = {}
    for page, parts in fields:
        for part in parts:
            if "latex" in part:
                formulas.setdefault(part["latex"], []).append((page, part))
            elif COMMAND.search(part["text"]) or any(fragment in part["text"] for fragment in ("^", "$$", "√(", "∛(", "∜(")):
                issues[page] = "unparsed equation markup"
    if formulas:
        output = subprocess.run(
            ["node", str(Path(__file__).with_name("math_assets.cjs"))],
            input=json.dumps(list(formulas)), encoding="utf-8", capture_output=True,
            check=True, timeout=300,
        )
        results = json.loads(output.stdout)
        for uses, result in zip(formulas.values(), results, strict=True):
            for page, part in uses:
                if "error" in result:
                    issues[page] = result["error"]
                else:
                    part["svg"] = result["svg"]
                    part["uri"] = "data:image/svg+xml;base64," + base64.b64encode(
                        result["svg"].encode()
                    ).decode()
    return issues


def add_word_math(paragraph, parts, cache):
    from docx.shared import Inches

    for part in parts:
        if "text" in part:
            paragraph.add_run(part["text"])
        else:
            latex = part["latex"]
            if latex not in cache:
                svg = part["svg"].encode()
                with fitz.open(stream=svg, filetype="svg") as document:
                    page = document[0]
                    height = page.rect.height / 72
                    scale = min(1, 5.6 * 72 / page.rect.width)
                    png = page.get_pixmap(matrix=fitz.Matrix(3, 3), alpha=True).tobytes("png")
                cache[latex] = (png, height * scale)
            png, height = cache[latex]
            picture = paragraph.add_run().add_picture(BytesIO(png), height=Inches(height))
            picture._inline.docPr.set("descr", latex)

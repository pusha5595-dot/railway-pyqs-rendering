"""Convert an isolated source figure to portable SVG and check it against the source."""
import math
import re
from io import BytesIO
from xml.etree import ElementTree as ET

import fitz
from PIL import Image, ImageChops, ImageStat


SVG = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG)
ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")


def figure_bounds(page, bbox):
    left, top, right, bottom = map(float, bbox)
    if not all(math.isfinite(n) and 0 <= n <= 1000 for n in (left, top, right, bottom)):
        raise ValueError("invalid diagram coordinates")
    rect = page.rect
    clip = fitz.Rect(rect.width * left / 1000, rect.height * top / 1000,
                     rect.width * right / 1000, rect.height * bottom / 1000)
    if clip.is_empty or min(clip.width, clip.height) < 4:
        raise ValueError("empty diagram crop")
    return clip


def isolated_svg(document, page_index, clip):
    with fitz.open() as isolated:
        isolated.insert_pdf(document, from_page=page_index, to_page=page_index, links=False, annots=False)
        page = isolated[0]
        if page.rotation:
            page.remove_rotation()
        page.clip_to_rect(clip)
        origin = page.cropbox_position
        page.set_cropbox(fitz.Rect(clip.x0 + origin.x, clip.y0 + origin.y,
                                  clip.x1 + origin.x, clip.y1 + origin.y))
        return page.get_svg_image(text_as_path=True)


def normalize_svg(markup: str) -> str:
    markup = re.sub(r"^\s*```(?:svg|xml)?\s*|\s*```\s*$", "", markup.strip(), flags=re.I)
    if "<!" in markup:
        raise ValueError("SVG declarations are unsupported")
    root = ET.fromstring(markup)
    if root.tag not in ("svg", f"{{{SVG}}}svg"):
        raise ValueError("invalid SVG root")
    allowed = {"svg", "g", "defs", "symbol", "use", "clipPath", "mask", "path", "rect", "circle",
               "ellipse", "line", "polyline", "polygon", "text", "tspan", "title", "desc", "image",
               "linearGradient", "radialGradient", "stop", "pattern"}
    for node in root.iter():
        tag = node.tag.rsplit("}", 1)[-1]
        if tag not in allowed:
            raise ValueError(f"unsupported SVG element {tag}")
        for key, value in node.attrib.items():
            local = key.rsplit("}", 1)[-1].lower()
            if local.startswith("on") or local == "base" or (
                local in {"src", "href"} and not value.startswith("#")
            ) or (local in {"src", "href"} and not (
                value.startswith("#") or value.startswith("data:image/")
            )) or any(not re.fullmatch(r"#[\w.:-]+", ref.strip("'\" "))
                     for ref in re.findall(r"url\s*\(([^)]*)\)", value, re.I)):
                raise ValueError("SVG references external content")
    box = [float(v) for v in re.split(r"[\s,]+", root.get("viewBox", "").strip()) if v]
    if len(box) != 4:
        sizes = [re.fullmatch(r"(\d+(?:\.\d+)?)(?:px|pt)?", root.get(k, "")) for k in ("width", "height")]
        if not all(sizes):
            raise ValueError("SVG has no defined dimensions")
        box = [0, 0, *(float(m[1]) for m in sizes)]
    if not all(map(math.isfinite, box)) or min(box[2:]) <= 0:
        raise ValueError("invalid SVG dimensions")
    root.set("viewBox", " ".join(map(str, box)))
    root.set("preserveAspectRatio", "xMidYMid meet")
    width, height = box[2:]
    factor = min(1, 1600 / max(width, height))
    root.set("width", str(width * factor))
    root.set("height", str(height * factor))
    if root.tag == "svg":
        root.set("xmlns", SVG)
    return ET.tostring(root, encoding="unicode")


def verify_figure(reference_png, svg):
    expected = Image.open(BytesIO(reference_png)).convert("RGB")
    with fitz.open(stream=svg.encode(), filetype="svg") as document:
        pixmap = document[0].get_pixmap(alpha=False)
        actual = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
    ratio = (actual.width / actual.height) / (expected.width / expected.height)
    if not 0.95 <= ratio <= 1.05:
        raise ValueError("diagram aspect ratio differs from the source")
    expected.thumbnail((400, 400))
    actual = actual.resize(expected.size)
    diff = ImageChops.difference(expected.convert("L"), actual.convert("L"))
    ink = ImageChops.darker(expected.convert("L"), actual.convert("L"))
    ink_amount = 255 - ImageStat.Stat(ink).mean[0]
    if ink_amount < 1 or ImageStat.Stat(diff).mean[0] > ink_amount * .23:
        raise ValueError("rendered SVG differs from source figure")

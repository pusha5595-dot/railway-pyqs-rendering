import os
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

import fitz

from app.coverage import assign_source_ids, question_issues, source_inventory
from app.figures import isolated_svg, normalize_svg, verify_figure
from app.math_render import math_parts, prepare_math
from app.render import build_chapters, localized_questions, render_all, render_docx


def question(number):
    return {
        "number": number,
        "source_page": 1,
        "english_question": r"Compare √49 and $\sqrt[3]{1+\sqrt{x}}$.",
        "hindi_question": r"√49 और $\sqrt[3]{1+\sqrt{x}}$ की तुलना करें।",
        "options": [{"label": label, "english": text, "hindi": text}
                    for label, text in [("A", "7"), ("B", r"$\frac{5}{9}$")]],
        "answer_label": "A",
        "english_explanation": {"correct_option_reason": "Start with x² and √49."},
        "hindi_explanation": {"correct_option_reason": "पहले x² और √49 देखें।"},
    }


class VerifiedRenderingTests(unittest.TestCase):
    def test_missing_questions_and_options_are_detected(self):
        with fitz.open() as document:
            page = document.new_page()
            page.insert_text((20, 30), "Q.20\nA\n7\nB\n8\nQ.20\nA\n6\nB\n5")
            inventory = source_inventory(document, 0, 1)
        self.assertEqual(inventory[1]["numbers"], [20, 20])
        one, two = question(20), question(20)
        self.assertIn("missing", question_issues(inventory, [one])[1][0])
        self.assertEqual(question_issues(inventory, [one, two]), {})
        self.assertEqual([q["source_id"] for q in assign_source_ids(inventory, [one, two])],
                         ["1:1", "1:2"])
        two["options"][1]["label"] = "C"
        self.assertIn("missing source options", " ".join(question_issues(inventory, [one, two])[1]))

    def test_vector_diagram_preserves_shape_and_excludes_nearby_content(self):
        with fitz.open() as document:
            page = document.new_page(width=200, height=200)
            page.draw_circle((100, 100), 25, color=(1, 0, 0), width=2)
            page.draw_rect(fitz.Rect(5, 5, 25, 25), color=(0, 0, 1))
            clip = fitz.Rect(60, 60, 140, 140)
            source = page.get_pixmap(matrix=fitz.Matrix(2, 2), clip=clip).tobytes("png")
            svg = normalize_svg(isolated_svg(document, 0, clip))
        verify_figure(source, svg)
        self.assertNotIn("#0000ff", svg.lower())
        self.assertIn("#ff0000", svg.lower())
        wrong = svg.replace('height="80.0"', 'height="65.0"')
        with self.assertRaisesRegex(ValueError, "aspect ratio"):
            verify_figure(source, wrong)

    def test_word_keeps_simple_unicode_and_embeds_complex_equations(self):
        parts = math_parts(r"x^2, \sqrt{49}, $\sqrt[3]{1+\sqrt{x}}$, and $\frac{5}{9}$")
        self.assertEqual([p["text"] for p in parts if "text" in p][:2], ["x², ", "√49"])
        self.assertEqual(sum("latex" in p for p in parts), 2)
        self.assertEqual(prepare_math([(1, parts)]), {})
        self.assertTrue(all("svg" in p for p in parts if "latex" in p))
        malformed = math_parts(r"$\sqrt{1+$")
        self.assertIn(22, prepare_math([(22, malformed)]))
        with tempfile.TemporaryDirectory() as folder:
            destination = Path(folder) / "verified-hindi.docx"
            data = {"subject_english": "Mathematics", "questions": [question(20)]}
            questions = list(localized_questions(data, "hindi"))
            item = questions[0]
            fields = [item, *item["options"], *item["solution_sections"]]
            self.assertEqual(prepare_math([(1, f["parts"]) for f in fields]), {})
            render_docx(questions, "hindi", destination, "गणित", build_chapters(questions))
            with ZipFile(destination) as archive:
                body = archive.read("word/document.xml").decode("utf-8")
                self.assertIn("√49", body)
                self.assertEqual(sum(name.startswith("word/media/") for name in archive.namelist()), 2)

    @unittest.skipUnless(os.getenv("SELECTIONBOOK_VERIFY_PDF"), "requires Linux PDF renderer")
    def test_full_renderer_produces_both_editions(self):
        data = {"subject_english": "Mathematics", "subject_hindi": "गणित", "questions": [question(20)]}
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder)
            render_all(data, output)
            self.assertEqual(len(list(output.iterdir())), 4)
            for pdf in output.glob("*.pdf"):
                with fitz.open(pdf) as document:
                    self.assertTrue(any("√49" in page.get_text() for page in document))
                    self.assertTrue(document[-1].get_pixmap().width)


if __name__ == "__main__":
    unittest.main()

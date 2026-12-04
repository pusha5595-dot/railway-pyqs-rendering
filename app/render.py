from pathlib import Path
import cairosvg
from docx import Document
from docx.shared import Inches, Pt
from jinja2 import Environment, FileSystemLoader
from weasyprint import HTML
ROOT=Path(__file__).parent

def questions(data,language):
    for q in data["questions"]:
        yield {"number":q["number"],"question":q[f"{language}_question"],"options":[{"label":o["label"],"text":o[language]} for o in q["options"]],"answer_label":q["answer_label"],"explanation":q[f"{language}_explanation"],"visual_assets":q.get("visual_assets",[])}
def render_pdf(items,language,destination):
    html=Environment(loader=FileSystemLoader(ROOT/"templates")).get_template("question_book.html").render(questions=items,language=language.upper())
    HTML(string=html,base_url=str(Path.cwd())).write_pdf(destination)
def render_docx(items,language,destination):
    doc=Document(); section=doc.sections[0]; section.top_margin=Inches(.45); section.bottom_margin=Inches(.45)
    doc.styles["Normal"].font.name="Noto Sans Devanagari" if language=="hindi" else "Noto Sans"; doc.styles["Normal"].font.size=Pt(10)
    doc.add_heading(f"RRB NTPC PYQs — {language.title()}",0)
    for q in items:
        doc.add_heading(f"{q['number']}. {q['question']}",2)
        for visual in q["visual_assets"]:
            svg=Path(visual); png=svg.with_suffix(".docx.png"); cairosvg.svg2png(url=str(svg),write_to=str(png),output_width=1400); doc.add_picture(str(png),width=Inches(5.8))
        table=doc.add_table(rows=0,cols=2); table.style="Light Shading Accent 1"
        for option in q["options"]:
            cells=table.add_row().cells; cells[0].text=option["label"]; cells[1].text=option["text"]
        doc.add_paragraph(f"Answer: {q['answer_label']}",style="Heading 3"); doc.add_paragraph(q["explanation"])
    doc.save(destination)
def render_all(data,output):
    output.mkdir(parents=True,exist_ok=True)
    for language in ("english","hindi"):
        items=list(questions(data,language)); render_pdf(items,language,output/f"rrb-pyqs-{language}.pdf"); render_docx(items,language,output/f"rrb-pyqs-{language}.docx")

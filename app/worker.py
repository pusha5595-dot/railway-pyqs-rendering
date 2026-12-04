import json, os, re, sys
from pathlib import Path
from xml.etree import ElementTree
import fitz, httpx
from google import genai
from google.genai import types

PROMPT = '''Extract all multiple-choice questions from this PDF. Return JSON only. Preserve English and Hindi separately. Include question number, English/Hindi question, options (label/English/Hindi), answer_label, English/Hindi explanation, and visuals. A visual is {page: 1-based page number, bbox: [left,top,right,bottom]}; bbox coordinates are normalized 0..1000. Never mention the input filename, URL, source, or attribution.'''
SCHEMA = {"type":"object","properties":{"questions":{"type":"array","items":{"type":"object","properties":{"number":{"type":"integer"},"english_question":{"type":"string"},"hindi_question":{"type":"string"},"options":{"type":"array","items":{"type":"object","properties":{"label":{"type":"string"},"english":{"type":"string"},"hindi":{"type":"string"}},"required":["label","english","hindi"]}},"answer_label":{"type":"string"},"english_explanation":{"type":"string"},"hindi_explanation":{"type":"string"},"visuals":{"type":"array","items":{"type":"object","properties":{"page":{"type":"integer"},"bbox":{"type":"array","items":{"type":"number"},"minItems":4,"maxItems":4}},"required":["page","bbox"]}}},"required":["number","english_question","hindi_question","options","answer_label","english_explanation","hindi_explanation","visuals"]}}},"required":["questions"]}
SVG_PROMPT = '''Redraw this exam diagram as a precise standalone SVG. Keep labels, lines, arrows, axes, numbers, tables and geometry. Return SVG markup only; no Markdown, external link, script, source filename, URL, watermark or attribution.'''

def keys(): return [os.environ[f"GEMINI_API_KEY_{i}"] for i in range(1,5) if os.getenv(f"GEMINI_API_KEY_{i}")]
def models(client):
    found=[]
    for model in client.models.list():
        actions=getattr(model,"supported_actions",[]) or getattr(model,"supported_generation_methods",[]) or []
        if "generateContent" in actions: found.append(model.name.removeprefix("models/"))
    return sorted(set(found), key=lambda n:("gemini" not in n.lower(), "flash" not in n.lower(), n))
def score(q): return sum(bool(q.get(x,"" ).strip()) for x in ("english_question","hindi_question","english_explanation","hindi_explanation"))+len(q.get("options",[]))

def extract(pdf):
    candidates=[]; last=None
    for key in keys():
        client=genai.Client(api_key=key)
        try: uploaded=client.files.upload(file=str(pdf)); available=models(client)
        except Exception as e: last=e; continue
        for model in available:
            try:
                response=client.models.generate_content(model=model,contents=[uploaded,PROMPT],config=types.GenerateContentConfig(response_mime_type="application/json",response_json_schema=SCHEMA,temperature=0))
                data=json.loads(response.text)
                if isinstance(data.get("questions"),list): candidates.append(data)
            except Exception as e: last=e
    if not candidates: raise RuntimeError(f"All Gemini models/keys failed: {last}")
    merged={}
    for data in candidates:
        for q in data["questions"]:
            if isinstance(q.get("number"),int) and (q["number"] not in merged or score(q)>score(merged[q["number"]])): merged[q["number"]]=q
    return {"questions":[merged[n] for n in sorted(merged)]}

def safe_svg(text):
    value=re.sub(r"^```(?:svg|xml)?\\s*|\\s*```$","",text.strip(),flags=re.I)
    if not value.startswith("<svg") or re.search(r"<(?:script|foreignObject)\\b|(?:href|src)=[\"'](?:https?:|//)",value,re.I): raise ValueError("Unsafe SVG")
    ElementTree.fromstring(value); return value

def redraw(pdf,data,assets):
    assets.mkdir(parents=True,exist_ok=True); source=fitz.open(pdf)
    for q in data["questions"]:
        q["visual_assets"]=[]
        for i,v in enumerate(q["visuals"]):
            if not 0 <= v["page"]-1 < len(source): continue
            page=source[v["page"]-1]; l,t,r,b=v["bbox"]; rect=page.rect; clip=fitz.Rect(rect.width*l/1000,rect.height*t/1000,rect.width*r/1000,rect.height*b/1000)
            if clip.is_empty: continue
            reference=assets/f"q{q['number']}-{i}-reference.png"; page.get_pixmap(matrix=fitz.Matrix(2,2),clip=clip,alpha=False).save(reference)
            output=assets/f"q{q['number']}-{i}.svg"; done=False
            for key in keys():
                client=genai.Client(api_key=key)
                for model in models(client):
                    try:
                        image=types.Part.from_bytes(data=reference.read_bytes(),mime_type="image/png")
                        output.write_text(safe_svg(client.models.generate_content(model=model,contents=[SVG_PROMPT,image]).text),encoding="utf-8")
                        q["visual_assets"].append(str(output)); done=True; break
                    except Exception: pass
                if done: break
            reference.unlink(missing_ok=True)
            if not done: raise RuntimeError(f"SVG redraw failed for question {q['number']}")

def main():
    file_id,chat_id=sys.argv[1:3]; token=os.environ["TELEGRAM_BOT_TOKEN"]; work=Path("work"); work.mkdir(exist_ok=True)
    meta=httpx.get(f"https://api.telegram.org/bot{token}/getFile?file_id={file_id}").json()["result"]
    pdf=work/"input.pdf"; pdf.write_bytes(httpx.get(f"https://api.telegram.org/file/bot{token}/{meta['file_path']}").content)
    data=extract(pdf); redraw(pdf,data,work/"assets"); Path("work/questions.json").write_text(json.dumps(data,ensure_ascii=False),encoding="utf-8")
    from app.render import render_all
    render_all(data,Path("output"))
    for result in Path("output").glob("*"):
        with open(result,"rb") as f: httpx.post(f"https://api.telegram.org/bot{token}/sendDocument",data={"chat_id":chat_id},files={"document":f},timeout=120).raise_for_status()
if __name__=="__main__": main()

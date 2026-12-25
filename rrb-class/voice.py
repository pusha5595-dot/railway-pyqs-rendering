import os, json, time, hashlib, base64, wave, sys
from pathlib import Path
from urllib import request,error
from concurrent.futures import ThreadPoolExecutor

CACHE=Path("voice-cache")
MODEL="gemini-3.8-flash-tts"
STYLE="Warm Indian male Hindi science teacher. Natural conversational Hindi, explain clearly to adults at 138 words per minute. Speak only the supplied text, completing every word."
def body(text):
    return dict(model=MODEL,input=[dict(type="user_input",content=[dict(type="text",text=text,annotations=[dict(type="speech_metadata",style=STYLE)])])],response_format=dict(type="audio"),generation_config=dict(speech_config=[dict(voice="Puck")]))
def scenes():
    return [json.dumps(body(t.strip()),ensure_ascii=False,sort_keys=True).encode() for t in Path("script.txt").read_text().splitlines() if t.strip()]
def file(data):
    return CACHE/(hashlib.sha256(data).hexdigest()+".wav")
def duration(p):
    with wave.open(str(p)) as w:
        if (w.getframerate(),w.getnchannels(),w.getsampwidth())!=(24000,1,2):raise ValueError("unexpected audio format")
        n=w.getnframes()
        if not 24000<n<24000*90 or len(w.readframes(n))!=n*2:raise ValueError("incomplete audio")
        return n/24000
def fetch(data,key):
    req=request.Request("https://generativelanguage.googleapis.com/v1beta/interactions",data=data,headers={"x-goog-api-key":key,"Content-Type":"application/json"})
    for attempt in range(3):
        try:
            with request.urlopen(req,timeout=150) as resp: result=json.load(resp)
            break
        except error.HTTPError as e:
            if e.code not in (500,502,503,504) or attempt==2: raise RuntimeError("HTTP "+str(e.code)) from None
        except (TimeoutError,error.URLError):
            if attempt==2: raise RuntimeError("network unavailable") from None
        time.sleep(3*2**attempt)
    clips=[c["data"] for step in result.get("steps",[]) if step.get("type")=="model_output" for c in step.get("content",[]) if c.get("type")=="audio" and c.get("data")]
    if not clips:raise RuntimeError("empty TTS response")
    return base64.b64decode(clips[-1],validate=True)
def main():
    CACHE.mkdir(exist_ok=True)
    keys={}
    for i in range(1,11):
        k=os.getenv(f"GEMINI_API_KEY_{i}","").strip()
        if k and k not in keys.values():keys[i]=k
    tasks=list(dict.fromkeys(scenes()))
    pending=[]
    for i,data in enumerate(tasks):
        try:duration(file(data))
        except (OSError,EOFError,wave.Error,ValueError):pending.append((i,data))
    print("Distinct configured slots",list(keys),"cache hits",len(tasks)-len(pending),"pending",len(pending),flush=True)
    if pending and not keys:sys.exit("Missing Gemini secrets")
    lanes={n:[] for n in keys}
    for i,data in pending:lanes[list(keys)[i%len(keys)]].append((i,data))
    def run(n):
        for i,data in lanes[n]:
            tmp=file(data).with_suffix(".tmp")
            try:
                tmp.write_bytes(fetch(data,keys[n]))
                sec=duration(tmp)
                tmp.replace(file(data))
                print("slot",n,"scene",i+1,round(sec,2),"sec",flush=True)
            except Exception as e:
                tmp.unlink(missing_ok=True)
                print("slot",n,"stopped",str(e) if type(e)==RuntimeError else type(e).__name__,flush=True)
                return False
        return True
    with ThreadPoolExecutor(max_workers=3) as pool:
        ok=list(pool.map(run,lanes))
    if not all(ok):sys.exit("Incomplete narration. Correct failed slot or wait for quota before rerunning.")
if __name__=="__main__":main()

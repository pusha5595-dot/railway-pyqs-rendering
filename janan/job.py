import sys,json,time,shutil
from pathlib import Path
sys.path.insert(0,'../rrb-class')
import voice
opener=voice.request.urlopen
def diagnosed(*a,**kw):
 try:return opener(*a,**kw)
 except voice.error.HTTPError as e:
  if e.code==429:
   import re
   m=e.read(16000).decode('utf8','ignore').lower()
   raise RuntimeError('429 '+','.join(set(re.findall(r'per.?day|per.?minute|per.?hour|retry in [0-9.]+s',m)))) from None
  raise
voice.request.urlopen=diagnosed
J=json.loads(Path('chapter.json').read_text())
def cues():
 return [json.dumps((dict(voice.body(t),model="gemini-3.8-flash-lite-tts") if i in (72,79,80,82) else voice.body(t)),ensure_ascii=False,sort_keys=True).encode() for i,t in enumerate(J['lines'])]
voice.scenes=cues
original=voice.fetch
last={}
def paced(data,key):
 time.sleep(max(0,last.get(key,0)+38-time.monotonic()))
 last[key]=time.monotonic()
 return original(data,key)
voice.fetch=paced
if __name__=='__main__':
 assert len(cues())==83
 try:voice.main()
 finally:
  dest=Path('clips');dest.mkdir(exist_ok=True)
  for i,data in enumerate(cues()):
   f=voice.file(data)
   if f.exists():shutil.copyfile(f,dest/('%02d.wav'%i))

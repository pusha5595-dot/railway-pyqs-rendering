import sys,json,time,shutil
from pathlib import Path
sys.path.insert(0,'../rrb-class')
import voice
J=json.loads(Path('chapter.json').read_text())
def cues():
 return [json.dumps(voice.body(t),ensure_ascii=False,sort_keys=True).encode() for t in J['lines']]
voice.scenes=cues
original=voice.fetch
last={}
def paced(data,key):
 time.sleep(max(0,last.get(key,0)+21-time.monotonic()))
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

"""Run from this directory. Nothing sends text to Gemini unless voice is explicitly enabled."""
import os, sys, json, shutil, wave, subprocess as sp, hashlib, base64, time
from pathlib import Path
from urllib import request, error
from art import frame, SECTIONS
def raster(*a,**kw):
    from paint import raster as draw
    return draw(*a,**kw)

OUT=Path('out'); CACHE=Path('voice-cache')
MODEL='gemini-3.8-flash-lite-tts'
STYLE='Warm Indian Hindi science teacher. Clear energetic classroom revision. About 138 Hindi words per minute. Brief natural pauses between paragraphs. Speak only the text.'
def load():
    rows=[]
    for part in Path('lesson.txt').read_text(encoding='utf-8').strip().split('\n\n'):
        head,*lines=part.splitlines()
        n,art,title=head.removeprefix('# ').split('|')
        beats=[s.split('|',1) for s in lines]
        if int(n)!=len(rows)+1 or len(beats)!=4 or any(len(b)!=2 or not all(b) for b in beats):
            raise ValueError('Bad lesson block '+n)
        rows.append((int(n),art,title,beats))
    if len(rows)!=30:raise ValueError('Expected 30 scenes')
    return rows
rows=load()
def config():
    r=json.loads(Path('request.json').read_text())
    mode=r['mode']; index=r.get('scene',1)
    if type(index)!=int or not 1<=index<=30: raise ValueError('Invalid scene')
    if mode not in ('preview','proof','pilot','full','silent','dub'):raise ValueError('Unknown mode')
    if mode in ('full','pilot','dub') and r.get('allow_gemini') is not True:raise ValueError('Narration needs explicit permission')
    if mode=='dub' and r.get('aman'):
        return mode,[(i+1,'long',1,[('Speech',s)]) for i,s in enumerate(r['aman'])]
    if mode=='preview': ids=[1,3,15,19,26,30]
    elif mode=='pilot':ids=[index]
    else: ids=list(range(1,31))
    if mode=='dub' and r.get('long_form_start'):
        first=r['long_form_start']
        if type(first)!=int or not 1<=first<=30:raise ValueError('Bad opening scene')
        group=[]
        for j in range(first-1,30,4):
            span=rows[j:j+4]
            speech='\n\n<long pause>\n\n'.join(script(t) for t in span)
            group.append((j+1,'long',len(span),[('Part',speech)]))
        return mode,group
    return mode,[rows[i-1] for i in ids]
def model_for(row):
    return 'gemini-3.8-flash-tts' if row[1]=='long' else MODEL
def script(row):return '\n\n'.join(b[1] for b in row[3])
SPEAKER='Puck' if json.loads(Path('request.json').read_text()).get('aman') else 'Kore'
def voicepath(row):
    key=hashlib.sha256((model_for(row)+'|'+SPEAKER+'|'+STYLE+'|'+script(row)).encode()).hexdigest()
    return CACHE/(key+'.wav')
def seconds(path,count=1):
    with wave.open(str(path),'rb') as w:
        duration=w.getnframes()/w.getframerate()
        if not (32*count<duration<94*count) or w.getnchannels() not in [1,2] or w.getsampwidth()!=2:
            raise ValueError('Check voice duration or WAV format before rendering')
        return duration
def narrate(selected,keep_partial=False):
    key=os.environ.get('GEMINI_API_KEY','')
    CACHE.mkdir(exist_ok=True)
    for row in selected:
        count=row[2] if row[1]=="long" else 1
        f=voicepath(row)
        if f.exists():
            seconds(f,count);print('Reused voice',row[0]);continue
        if not key:raise RuntimeError('GEMINI_API_KEY_1 missing. No API call made.')
        body={'model':model_for(row),'input':[{'type':'user_input','content':[{'type':'text','text':script(row),'annotations':[{'type':'speech_metadata','style':STYLE}]}]}],
              'response_format':{'type':'audio'},'generation_config':{'speech_config':[{'voice':SPEAKER}]}}
        req=request.Request('https://generativelanguage.googleapis.com/v1beta/interactions',
            data=json.dumps(body,ensure_ascii=False).encode(),headers={'x-goog-api-key':key,'Content-Type':'application/json'})
        try:
            with request.urlopen(req,timeout=240) as res:payload=json.load(res)
        except error.HTTPError as exc:
            # Expose only the rate-limit classification and numeric retry hint.
            import re
            msg=exc.read(16384).decode('utf-8','ignore').lower()
            granularity='day' if re.search('per.?day|daily|rpd|tokensperday',msg) else 'minute' if re.search('per.?minute|rpm|tpm',msg) else 'unknown'
            wait=re.search(r'(?:retry in |retrydelay.{0,8})([0-9.]+)s',msg)
            print('TTS HTTP',exc.code,'scene',row[0],'window',granularity,'retry seconds',wait.group(1) if wait else 'unspecified',flush=True)
            if keep_partial and any(voicepath(r).exists() for r in selected):return
            raise SystemExit('Voice request stopped') from None
        chunks=[c['data'] for step in payload.get('steps',[]) if step.get('type')=='model_output'
                for c in step.get('content',[]) if c.get('type')=='audio' and c.get('data')]
        if not chunks:raise ValueError('No voice received for '+str(row[0]))
        tmp=f.with_suffix('.partial');tmp.write_bytes(base64.b64decode(chunks[-1],validate=True))
        print('Narrated',row[0],round(seconds(tmp,count),1),'s',flush=True);tmp.replace(f)
        if row!=selected[-1]:time.sleep(8)
def cuts(row):
    # Approximate phrase times. The definitive cut boundaries are the one-minute scene boundaries.
    weights=[len(t.split()) for h,t in row[3]]
    return [sum(weights[:n])/sum(weights) for n in range(5)]
def clock(seconds):
    m=round(seconds*1000)
    return f'{m//3600000:02}:{m//60000%60:02}:{m//1000%60:02},{m%1000:03}'
def captions(selected):
    cues=[]
    for j,row in enumerate(selected):
        c=cuts(row)
        for i,(_,line) in enumerate(row[3]):
            words=line.split()
            units=[words[z:z+9] for z in range(0,len(words),9)]
            if len(units)>1 and len(units[-1])<=3:units[-2:]=[units[-2]+units[-1]]
            count=0
            def pos(k):return clock(60*(j+c[i]+(c[i+1]-c[i])*k/len(words)))
            for part in units:
                cues.append(f'{len(cues)+1}\n{pos(count)} --> {pos(count+len(part))}\n'+' '.join(part)+'\n')
                count+=len(part)
    (OUT/'Hindi-draft.srt').write_text('\n'.join(cues))
    (OUT/'Chapters.txt').write_text('\n'.join(f'{j:02d}:00 {SECTIONS.get(row[0],row[2])}' for j,row in enumerate(selected) if row[0] in SECTIONS or len(selected)==1)+'\n')
def proofs(full=False):
    folder=OUT/'frames';folder.mkdir(exist_ok=True)
    for row in rows:
        for i in (range(4) if full else [3]):
            svg=frame(row,4*i+1,i,.75)
            raster(svg,1280,folder/f'{row[0]:02d}-{i+1}.png')
    (OUT/'Lesson.txt').write_text(Path('lesson.txt').read_text())
    raster(frame(rows[-1],57,3,1),1920,OUT/'Mind-map.png')
def run(*args): sp.run([str(v) for v in args],check=True)
def render(mode,selected):
    if OUT.exists():shutil.rmtree(OUT)
    OUT.mkdir()
    if mode=='dub':
        # Export lossless narration for parallel assembly with an existing visual render.
        timing={}
        for row in selected:
            src=voicepath(row)
            if not src.is_file(): continue
            timing[row[0]]=seconds(src,row[2] if row[1]=="long" else 1)
            if shutil.which('ffmpeg'):
                run('ffmpeg','-v','error','-y','-i',src,'-c:a','flac',OUT/f'{row[0]:02d}.flac')
            else:
                shutil.copyfile(src,OUT/f'{row[0]:02d}.wav')
        (OUT/'duration.json').write_text(json.dumps(timing))
        if len(timing)==len(selected):
            if selected[0][1]!='long':captions(selected)
        else:print('::warning::Partial dubbing export',len(timing),'of',len(selected))
        return
    proofs(mode=='proof')
    if mode=='proof':return
    preview=mode=='preview'; voiced=mode in ('pilot','full','dub')
    width=1280 if preview else 1920
    fps=24 if preview else 12; length=6 if preview else 60
    if voiced:
        for row in selected:
            if not .78<=seconds(voicepath(row))/59.82<=1.27:
                raise ValueError(f'Voice pace out of range in scene {row[0]}. Edit pace or script before final export.')
    if not preview: captions(selected)
    movie=OUT/('Life-Processes-'+mode+'.mp4')
    # Encode in sequence to avoid keeping tens of thousands of bitmaps.
    args=['ffmpeg','-hide_banner','-loglevel','error','-y','-f','rawvideo','-pixel_format','bgra',
          '-video_size',f'{width}x{width*9//16}','-framerate',str(fps),'-i','pipe:0']
    if voiced:
        wavs=[]
        for row in selected:
            f=voicepath(row);speed=seconds(f)/59.82
            w=Path(f'clip-{row[0]:02}.wav');wavs.append(w)
            run('ffmpeg','-v','error','-y','-i',f,'-af',f'atempo={speed:.7f},loudnorm=I=-16:TP=-1.5:LRA=10,apad,atrim=duration=60','-ac','1','-ar','48000',w)
        Path('clips.txt').write_text(''.join(f"file '{f.name}'\n" for f in wavs))
        args+=['-f','concat','-safe','1','-i','clips.txt','-c:a','aac','-b:a','160k']
    args+=['-vf','fps=24','-c:v','libx264','-preset','veryfast','-crf','19','-pix_fmt','yuv420p','-movflags','+faststart',str(movie)]
    with sp.Popen(args,stdin=sp.PIPE) as ff:
        try:
            for row in selected:
                boundaries=[0,.25,.5,.75,1] if preview else cuts(row)
                print('Rendering',row[0],flush=True)
                for f in range(fps*length):
                    v=f/(fps*length);i=max(k for k in range(4) if boundaries[k]<=v)
                    p=(v-boundaries[i])/(boundaries[i+1]-boundaries[i])
                    ff.stdin.write(raster(frame(row,f/fps,i,p),width))
        finally:ff.stdin.close()
    if ff.returncode:raise RuntimeError('Encoding failed')
    if voiced:
        for w in wavs:w.unlink()
        Path('clips.txt').unlink()
    info=json.loads(sp.check_output(['ffprobe','-v','error','-print_format','json','-show_streams','-show_format',movie]))
    vi=next(t for t in info['streams'] if t['codec_type']=='video')
    audio=[t for t in info['streams'] if t['codec_type']=='audio']
    if bool(audio)!=voiced or vi['width']!=width or int(vi['nb_frames'])!=24*length*len(selected) or abs(float(info['format']['duration'])-length*len(selected))>.15:
        raise ValueError('Movie verification failed')
    (OUT/'verification.json').write_text(json.dumps(info,indent=2))
    print('Verified',movie,'duration',info['format']['duration'],'audio',bool(audio))
if __name__=='__main__':
    mode,selected=config()
    if len(sys.argv)!=2:raise SystemExit('Expected plan, voice or render')
    if sys.argv[1]=='plan':
        for r in rows:
            for i in range(4):
                svg=frame(r,i+1,i,.5)
                if mode=='dub':
                    from xml.etree.ElementTree import fromstring
                    fromstring(svg)
                else:raster(svg,320)
        tts='yes' if mode in ['pilot','full','dub'] else 'no'
        print(mode,len(selected),'scenes. 120 artwork states validated. Gemini:',tts)
        if os.environ.get('GITHUB_OUTPUT'):
            with open(os.environ['GITHUB_OUTPUT'],'a') as f:print(f'mode={mode}\ntts={tts}',file=f)
    elif sys.argv[1]=='voice' and mode in ['pilot','full','dub']:narrate(selected,mode=='dub')
    elif sys.argv[1]=='render':render(mode,selected)
    else:raise SystemExit('Unsupported action for this mode')

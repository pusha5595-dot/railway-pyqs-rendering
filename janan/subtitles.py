from film import lines,Path,captions,wave
import os
def stamp(ms):
 sec,r=divmod(ms,1000)
 return '%02d:%02d:%02d,%03d'%(sec//3600,(sec//60)%60,sec%60,r)
def write():
 start=0;index=0
 with open('out/Aman-RRB-Hindi.srt','w') as f:
  for i,line in enumerate(lines):
   raw=Path('segments/%02d.pcm'%i).read_bytes()
   pad=18 if i<80 and i%4==2 else 24 if i==82 else 2
   voice=raw[:-8000*pad]
   sub=captions(line,voice)
   old=sub(0);a=0
   for j in range(1200,len(voice)+1200,1200):
    cut=min(j,len(voice));s=sub(cut/48000)
    if s!=old or cut==len(voice):
     index+=1
     print(index,file=f)
     print(stamp(round((start+a)/48))+' --> '+stamp(round((start+cut)/48)),file=f)
     print(old+'\n',file=f)
     old=s;a=cut
   start+=len(raw)
 print('Caption cues',index)
if __name__=='__main__':write()

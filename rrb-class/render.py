import sys,subprocess as sp,glob,wave,math
sys.path.insert(0,'../life-processes')
from paint import raster
from math import sin,pi,cos
from concurrent.futures import ProcessPoolExecutor
import numpy as np
W='#f7fafb';M='#acc6da';Y='#ffca60';G='#50ebc5';R='#ff7976';B='#6ab9ff';N='#092235';D='#15394d'
def put(s):v.append(s)
def txt(x,y,s,n=30,c=W,anc='middle',weight=700):
 put(f'<text x="{x}" y="{y}" font-family="Noto Sans, Noto Sans Devanagari" font-size="{n}" font-weight="{weight}" fill="{c}" text-anchor="{anc}">{s}</text>')
def box(x,y,w,h,f=D,r=18,l='none',lw=1):put(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{f}" stroke="{l}" stroke-width="{lw}"/>')
def circle(x,y,r,c,l='none',lw=1):put(f'<circle cx="{x}" cy="{y}" r="{r}" fill="{c}" stroke="{l}" stroke-width="{lw}"/>')
def path(d,c,w=3,f='none'):put(f'<path d="{d}" stroke="{c}" stroke-width="{w}" fill="{f}" stroke-linecap="round" stroke-linejoin="round"/>')
def start(x,y,k=1,op=1):put(f'<g transform="translate({x} {y}) scale({k})" opacity="{op}">')
def end():put('</g>')
def ramp(x):return max(0,min(1,x))
qs=[
('2026','34',['द्विपरिसंचरण में निम्नलिखित में से कौन-सी','वाहिका ऑक्सीजनयुक्त रक्त को हृदय तक','पहुँचाती है?'],['फुफ्फुस शिरा','फुफ्फुस धमनी','महाशिरा','महाधमनी'],0,42.92,45.92,54.5),
('2025','22',['किस प्रकार की रक्त वाहिका की भित्तियाँ','मोटी और लचीली होती हैं ताकि वह उच्च','दाब को सहन कर सके?'],['धमनी','शिरिका','केशिका','शिरा'],0,62.34,65.34,70.3),
('2026','23',['एक डॉक्टर सूक्ष्मदर्शी से मोटी और लचीली','भित्ति वाली रुधिर वाहिका देखता है। यह','संभवतः किस प्रकार की वाहिका है?'],['शिरा','धमनी','लसीका वाहिका','केशिका'],1,78.23,80.73,82.45)]
def grad(n,colors,rad=False):
 tag='radialGradient' if rad else 'linearGradient'
 attr='cx=".32" cy=".23" r=".81"' if rad else 'x2=".25" y2="1"'
 return f'<{tag} id="{n}" {attr}>'+''.join(f'<stop offset="{j/(len(colors)-1)}" stop-color="#{c}"/>' for j,c in enumerate(colors))+f'</{tag}>'
defs='<defs>'+''.join(grad(n,s.split(),k) for n,s,k in [
 ('bg','163b52 0b2239 081629',1),('r','ffab83 f34e58 922142',1),('b','8aedff 319ada 1d4a9a',1),('cell','ffb37f f95149 b71233 750d32',1),('l','ffb8a5 f27780 a64166',0),('air','cefaff 65d5e6 16739d',1),('tube','a43748 ff9983 eb5366 691331',0),('t2','2979b9 87cff8 3184cc 103378',0),('lumen','85162d 3d1029',0)])+'</defs>'
def u(n):return 'url(#'+n+')'
def ease(x):
 x=ramp(x);return x*x*(3-2*x)
def oval(x,y,a,b,f,s='none',w=1):
 put(f'<ellipse cx="{x}" cy="{y}" rx="{a}" ry="{b}" fill="{f}" stroke="{s}" stroke-width="{w}"/>')
def cell(x,y,k,ang=0,rich=True):
 start(x,y,k);put(f'<g transform="rotate({ang})">')
 oval(0,0,26,18,u('cell'),'#ffae91' if rich else '#ba748f',1.4)
 oval(0,0,13,8,'#a51f36' if rich else '#631538')
 path('M-18 -6 Q-10 -15 4 -13','#ffc098',2.3)
 path('M-10 5 Q0 12 10 4','#ff7563',2.4)
 if not rich:put('<ellipse rx="26" ry="18" fill="#49133a" opacity=".46"/>')
 end();end()
def ring(x,y,r,c,p=1,w=5):
 put(f'<circle cx="{x}" cy="{y}" r="{r}" stroke="{c}" fill="none" stroke-width="{w}" stroke-dasharray="{max(.01,6.284*r*p)} {7*r}" transform="rotate(-90 {x} {y})"/>')
def label(x,y,s,col=G,n=28,w=260):
 box(x-w/2,y-30,w,54,N,15,col,1.6);txt(x,y+8,s,n,col)
def footer(s,sub=''):
 path('M56 607H1224','#285068',2)
 txt(640,660,s,33,Y)
 box(56,694,1168,4,'#183853',2);box(56,694,1168*progress,4,G,2)
def top(section,detail):
 txt(54,49,'RRB GROUP D',22,Y,'start');txt(252,49,section,22,M,'start')
 txt(1224,49,detail,22,G,'end')
 path('M55 75H1225','#326077',2)
def lung(x,y,k):
 start(x,y,k*(1+.025*sin(t*3)))
 path('M0 -134V-37','#92c8d8',28)
 for i in range(7):path(f'M-12 {-123+i*11}h24','#568799',4)
 for j in [1,-1]:
  put(f'<g transform="scale({j} 1)">')
  path('M17 -48 C41 -153 110 -38 125 40 C146 144 84 72 39 83 Q12 87 16 29Z','#ffa899',3,u('l'))
  path('M0 -44L53 -1 81 52','#ffe1c8',12)
  for d in ['M43 -12L62 -41 77 -30 M62 -41l-6 -19','M54 1L92 -6 100 10 M71 -2l5 -15','M64 23L40 44 36 60 M42 42l-11 -9','M74 39L104 30 114 50 M96 33l-2 22','M73 44L63 65']:
   path(d,'#ffdeca',5)
  end()
 end()
def pipe(points,z,rich,active=True):
 c=R if rich else B
 d='M'+' L'.join(f'{x:.1f} {y:.1f}' for x,y in points)
 path(d,'#102035',48);path(d,c,40);path(d,'#652139' if rich else '#123b67',31)
 if not active:return
 for j in range(7):
  p=(z*.45+j/7)%1
  if p>z*.65:continue
  x,y=points[int(p*(len(points)-1))]
  cell(x,y,.58,25*sin(t*4+j),rich)
 for p in [.36,.72]:
  if z*.65<p:continue
  a=int(p*len(points));x,y=points[a];dx,dy=points[a+1]-points[a]
  put(f'<g transform="translate({x} {y}) rotate({math.degrees(math.atan2(dy,dx))})">')
  path('M-8 -9L3 0 -8 9',W,5);end()
def curve(nodes):
 a,b,c,d=np.array(nodes)
 return [(1-i)**3*a+3*i*(1-i)**2*b+3*i*i*(1-i)*c+i**3*d for i in np.linspace(0,1,101)]
def question(i):
 year,num,lines,opts,ans,*_=qs[i]
 top('BIOLOGY     /     PYQ  '+num,'RRB GROUP D   •   '+year)
 box(51,104,715,477,'#fffaed',24)
 for j,s in enumerate(lines):txt(86,163+j*46,s,32,N,'start')
 for j,s in enumerate(opts):
  y=310+j*70
  bad=(i==0 and (t>=25.9 and j in (1,3) or t>=50.65 and j==2))
  ok=t>=[52.38,68.2,80.55][i] and j==ans
  if ok:bad=False
  box(80,y-32,656,58,'#b2efcc' if ok else '#f3e1da' if bad else '#e9eef0',13,'#148858' if ok else 'none',3)
  circle(117,y-3,21,'#04744f' if ok else '#907a76' if bad else N)
  txt(117,y+5,'ABCD'[j],21);txt(162,y+9,s,30,'#796063' if bad else N,'start')
  if ok:path(f'M670 {y-4}l12 12 25 -26','#007e57',6)
  if bad:path(f'M682 {y-12}l19 19m-19 0l19 -19','#b93234',4)
 if i==0:
  if t<8:
   txt(1001,152,'कौन-सी वाहिका?',34)
   if t>2.6:path('M188 218H'+str(188+252*ease((t-2.6)*2)),'#f49d2d',4)
   if t>4.1:path('M487 218H'+str(487+121*ease((t-4.1)*2)),'#008373',4)
   if t>=2.6:label(1000,232,'ऑक्सीजनयुक्त रक्त',Y,30,346)
   if t>=4.1:label(1000,305,'हृदय तक',G,30,346)
   if t>=5.6:
    ring(1001,454,68,'#315468');ring(1001,454,68,Y,(8-t)/2.4)
    txt(1001,474,str(math.ceil(8-t)),54)
   else:hrt(1000,462,.51)
   footer('दो संकेत खोजिए' if t<5.6 else 'अपना उत्तर चुनिए')
  elif t<28:
   txt(1002,184,'पहला संकेत',32,Y)
   txt(1002,272,'“हृदय तक”',47)
   path('M1000 313V394m-18 -18 18 18 18 -18',G,5)
   if t>25.9:txt(1000,478,'शिरा',52,G)
   footer('हृदय की ओर आने वाली दोनों शिराएँ बचीं')
  else:
   txt(1000,156,'दूसरा संकेत',31,Y);txt(1000,213,'ऑक्सीजनयुक्त रक्त',36)
   hrt(1000,401,.42);lung(1170,402,.46)
   txt(839,408,'शरीर',25)
   path('M874 400h39l-9 -9m9 9-9 9',B,5);path('M1105 400h-33l9 -9m-9 9 9 9',R,5)
   txt(852,499,'कम O₂',23,B);txt(1160,499,'अधिक O₂',23,R)
   footer('महाशिरा शरीर से कम ऑक्सीजन वाला रक्त लाती है' if t<52.38 else 'सही उत्तर   A   •   फुफ्फुस शिरा')
 else:
  raise ValueError(i)

defs+= '<defs>'+grad('muscle','ffc393 ec7261 aa344b 732145'.split(),True)+grad('bluepit','65c4f7 2063ad 0a315c'.split(),True)+grad('redpit','fe655c b52240 690d2a'.split(),True)+'</defs>'
def hrt(x,y,k,idx=0):
 start(x,y,k)
 start(-200,-240)
 def tube(d,w,blue=True):
  colors=['#06274e','#377dcc','#58b6ec','#9ee7ff'] if blue else ['#812436','#d83b50','#fa7464','#ffb18a']
  for j,size in enumerate([1.09,1,.68,.23]):
   path(d,colors[j],w*size)
 # posterior great vessels
 tube('M74 252 C42 280 64 345 55 372',45)
 tube('M291 348 C306 236 321 86 256 68 C189 50 164 102 204 243',58,False)
 for d in ['M192 81L164 24','M226 61L223 13','M256 68Q268 31 286 23']:tube(d,23,False)
 tube('M221 165C158 126 84 127 14 149',36)
 tube('M72 206Q79 124 61 65',46)
 # venous entries on viewer right
 tube('M392 164L300 192',26,False)
 tube('M393 202L302 220',26,False)
 # myocardium
 path('M78 165 C21 165 9 233 42 295 C76 371 174 389 246 433 C311 474 359 475 370 406 C389 302 354 250 352 220 C363 173 307 132 254 148 L172 181Z','#ffbc93',4,u('muscle'))
 path('M61 290 Q119 376 229 405 Q317 468 344 426 Q373 355 334 269','#e07568',9)
 path('M335 330Q355 392 330 418 M301 441L322 445 M208 406Q144 380 123 365','#ffb28f',3)
 # chambers in front view
 ra='M52 134L97 129 L98 176 C141 174 162 213 147 243 L106 277 Q86 260 69 281 L67 302 L42 286 Q34 243 38 224 Q38 191 54 180Z'
 rv='M94 287 Q130 270 155 241 L179 213 L196 242 Q182 277 202 322 Q226 373 278 409 Q190 389 138 351 Q106 329 94 287Z'
 la='M233 174 Q280 144 323 177 Q346 200 332 231 L308 251 Q264 232 239 232 Q223 206 233 174Z'
 lv='M224 229 Q243 262 265 248 L303 262 Q338 337 311 405 Q271 388 240 341 Q216 295 224 229Z'
 for j,d in enumerate([ra,rv,la,lv]):
  path(d,Y if idx==j+1 else '#ffd2ab',6 if idx==j+1 else 2,u('bluepit' if j<2 else 'redpit'))
 # inflow apertures
 path('M316 187L362 172M322 215L363 207','#c52643',15)
 path('M66 163L80 209 M55 272L62 294','#277fc0',20)
 # valve cords and leaflets
 for d in ['M122 290L151 335 144 275 M151 335L159 280 M245 274L264 338 282 281 M293 276L302 328 309 278']:
  path(d,'#ffe9cd',2.1)
 for d in ['M96 315L111 330 128 311 133 341 148 323 163 355 168 344','M240 334L254 314 268 356 M298 392 L303 332 317 318']:
  path(d,'#ef9a83',6)
 for d in ['M92 277 Q117 269 134 301 Q113 293 92 277','M151 244 Q169 258 157 293 Q154 270 151 244','M237 236 Q235 265 263 288 Q250 258 237 236','M313 245 Q287 245 280 282 Q302 263 313 245']:
  path(d,'#fff8db',3,'#ffe7b4')
 # LV outflow behind pulmonary trunk
 path('M245 285Q225 247 209 185','#bc2d48',25)
 path('M199 212 Q212 209 216 222 Q220 207 231 204','#ffefd4',4)
 # anterior branching pulmonary trunk
 tube('M170 232 C179 125 281 115 391 106',43)
 path('M154 241 Q155 183 190 160 L217 186 Q191 208 187 249 L163 277Z','none',0,u('bluepit'))
 path('M154 227Q166 224 172 239 Q179 224 191 231','#fff3ce',5)
 path('M201 265 Q203 363 295 416','#ffbca0',7)
 if idx in (2,3):
  xx,yy=(159,304) if idx==2 else (283,205)
  ring(xx,yy,18+6*sin(t*5),Y,1,3);circle(xx,yy,6,Y)
 end();end()
def mapping():
 top('BIOLOGY   /   रक्त परिसंचरण','01    दिशा पहचानें')
 txt(640,121,'धमनी और शिरा',35)
 hrt(642,364,.85)
 txt(642,590,'हृदय का कटाव',25,M)
 for j,s in enumerate(['हृदय से दूर','हृदय की ओर']):
  y=238+j*201
  if t<11.9+j*7.1:continue
  txt(1041,y-40,s,30,Y)
  q=t-11.9-j*7.1
  x1,x2=(895,1184) if not j else (1184,895)
  path(f'M{x1} {y}H{x2}',G,6)
  for m in range(3):
   xx=x1+(x2-x1)*((q*.5+m/3)%1)
   path(f'M{xx} {y-10}l{14-28*j} 10 {-14+28*j} 10',W,5)
  if q>4.4-j:label(1040,y+68,['धमनी   •   Artery','शिरा   •   Vein'][j],G)
 footer('रक्त की दिशा हृदय के सापेक्ष देखिए' if t<12 else 'हृदय से बाहर जाने वाली वाहिका' if t<19 else 'हृदय की ओर लौटने वाली वाहिका')
def revised_circuit():
 z=t-11.57
 top('BIOLOGY    /    फुफ्फुसीय परिसंचरण','02    रक्त का रास्ता')
 back=z>=30
 hrt(287,339,1.08,3 if back else 2)
 lung(1045,357,1.24)
 txt(1045,555,'फेफड़े',31)
 if not back:
  path('M243 408L168 513H64',Y,2)
  txt(64,556,'दायाँ निलय',29,Y,'start')
 else:
  path('M377 301L491 391H542',Y,2)
  txt(552,432,'बायाँ आलिंद',28,Y)
 if z>=17.9:
  pipe(curve([(495,194),(652,165),(843,160),(931,279)]),z-17.9,False,not back)
  txt(697,135,'फुफ्फुस धमनी' if z>23 else 'हृदय से फेफड़ों तक',31,B)
  if z>24.3:txt(700,246,'कम ऑक्सीजन',24,B)
  if not back:
   for i in range(4):
    p=((z-17.9)*.65+i/4)%1
    xx,yy=curve([(249,391),(217,211),(356,208),(493,194)])[round(p*100)]
    cell(xx,yy,.45,20,False)
 if back:
  pipe(curve([(921,383),(804,463),(716,284),(496,277)]),z-30,True)
  txt(739,475,'अधिक ऑक्सीजन',25,R)
  if z>=33.3:label(738,543,'फुफ्फुस शिरा',G)
  for j in range(3):
   x=(j/3+t*.82)%1
   cell(495-117*x,277+25*x,.42)
 footer('दायाँ निलय   →   फेफड़े' if z<21.7 else 'हृदय से दूर   •   कौन-सी वाहिका?' if z<23 else 'फुफ्फुस धमनी में ऑक्सीजन कम होती है' if not back else 'फेफड़ों से बाएँ आलिंद तक   •   फुफ्फुस शिरा')

import voice,json
from pathlib import Path
m=sys.modules[__name__]
meta=[('RRB Group D','21 अगस्त 2026',2,15,359),('RRB Technician Grade III','9 अक्टूबर 2026',1,6,356),('RRB Group D','10 फरवरी 2026',1,49,369),('RRB Group D','12 अगस्त 2026',1,27,362)]
def begin():
 m.v=['<svg xmlns="http://www.w3.org/2000/svg" width="1280" height="720" viewBox="0 0 1280 720">'+defs]
 box(0,0,1280,720,u('bg'),0)
def finish():return ''.join(m.v)+'</svg>'
def head(i):
 exam,date,s,n,p=meta[i]
 box(0,0,1280,79,'#0c263a',0)
 txt(48,51,exam,27,Y,'start');txt(653,52,date+'    •    शिफ्ट '+str(s),29,W);txt(1230,51,'REDBOOK   /   Q.'+str(n),20,G,'end')
 path('M45 75H1234','#3e6a82',2)
def intro(i,z):
 begin();exam,date,s,n,p=meta[i];m.t=z
 txt(65,60,'RAILWAY SCIENCE    /    BIOLOGY',22,M,'start')
 txt(1215,60,'PYQ   0'+str(i+1)+'   /   02',23,G,'end')
 path('M60 90H1220','#385065',2)
 hrt(281,341,.97)
 txt(556,239,exam,44,Y,'start')
 txt(556,352,date,54,W,'start')
 label(655,447,'शिफ्ट  '+str(s),G,34,192)
 path('M61 604H1219','#385065',2)
 txt(64,662,'REDBOOK   /   BIOLOGY',21,M,'start')
 txt(1216,662,f'अध्याय 8     •     प्रश्न {n}     •     पेज {p}',24,W,'end')
 box(60,594,1158*z,5,G,2)
 return finish()
def tech(t):
 begin();head(1);m.t=t
 box(42,103,765,500,'#fff9e9',21)
 txt(68,155,'परिसंचरण के दौरान जब रक्त फेफड़ों से होकर',31,N,'start')
 txt(68,200,'गुजरता है, तब कौन-सा प्रक्रम होता है?',31,N,'start')
 for j,ss in enumerate([['ऑक्सीजन अवशोषित होती है और','कार्बन डाइऑक्साइड मुक्त होती है'],['पोषक तत्व रक्त में अवशोषित होते हैं'],['अपशिष्ट निष्कासन के लिए रक्त का निस्पंदन होता है'],['कार्बन डाइऑक्साइड अवशोषित होती है और','ऑक्सीजन मुक्त होती है']]):
  y=[263,354,434,528][j];ok=t>=17.4 and j==0
  box(65,y-36,718,88 if len(ss)>1 else 66,'#aeeac6' if ok else '#ffe2b1' if t>7.3 and j in [0,3] else '#e6edf0',12)
  circle(100,y+6,20,'#14754e' if ok else N);txt(100,y+14,'ABCD'[j],20)
  for h,s in enumerate(ss):txt(142,y+(-1 if len(ss)>1 else 8)+34*h,s,25,N,'start')
 if t<10.9:
  lung(1020,325,1.34);txt(1020,539,'फेफड़े',31)
 else:
  oval(1020,222,152,70,u('air'));txt(1020,235,'वायु कूपिका',28,N)
  path('M872 472H1168','#f5a484',82);path('M872 472H1168','#78233a',66)
  for j in range(5):cell(868+(j*61+t*72)%305,472,.83,14)
  txt(1020,567,'रक्त केशिका',26)
  for j,x in enumerate([934,1105]):
   if j and t<13.8:continue
   c=G if not j else Y
   path(f'M{x} 300V427',c,3)
   for h in range(3):circle(x,300+127*(((h/3+t*.85)*(-1 if j else 1))%1),8,c)
   txt(x+24,370,['O₂','CO₂'][j],23,c,'start')
 txt(640,666,'उत्तर A   •   ऑक्सीजन अंदर, कार्बन डाइऑक्साइड बाहर' if t>=17.4 else 'गैसों की दिशा पर ध्यान दीजिए' if t>=7 else 'अपना उत्तर चुनिए',31,Y)
 return finish()
def visual(i,p):
 global t
 begin()
 if i in (0,6): return intro(int(i==6),p)
 if i==1:
  t=8*p;question(0);head(0)
 if i==2:
  if p<.68:
   t=12+12*p/.68;mapping()
  else:
   t=26+p;question(0);head(0)
 if i in (3,4):
  t=28+9.4*p if i==3 else 41.98+5.5*p
  revised_circuit()
 if i==5:
  t=47.6+6.8*p;question(0);head(0)
 if i>=7:
  return tech([0,10.91,17.5][i-7]+[6.95,6.3,4][i-7]*p)
 return finish()
def main():
 global progress
 raw=voice.scenes()
 if len(raw)!=10:raise SystemExit('Expected 10 cues for the circulation lesson')
 out=Path('out');out.mkdir(exist_ok=True)
 files=list(map(voice.file,raw))
 frames=[math.ceil(voice.duration(f)*12)+pad for f,pad in zip(files,[4,29,5,4,4,8,4,28,3,10])]
 total=sum(frames)
 with wave.open('speech.wav','wb') as w:
  w.setparams((1,2,24000,0,'NONE','NONE'))
  for f,n in zip(files,frames):
   with wave.open(str(f)) as src: data=src.readframes(src.getnframes())
   w.writeframes(data.ljust(n*4000,b'\0'))
 def timestamp(n):return str(round(n/12,4))
 startA=timestamp(sum(frames[:2]))
 stopA=timestamp(sum(frames[:2])+math.ceil(.68*frames[2]))
 filters=f"[1:v]format=rgba,crop=490:628:608:72,scale=-2:631[teacher];[0:v][teacher]overlay=70:271:enable='gte(t,{startA})*lt(t,{stopA})',fps=24,tpad=stop_mode=clone:stop_duration=0.25,trim=end_frame={total*2},format=yuv420p[movie]"
 dst=str(out/'Aman-RRB-GitHub.mp4')
 cmd=['ffmpeg','-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgra','-s','1920x1080','-framerate','12','-i','-','-i','aman.webp','-i','speech.wav','-filter_complex',filters,'-map','[movie]','-map','2:a','-r','24','-c:v','libx264','-threads','3','-preset','veryfast','-crf','17','-c:a','aac','-b:a','128k','-movflags','+faststart',dst]
 with sp.Popen(cmd,stdin=sp.PIPE) as proc:
  pos=0
  for i,n in enumerate(frames):
   print('Render',i+1,n,flush=True)
   for k in range(n):
    progress=(pos+k)/total
    proc.stdin.write(raster(visual(i,k/n),1920))
   pos+=n
  proc.stdin.close()
 if proc.returncode:raise RuntimeError('FFmpeg failed')
 info=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',dst]))['streams']
 v,a=info
 print("Video check",v["width"],v["height"],v["nb_frames"],total*2,a["codec_name"],a["duration"],total/12,flush=True)
 if (v['width'],v['height'],int(v['nb_frames']),a['codec_name'])!=(1920,1080,total*2,'aac') or abs(float(a['duration'])-total/12)>.1: raise RuntimeError('Video verification failed')
 (out/'timing.json').write_text(json.dumps(dict(seconds=total/12,scene_frames_at_12fps=frames,source_pages=[359,356])))
 print('Verified Full HD',total/12,'seconds')
if __name__=='__main__': main()

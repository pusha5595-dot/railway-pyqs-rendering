import sys,math,wave,subprocess as sp,json,os,base64,io,functools
from pathlib import Path
from math import sin,cos,pi
from html import escape
from PIL import Image,ImageFont
sys.path.insert(0,'../life-processes')
from paint import raster
J=json.load(open('chapter.json'));cards=J['cards']; lines=J['lines']
W='#f7faf7';M='#b4ccde';N='#081a30';G='#5de5bc';Y='#ffd070';B='#75c8ff';R='#ff8c83';L='#b4a0ff';D='#14374d';P='#ea78ab'
def grad(id,cols):
 return f'<radialGradient id="{id}" cx=".34" cy=".27" r=".85">'+''.join(f'<stop offset="{i/(len(cols)-1)}" stop-color="{c}"/>' for i,c in enumerate(cols))+'</radialGradient>'
defs='<defs>'+''.join(grad(a,b) for a,b in [('bg',['#153d51','#091a31']),('sea',['#14465c','#0b273c']),('cell',['#61cdcf','#1f798c','#11526e']),('green',['#b7f590','#53be83','#148168']),('rose',['#ffb797','#ef6980','#ac3758']),('egg',['#fff5c7','#fac66b','#db7845']),('pur',['#e5bfff','#a384ec','#604597'])])+'</defs>'
def u(c):return f'url(#{c})'
def put(s):a.append(s)
def rect(x,y,w,h,c,r=16,stroke='none',sw=1):
 put(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{c}" rx="{r}" stroke="{stroke}" stroke-width="{sw}"/>')
def el(x,y,w,h,c,s='none',n=2):
 put(f'<ellipse cx="{x}" cy="{y}" rx="{w}" ry="{h}" fill="{c}" stroke="{s}" stroke-width="{n}"/>')
def dot(x,y,w,c,s='none',n=2):el(x,y,w,w,c,s,n)
def path(d,s,w=3,f='none'):put(f'<path d="{d}" stroke="{s}" stroke-width="{w}" fill="{f}" stroke-linecap="round" stroke-linejoin="round"/>')
def group(x,y,k=1,ang=0,o=1):put(f'<g transform="translate({x} {y}) scale({k}) rotate({ang})" opacity="{o}">')
def end():put('</g>')
def clamp(x):return max(0,min(1,x))
def ease(x):
 x=clamp(x);return x*x*(3-2*x)
def label(x,y,st,n=24,c=W,width=580,anchor='middle'):
 st=str(st);size=min(n,width/max(.1,measure(st)))
 put(f'<text x="{x}" y="{y}" font-family="Noto Sans, Noto Sans Devanagari" font-size="{size:.1f}" text-anchor="{anchor}" font-weight="700" fill="{c}">{escape(st)}</text>')
F=ImageFont.truetype('/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf',50)
@functools.lru_cache(None)
def measure(st):
 return sum((F.getlength(w)/50 if any(ord(c)>2400 and ord(c)<2500 for c in w) else .62*len(w))+.27 for w in st.split())*1.025
@functools.lru_cache(None)
def wrap(st,w,n):
 q=[]
 for word in st.split():
  if not q or measure(q[-1]+' '+word)*n>w:q.append(word)
  else:q[-1]+=' '+word
 return q
def arrow(x,y,X,Z,c=Y):
 group(x,y,1,math.degrees(math.atan2(Z-y,X-x)));l=math.hypot(X-x)
 path(f'M0 0H{l}l-11 -8m11 8l-11 8',c,4);end()
def nucleus(x,y,r=20):
 dot(x,y,r,u('pur'),'#eeceff');dot(x+3,y,r*.38,'#604786')
def amo(x,y,k,p):
 group(x,y,k);split=ease((p-.52)*2.6);sep=ease((p-.12)*3)
 if p<.65:
  d='M-80 -35 C-95 -122 -14 -57 36 -91 C107 -139 66 -38 111 -10 Q148 53 77 51 C34 80 35 127 -8 86 C-44 57 -120 96 -98 32 Q-135 -24 -80 -35Z'
  path(d,G,4,u('cell'))
  for j in range(7):dot(66*cos(j*2.7),53*sin(j*2.7),4+j%3,'#9ce6dc')
  if p<.18:nucleus(0,0,27)
  else:
   for sign in [1,-1]:nucleus(sign*42*sep,0,19)
 else:
  for sign in [1,-1]:
   group(sign*(53+split*33),0,1,sign*12)
   el(0,0,51+split*9,76-split*12,u('cell'),G,4);nucleus(0,0,19);dot(23,-22,7,B);end()
 end()
def hyd(x,y,k,p):
 group(x,y,k)
 path('M-25 -90 Q-2 -49 -13 37 L-23 101 Q1 116 24 101 Q7 29 24 -90Z',G,3,u('green'))
 for j in range(7):
  w=(j-3)*31;path(f'M{j*7-22} -83 Q{w*.62} -145 {w+8*sin(t*2+j)} {-132+abs(w)*.51}',G,6)
 el(0,-88,22,8,N,G)
 if p>0:
  group(15+ease((p-.78)*5)*66,14,.10+.38*ease(p*1.7),33-33*ease((p-.78)*5));hyd(0,-78,1,0);end()
 end()
def yeast(x,y,k,p):
 group(x,y,k);el(0,0,76,94,u('egg'),Y,5);nucleus(-8,4)
 el(25,34,19,25,'#fce3aa')
 r=9+41*ease(p*1.3);a1=66+52*ease((p-.68)*3.2)
 el(a1,-55,r,r*1.12,u('egg'),Y,4);nucleus(a1,-55,r*.32);end()
def strands(x,y,k,p):
 group(x,y,k)
 for j in range(13):
  yy=-95+j*16;xx=46*sin(j*.58+p*6.28)
  path(f'M{-xx} {yy}H{xx}',M,3)
  for s,c in [(1,Y),(-1,G)]:
   if j:path(f'M{s*last} {yy-16}L{s*xx} {yy}',c,5)
   dot(s*xx,yy,6,c)
  last=xx
 end()
def micro(i,p):
 if i==0:
  amo(114,180,.63,p);yeast(304,181,.69,p);hyd(509,184,.7,p)
  for x,s in [(110,'अमीबा'),(307,'यीस्ट'),(505,'हाइड्रा')]:label(x,321,s,23)
 if i==1:
  strands(114,170,1.06,p);arrow(208,170,292,170)
  for j in [-1,1]:strands(409+j*76*ease(p*1.55),170,.83,p)
  label(118,323,'DNA',24,Y);label(420,323,'प्रतिलिपियाँ',24,G)
 if i==2:
  amo(307,167,1.26,p)
  label(304,333,['एक केंद्रक','केंद्रक विभाजित','दो संतति कोशिकाएँ'][0 if p<.18 else 1 if p<.65 else 2],25,Y)
 if i==3:
  for s in [-1,1]:
   x=303+s*ease(p*1.35)*90
   group(x,191,1,s*ease(p)*10)
   path('M0 -86 C-73 -42 -42 58 0 90 C36 33 55 -51 0 -86Z',G,4,u('cell'))
   nucleus(0,-22);dot(0,-59,6,Y)
   path(f'M0 -85Q{25*sin(t*4)} -119 2 -153',Y,4);end()
  put('<path d="M303 40V280" stroke="white" stroke-dasharray="6 7" stroke-width="2"/>')
  label(303,328,'अनुदैर्ध्य द्विखंडन',25,Y);label(93,72,'कशाभिका',19,G);arrow(149,77,207,69)
 if i==4:
  amo(146,173,.71,p);dot(444,173,100,u('cell') if p<.73 else 'none',G if p<.73 else 'none',3)
  for j in range(1 if p<.16 else 4 if p<.37 else 8):
   r=(52 if j<4 else 34)+ease((p-.7)*4)*41;x=444+r*cos(j*pi/4);y=173+r*sin(j*pi/4)
   if p>.73:dot(x,y,22,u('cell'),G)
   nucleus(x,y,10)
  label(149,325,'द्विखंडन',25);label(446,325,'बहुखंडन',25)
 if i==5:
  hyd(152,192,1.05,p);yeast(428,185,.88,p);label(150,341,'हाइड्रा');label(432,341,'यीस्ट')
 if i==6:
  for j in range(3):
   group(59+j*(144+ease(p*2)*32),167,1,(-1+j)*ease(p*2)*21)
   for l in range(3+(p>.65)):
    rect(l*41,0,41,54,u('green'),4,'#bdffd6',2)
    path(f'M{l*41+6} 43Q{l*41+46} 36 {l*41+18} 21 T{l*41+36} 8','#dafa84',4)
   end()
  label(305,76,'स्पाइरोगाइरा',26,G);label(304,322,'तंतु → खंड → नए तंतु',24)
 if i==7:
  for j in range(3):
   group(295+(j-1)*ease(p*2.3)*189,171)
   h=31+ease((p-.36)*2)*66
   path(f'M-34 -28 Q-48 {-h-36} 0 {-h} Q48 {-h-36} 34 -28 Q45 {h*.63} 0 {h+8} Q-45 {h*.63} -34 -28Z',G,3,u('green'))
   rect(-34,-26,68,55,'#3d8d99',5)
   for s in [-1,1]:
    if p>.62 or j==0:dot(s*14,-h+7,5,N)
   end()
  label(299,334,'प्लैनेरिया   •   पुनर्जनन',26)
 if i==8:
  for j in range(4):
   x=116+j*120;y=104+(j%2)*65
   path(f'M{x} 286Q{x-24} 192 {x} {y}',M,5)
   path(f'M{x-50} 301L{x} 265L{x+47} 302 M{x} 265l-12 48',M,3)
   dot(x,y,47,'#303356',L,3)
   for l in range(15):
    r=12+l%4*7+ease((p-.52)*2.3)*(30+l%5*5)
    dot(x+r*sin(l*2.4),y+r*cos(l*2.4),4,Y)
  label(300,346,'राइजोपस   •   बीजाणुधानी',22,G)
def leaf(x,y,k,ang):
 group(x,y,k,ang);path('M0 0Q-87 -54 0 -134Q81 -69 0 0Z',G,3,u('green'));path('M0 0V-123','#c4f693',3)
 for j in range(4):path(f'M-27 {-39-18*j}l27 20 27 -20','#9bdd89',2)
 end()
def flower(x,y,k,p):
 group(x,y,k)
 for s in [-1,1]:
  group(0,0,s if s==1 else 1)
  put(f'<g transform="scale({s} 1)">')
  path('M0 68Q-137 51 -159 -78 Q-147 -145 -90 -105 Q-60 -75 0 68Z',R,3,u('rose'))
  path('M0 66Q-40 40 -78 -50',Y,6)
  el(-79,-56,23,10,u('egg'),Y,2)
  for j in range(4):dot(-92+9*j,-69-j%2*6,4,Y)
  path('M0 82Q-86 88 -95 51Z',G,3,u('green'))
  end();end()
 path('M0 76V139',G,12)
 rect(-11,-97,22,150,'#90d782',9);el(0,-101,33,10,G)
 el(0,51,54,46,u('green'),G,4)
 for j in [-1,1]:el(j*19,53,14,19,u('egg'),Y,2)
 q=ease(p*2.8)
 dot(-80+80*q,-82-34*q-35*sin(q*pi),9,Y)
 if p>.35:
  r=ease((p-.35)*1.7)
  path(f'M0 -99L{19*r*r} {-99+152*r}',W,4);dot(19*r*r,-99+152*r,6,R)
 end()
def plants(i,p):
 if i==9:
  el(142,185,91,56,u('egg'))
  for x,y in [(102,166),(156,151),(200,187),(140,210)]:dot(x,y,6,'#8e572c')
  leaf(155,152,.1+.39*p,18);leaf(423,281,1.6,6)
  for x,y,z in [(370,206,-53),(382,148,-45),(470,126,32),(490,191,49)]:leaf(x,y,.1+.36*p,z)
  label(134,328,'आलू • तना');label(441,328,'ब्रायोफिलम • पत्ती',23)
 if i==10:
  for j in range(2):
   x=139+311*j;dot(x,119,63,u('cell') if not j else u('rose'));label(x,131,'23',35);arrow(x,196,277+j*39,236)
  dot(298,257,54*ease(.35+p),u('pur'));label(298,267,'46',31)
  label(296,337,'मनुष्य   •   गुणसूत्रों की संख्या',23,Y)
 if i==11:
  flower(286,188,1,p)
  for x,y,s,xx,yy in [(92,74,'परागकोश',205,130),(492,53,'वर्तिकाग्र',311,85),(497,232,'बीजांड',308,243)]:
   label(x,y,s,21);arrow(x+(-47 if x>280 else 43),y+6,xx,yy)
  label(302,352,'staMEN   •   Sticky Stigma',19,G)
 if i==12:
  flower(135,173,.74,p);arrow(276,170,340,170)
  dot(460,172,84,u('green'),G,4)
  el(460,172,53,58,u('egg'),Y)
  dot(460,172,20,u('pur'));dot(458,70+100*ease(p*1.7),10,R)
  label(146,315,'परागण',26,Y);label(455,315,'निषेचन',26,G)
 if i in (13,14):
  flower(138,164,.76,.96)
  if i==13:arrow(269,172,337,172)
  else:arrow(339,172,267,172)
  group(459,175,.72+.24*ease(p*1.5))
  el(0,0,116,106,u('rose'),'#ffb483',5)
  for j in [-1,1]:
   el(j*48,7,37,71,'#ad3646','#ffc58c',5)
   for l in range(6):el(j*(45+20*cos(l*1.05)),7+47*sin(l*1.05),6,10,Y)
  path('M-79 -97L-4 -123L73 -95L3 -102Z',G,3,u('green'));end()
  label(127,318,'अंडाशय',26);label(453,318,'फल और बीज',26)
def uterus(x,y,k,p,h=False):
 group(x,y,k)
 for s in [-1,1]:
  put(f'<g transform="scale({s} 1)">')
  path('M61 -65C122 -124 193 -100 192 -42',R,15)
  for z in range(4):path(f'M192 -44l{(z-2)*10} {15+z*4}',R,4)
  el(156,-16,29,21,u('egg'),Y,2)
  if h:path('M130 -111l26 32m-27 0l27 -32',Y,6)
  end()
 path('M-27 118L-25 58C-42 13 -102 -41 -76 -79Q0 -105 76 -79C102 -41 42 13 25 58L27 118Z','#ffa290',4,u('rose'))
 path('M-64 -61Q0 -43 64 -61Q10 -7 8 58L8 118H-8V58Q-10 -7 -64 -61Z','#ffd6b9',6,'#752846')
 if not h and p>=0:
  q=ease(p*1.85);z=1-q
  if p<.54:dot(-192*z**3-579*z*z*q-366*z*q*q-61*q**3,-42*z**3-300*z*z*q-372*z*q*q-65*q**3,8,Y,W)
  elif p<.65:dot(-61+36*ease((p-.54)/.11),-65+25*ease((p-.54)/.11),8,Y,W)
  if p>.65:dot(-25,-40,8+(p-.65)*28,u('egg'),W)
 end()
def human(i,p):
 if i==15:
  el(284,62,64,44,u('cell'),B)
  for s in [-1,1]:
   x=287+s*121
   el(x,253,35,46,u('egg'),Y,4)
   d=f'M{x} 235 C{x+61*s} 100 {x+30*s} 33 {287+70*s} 62 L287 147'
   path(d,R,9);el(287+37*s,106,23,15,u('rose'))
   r=p;z=1-p
   dot(z**3*x+3*z*z*r*(x+61*s)+3*z*r*r*(x+30*s)+r**3*(287+70*s),z**3*235+3*z*z*r*100+3*z*r*r*33+r**3*62,7,Y)
  el(287,147,37,20,u('green'));path('M287 163V292',B,10)
  label(286,344,'वृषण • शुक्रवाहिका • सहायक ग्रंथियाँ',23)
  label(102,155,'शुक्रवाहिका',18);label(290,190,'प्रोस्टेट',18);label(490,267,'वृषण',19)
 if i==16:
  uterus(302,174,1.17,p)
  label(292,39,'अंडवाहिनी',22,Y);arrow(224,34,157,59)
  label(89,220,'अंडाशय',21);arrow(96,193,113,168)
  label(478,246,'गर्भाशय',23,R);arrow(421,232,363,191)
  label(304,353,'आरोपण • गर्भाशय की भीतरी परत',21,G)
 if i==17:
  uterus(301,150,.91,-1)
  for j in range(28):
   x=47+j*18.8;rect(x,287,15,25,Y if j==int(p*28)%28 else R if j<5 else D,4)
  label(298,348,'उदाहरण • 28 दिन  |  अवधि बदल सकती है',22)
 if i==18:
  uterus(300,158,1.08,0,True)
  label(295,36,'अंडवाहिनियाँ',22);label(302,322,'महिला नसबंदी • मार्ग अवरुद्ध',25,Y)
 if i==19:
  path('M300 53L431 97Q426 238 300 300Q174 238 169 97Z',G,6,u('cell'))
  path('M244 169L285 216 369 121',W,14)
  for j in range(7):
   x=46+95*((p+j*.31)%1);y=94+30*j
   dot(x,y,10,R);dot(600-x,y,10,R)
  label(299,345,'जोखिम कम होता है',25,G)
def art(i,p):
 if i<9:micro(i,p)
 elif i<15:plants(i,p)
 else:human(i,p)
notes="""एक जनक|युग्मकों का संलयन नहीं|अलग-अलग विधियाँ
प्रजाति की निरंतरता|DNA की प्रतिलिपि|विविधता और अस्तित्व
एक जनक कोशिका|केंद्रक का विभाजन|दो संतति कोशिकाएँ
एक सिरे पर कशाभिका|लंबाई के साथ विभाजन|निश्चित दिशा में द्विखंडन
अमीबा • एक से दो|प्लाज़्मोडियम • एक से कई|एक बार का परिणाम गिनें
स्थानीय कोशिका विभाजन|कली का विकास|नया जीव अलग हुआ
सरल तंतुमय शरीर|कई कोशिकाओं वाले खंड|हर खंड से नया तंतु
विशेष कोशिकाएँ|नए ऊतक और अंग|अंग की मरम्मत या पूरा जीव?
कवक तंतु|बीजाणुधानी में बीजाणु|अनुकूल दशा में अंकुरण
आलू की आँख • कली|पत्ती के खाँचों में कलियाँ|कायिक प्रवर्धन
आनुवंशिक विविधता|अर्धसूत्री विभाजन|युग्मकों का संलयन
पुंकेसर • परागकोश और तंतु|वर्तिकाग्र → वर्तिका → अंडाशय|पराग नलिका से नर युग्मक
परागकण वर्तिकाग्र पर|बीजांड में युग्मक मिले|युग्मनज → भ्रूण
अंडाशय → फल|बीजांड → बीज|युग्मनज → भ्रूण
फल किससे? अंडाशय से|बीज किससे? बीजांड से|भ्रूण किससे? युग्मनज से
वृषण • शुक्राणु और टेस्टोस्टेरोन|अधिवृषण • परिपक्वता|ग्रंथियाँ • पोषण और परिवहन
अंडाशय • अंडोत्सर्ग|अंडवाहिनी • निषेचन|गर्भाशय का अस्तर • आरोपण
अपरा • पदार्थों का आदान-प्रदान|गर्भनाल • भ्रूण से अपरा|मासिक चक्र • अवधि बदलती है
गर्भनिरोध के अलग उपाय|शुक्रवाहिका या अंडवाहिनी|नसबंदी से संक्रमण नहीं रुकता
अवरोधक विधि • कंडोम|सही और नियमित उपयोग|पूर्ण सुरक्षा का दावा गलत""".splitlines()
topics=['जनन और विविधता','अलैंगिक जनन','लैंगिक जनन','मानव जनन','जनन स्वास्थ्य']
def begin(title,no):
 global a
 a=['<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="1280" height="720">'+defs]
 rect(0,0,1280,720,N,0)
 label(48,48,'AR  PUBLICATION',21,Y,230,'start');label(636,48,title,24,W,638);label(1230,48,no,21,G,229,'end')
 path('M48 73H1232','#30526a',2)
def finish():return ''.join(a)+'</svg>'
def bottom(s,p):
 rect(41,606,1198,81,'#102e44',16)
 label(640,659,s,32,W,1140);rect(50,700,1180,4,D,1);rect(50,700,1180*clamp(p),4,G,1)
def teach(i,after,p,cap):
 x=cards[i];z=(t%8)/8
 ix=sum(i>=k for k in [2,10,15,18])
 begin('जीव जनन कैसे करते हैं?   /   '+topics[ix],f'{i+1:02}   /   20')
 label(640,140,x['title'],42,Y,1170)
 rect(47,177,620,391,u('sea'),24,'#29536b')
 group(53,187);art(i,z);end()
 if after and t<6:
  label(948,224,'सही विकल्प   '+x['ans'],32,G)
  op=x['opts']['ABCD'.index(x['ans'])]
  for j,line in enumerate(wrap(op,490,27)):label(953,300+44*j,line,27,W,496)
  label(947,536,x['key'],23,Y,488)
 else:
  acts=notes[i].split('|')
  for j,line in enumerate(acts):
   active=min(2,int(p*3))==j
   y=224+j*111
   rect(703,y-34,526,83,'#174153' if active else '#102b42',16,G if active else '#1c3b4c',2)
   dot(742,y+6,19,G if active else D);label(742,y+13,str(j+1),18,N if active else W)
   label(781,y+17,line,26,W if active else M,425,'start')
  label(965,566,x['key'],23,Y,518)
 bottom(cap,p)
def intro(i,p):
 x=cards[i];begin('RRB   /   GENERAL SCIENCE',f'PYQ   {i+1:02} / 20')
 teacher(1,p)
 label(922,226,x['exam'],41,Y,571)
 label(922,331,x['date'],49)
 rect(793,383,258,76,D,14,G,2)
 label(922,434,'शिफ्ट  '+x['shift'],37,G)
 label(923,545,'REDBOOK    /    पेज '+x['page']+'    •    प्रश्न '+str(x['n']),23,M)
 bottom('अपना उत्तर चुनने के लिए 3 सेकंड मिलेंगे',p)
def question(i,p,left):
 x=cards[i];begin(x['exam']+'   •   '+x['date']+'   •   शिफ्ट '+x['shift'],f'PYQ   {i+1:02} / 20')
 rect(45,103,1190,482,'#fff9ed',22)
 ls=wrap(x['q'],1112,32)
 for j,s in enumerate(ls):label(78,153+45*j,s,32,N,1112,'start')
 y=136+45*len(ls);step=(570-y)/4
 sizes=[len(x['q'])]+[len(s)+4 for s in x['opts']]
 for j,op in enumerate(x['opts']):
  hot=sum(sizes[:j+1])<=p*sum(sizes)<sum(sizes[:j+2]) and left>3
  yy=y+j*step;rect(72,yy,1136,step-6,'#ffe2a5' if hot else '#eaf0f2',11)
  cy=yy+step/2
  dot(111,cy-4,20,N);label(111,cy+4,'ABCD'[j],21)
  l=wrap(op,1024,26)
  for k,s in enumerate(l):label(153,cy+6+(k-(len(l)-1)/2)*31,s,26,N,1022,'start')
 bottom('सोचिए…     '+str(max(1,math.ceil(left))) if left<=3 else 'विकल्प चुनिए    •    उत्तर लिखिए',p)
def recap(p,cap):
 begin('रिविज़न    /    बिना विकल्प के जवाब दें','ACTIVE RECALL')
 seq=[0,3,4,5,6,7,8,9,11,12,13,16,17,0]
 i=seq[min(13,int(p*14))]
 if p<.82:
  group(50,165);art(i,(t%7)/7);end()
  label(937,166,'याद कीजिए',37,Y)
  for j,s in enumerate(notes[i].split('|')):
   label(942,265+93*j,s,27,G if j==int(t/2)%3 else W,510)
 else:
  label(640,163,'जनन   /   युग्मकों का संलयन?',39,Y)
  for j,rows in enumerate([['नहीं   •   अलैंगिक','विखंडन और मुकुलन','खंडन और पुनर्जनन','बीजाणु और कायिक प्रवर्धन'],['हाँ   •   लैंगिक','युग्मक → युग्मनज → भ्रूण','पुष्प • बीज और फल','मनुष्य • आरोपण और विकास']]):
   xx=341+596*j
   arrow(640,187,xx,245)
   rect(xx-263,254,526,293,D)
   for k,s in enumerate(rows):label(xx,310+k*64,s,27,G if k==0 else W)
 bottom(cap,p)

@functools.lru_cache(None)
def pose(k):
 im=Image.open('aman.webp').crop([(0,72,602,700),(608,72,1098,700)][k])
 b=io.BytesIO();im.save(b,format='PNG')
 return base64.b64encode(b.getvalue()).decode()
def teacher(k,p):
 dot(319,351,222+8*sin(t),D,'#23576b')
 w=(602 if k==0 else 490)*.76
 put(f'<image x="{319-w/2+10*ease(p*3)}" y="122" width="{w}" height="477" xlink:href="data:image/png;base64,{pose(k)}"/>')
def opening(p,cap):
 begin('RRB GROUP D    /    GENERAL SCIENCE','NCERT   •   10')
 teacher(0,p)
 label(893,209,'विज्ञान    /    अध्याय 7',31,G)
 label(893,322,'जीव जनन कैसे करते हैं?',56,Y,677)
 label(893,422,'20 PYQs    •    Group D  +  Technician',28,W,625)
 label(893,512,'अमन के साथ  |  हिंदी रिविज़न',25,M)
 bottom(cap,p)
fps=6
def captions(st,raw):
 import array,bisect
 words=st.split();n=len(words);z=[0]
 for w in words:z.append(z[-1]+3+len(w)+(4 if w.endswith(('।','?',',')) else 0))
 data=array.array('h',raw);dur=len(data)/24000
 power=[sum(abs(x) for x in data[j:j+1200:5]) for j in range(0,len(data),1200)]
 ends=[];ls=[];j=0
 while j<n:
  k=min(j+10,n)
  for m in range(j+4,k):
   if words[m].endswith(('।','?')):k=m+1;break
  if n-k<3:k=n
  ls.append(' '.join(words[j:k]));x=dur*z[k]/z[-1]
  if k<n:
   a0=int(x*20);a1=max(int((ends[-1] if ends else 0)*20)+8,a0-13);a2=min(len(power),a0+14)
   if a2>a1:x=min(range(a1,a2),key=lambda r:power[r]+1300*abs(r-a0))/20
  ends.append(x);j=k
 return lambda sec:ls[min(len(ls)-1,bisect.bisect(ends,sec))]
def scene(i,p,left,cap):
 if i==0 and p<.41:opening(p/.41,cap)
 elif i>=80:
  if i==82:recap(.83+.17*p,cap)
  else:
   j=next(k for b,k in ([(.29,0),(.41,2),(.54,3),(.65,4),(.74,5),(.82,6),(.9,7),(.95,8),(2,9)] if i==80 else [(.28,11),(.39,12),(.49,13),(.84,16),(2,17)]) if p<b)
   begin('रिविज़न    /    बिना विकल्प के जवाब दें','ACTIVE RECALL')
   group(36,170);art(j,(t%7)/7);end()
   label(938,175,'याद कीजिए',36,Y)
   for r,s in enumerate(wrap(cap,510,36)):label(938,285+56*r,s,36,W,520)
   bottom('अपना जवाब बोलिए    •    फिर मिलाइए',p)
 elif i%4==1:intro(i//4,p)
 elif i%4==2:question(i//4,p,left)
 else:teach(i//4,i%4==3,p,cap)
def part(args):
 global t
 i,factor=args
 f='clips/%02d.wav'%i
 import time
 for _ in range(900):
  if Path(f).exists():break
  time.sleep(1)
 raw=sp.check_output(['ffmpeg','-loglevel','error','-i',f,'-af',f'atempo={factor:.7f}','-f','s16le','-'])
 cap=captions(lines[i],raw)
 d=len(raw)/48000;cnt=math.ceil(d*fps)
 pad=18 if i<80 and i%4==2 else 24 if i==82 else 2
 count=cnt+pad
 stem='segments/%02d'%i
 Path(stem+'.pcm').write_bytes(raw.ljust(count*8000,b'\0'))
 enc=sp.Popen(['ffmpeg','-v','error','-y','-f','rawvideo','-pix_fmt','bgra','-s','1920x1080','-framerate',str(fps),'-i','-','-filter_threads','1','-vf','fps=24,format=yuv420p','-c:v','libx264','-threads','2','-preset','veryfast','-crf','19','-g','120',stem+'.mp4'],stdin=sp.PIPE)
 for k in range(count):
  t=k/fps;scene(i,min(1,t/d),(count-k)/fps,cap(t));enc.stdin.write(raster(finish(),1920))
 enc.stdin.close();assert enc.wait()==0
 print('Render',i,count,flush=True)
 return count
def main():
 from concurrent.futures import ProcessPoolExecutor
 Path('segments').mkdir(exist_ok=True);Path('out').mkdir(exist_ok=True)
 d=len(list(Path('clips').glob('*.wav')))
 factor=.9
 print('Clips ready',d,'Tempo',factor,flush=True)
 with ProcessPoolExecutor(max_workers=int(os.getenv('PARALLEL','2'))) as pool:
  counts=list(pool.map(part,[(i,factor) for i in range(83)]))
 with open('segments/list','w') as l,open('segments/full.pcm','wb') as audio,open('out/RRB-Chapters.txt','w') as ch:
  for i in range(83):
   print("file '%02d.mp4'"%i,file=l)
   audio.write(Path('segments/%02d.pcm'%i).read_bytes())
   if i%4==0:
    s=sum(counts[:i])//fps
    print('%02d:%02d  '%divmod(s,60)+('रिविज़न और माइंड मैप' if i==80 else ('जीव जनन कैसे करते हैं?  •  ' if i==0 else '')+cards[i//4]['title']),file=ch)
 out='out/Aman-RRB-Janan.mp4'
 sp.run(['ffmpeg','-v','error','-y','-f','concat','-safe','0','-i','segments/list','-f','s16le','-ar','24000','-ac','1','-i','segments/full.pcm','-c:v','copy','-af','aresample=48000,dynaudnorm=f=300:g=15:m=4:p=0.92','-c:a','aac','-b:a','112k','-movflags','+faststart',out],check=True)
 streams=json.loads(sp.check_output(['ffprobe','-v','error','-show_streams','-of','json',out]))['streams']
 assert len(streams)==2 and all(abs(float(s['duration'])-sum(counts)/fps)<.2 for s in streams)
 print('Verified Full',sum(counts)/fps,flush=True)
if __name__=='__main__':main()

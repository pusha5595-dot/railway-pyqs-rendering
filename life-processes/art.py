"""Original scalable classroom illustrations. All coordinates are in a 1280x720 frame."""
from math import sin,cos,pi,hypot
from html import escape
from pathlib import Path
FACTS=[s.split('|') for s in Path(__file__).with_name('takeaways.txt').read_text().strip().splitlines()]
if len(FACTS)!=30 or any(len(r)!=4 for r in FACTS):raise ValueError('Each scene requires 4 takeaways')
ink='#09182b'; panel='#102944'; pale='#f0f6ff'; dim='#adc7dc'
aqua='#5be3d3'; red='#ff8079'; blue='#72b7ff'; lime='#a4e879'; gold='#ffd078'; violet='#c0adff'
palette=[lime,gold,blue,red]
def text(x,y,t,n=24,c=pale,anchor='middle',bold=700,limit=None):
    t=str(t)
    if limit:
        units=sum(0 if 0x93a<=ord(ch)<=0x94d and ch not in 'ािी' else .3 if ch==' ' else .6 if ord(ch)>127 else .61 if ch.isupper() else .54 for ch in t)
        n=min(n,limit/max(1,units))
    return f'<text x="{x}" y="{y}" font-family="Noto Sans, Noto Sans Devanagari" font-weight="{bold}" font-size="{n:.1f}" text-anchor="{anchor}" fill="{c}">{escape(t)}</text>'
def rect(x,y,w,h,fill,r=14,stroke='none',sw=1):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}" rx="{r}"/>'
def oval(x,y,a,b,c,stroke='none',w=2):
    return f'<ellipse cx="{x}" cy="{y}" rx="{a}" ry="{b}" fill="{c}" stroke="{stroke}" stroke-width="{w}"/>'
def dot(x,y,r,c,stroke='none',w=2):return oval(x,y,r,r,c,stroke,w)
def path(d,c='none',w=3,f='none'):
    return f'<path d="{d}" stroke="{c}" stroke-width="{w}" fill="{f}" stroke-linecap="round" stroke-linejoin="round"/>'
def group(s,x=0,y=0,k=1,alpha=1):
    return f'<g transform="translate({x} {y}) scale({k})" opacity="{alpha}">{s}</g>'
def flow(pts,t,c=aqua,n=3,w=4,r=6):
    # Arrows point in the direction of travel, along the final path segment.
    q=list(zip(pts,pts[1:]));lens=[hypot(x-X,y-Y) for (x,y),(X,Y) in q]
    s=path('M'+' L'.join(f'{x},{y}' for x,y in pts),c,w)
    (x,y),(X,Y)=q[-1];dx=(X-x)/lens[-1];dy=(Y-y)/lens[-1]
    s+=path(f'M{X-dx*14+dy*8},{Y-dy*14-dx*8} L{X},{Y} L{X-dx*14-dy*8},{Y-dy*14+dx*8}',c,w)
    for i in range(n):
        u=((t*.34+i/n)%1)*sum(lens)
        for ((x,y),(X,Y)),l in zip(q,lens):
            if u<l:
                s+=dot(x+(X-x)*u/l,y+(Y-y)*u/l,r,c,ink,1);break
            u-=l
    return s
def tag(x,y,t,c=aqua,w=176,n=20):
    return rect(x-w/2,y-22,w,44,ink,13,c,1.6)+text(x,y+7,t,n,c,limit=w-14)
def block(x,y,h,b,c,w=236):
    return rect(x-w/2,y-42,w,84,'#173854',18,c,2.2)+text(x,y-6,h,24,c,limit=w-18)+text(x,y+23,b,18,pale,limit=w-18)
def rbc(x,y,k=1):
    return oval(x,y,23*k,16*k,red,'#ffb5a0',k*2)+oval(x,y,14*k,8*k,'#c24d61')
def leaf(x,y,k=1):
    return group(path('M0 0 Q-64 -97 97 -124 Q124 7 0 0Z','#a6ec88',3,'url(#leaf)')+path('M-18 22 Q30 -38 80 -103 M20 -24L10 -64 M34 -42L73 -49 M49 -63L44 -89','#bcf79f',3),x,y,k)
def sun(x,y,t):
    s=dot(x,y,55,'#514232')+dot(x,y,37,'url(#sun)')
    for i in range(12):
        a=i*pi/6+t*.19
        s+=path(f'M{x+cos(a)*48} {y+sin(a)*48}l{cos(a)*16} {sin(a)*16}',gold,5)
    return s
def root(w,h,s):
    defs=''
    for name,a,b in [('leaf','#75cf65','#127b62'),('sun','#fff5b0','#ffae48'),('water','#63cdf5','#245fc4'),('tissue','#fa9c8f','#b63e5e'),('bg','#112d47','#09182b')]:
        defs+=f'<linearGradient id="{name}" x2="0.85" y2="1"><stop stop-color="{a}"/><stop offset="1" stop-color="{b}"/></linearGradient>'
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><defs>{defs}</defs>'+s+'</svg>'
def network(t,i,labels,center):
    s=''
    for j,((x,y),lab,c) in enumerate(zip([(164,93),(606,93),(164,357),(606,357)],labels,palette)):
        dx=1 if x>385 else -1;dy=1 if y>225 else -1
        s+=group(flow([(385+dx*84,225+dy*28),(385+dx*145,225+dy*47),(x,225+dy*87)],t,c,2,4,5)+block(x,y,*lab,c,266),alpha=1 if j<=i else .38)
    s+=dot(385,225,86+4*sin(t*2),ink,aqua,2)+text(385,220,center[0],25,pale,limit=154)+text(385,251,center[1],23,aqua,limit=142)
    return s
def scene(kind,t,i,num,p):
    a=sin(t*2.2);b=(1-cos(t*1.7))/2;u=(t*.28)%1
    s=''
    if kind=='map':
        s=network(t,i,[('Nutrition','पोषक पदार्थ'),('Respiration','ATP • ऊर्जा'),('Transportation','रक्त / पादप ऊतक'),('Excretion','उपापचयी अपशिष्ट')],('Life','Processes'))
    elif kind=='diffuse':
        s=oval(173,221,106+5*a,136,'#164761',aqua,4)+dot(185,220,33,'#237b8c',aqua)
        for j in range(5):
            y=130+43*j;s+=flow([(20,y),(110,y)],t+j*.35,blue,1,2)
        for j in range(5):
            for k in range(5):
                x=429+j*61;y=90+k*63
                s+=dot(x,y,29,'#20516a',aqua if j*k==0 or max(j,k)==4 else '#427c95')+dot(x+3*a,y,11,'#133752')
        s+=flow([(334,212),(447,212)],t,blue,2)+tag(170,405,'Short distance',aqua,216)+tag(552,405,'Inner cells',gold,208)
    elif kind=='leaf':
        s=sun(115,86,t)+leaf(324,307,2)+flow([(157,135),(297,209)],t,gold)+flow([(643,125),(510,187)],t,blue)+flow([(309,408),(364,311)],t,aqua)
        s+=tag(152,197,'Light',gold,104)+tag(670,99,'CO₂',blue,94)+tag(240,394,'H₂O',aqua,92)
        if i>=2:s+=flow([(514,231),(658,248)],t,red)+tag(687,291,'O₂',red,84)
        if i==3:s+=tag(507,361,'Glucose → Starch',lime,243)
        else:s+=tag(456,271,'Chlorophyll',lime,164)
    elif kind=='stoma':
        night=num==16 and i>=2;gap=11+35*b if num==4 and i in [0,1,3] else 40
        if num==4 and i==3:gap=8+10*b
        for j in range(5):
            for k in range(3):
                s+=rect(88+j*120,58+k*107,118,105,'#163c46',28,'#235757',2)
        s+=oval(385,219,160,188,ink)
        for d in [-1,1]:
            x=385+d*gap
            s+=path(f'M{385+d*12} 70 C{385+d*194} 50 {385+d*194} 392 {385+d*12} 368 Q{385+d*1} 333 {x} 278 Q{x+d*27} 220 {x} 155 Q{385+d*3} 96 {385+d*12} 70Z',lime,3,'url(#leaf)')
            for j in range(6):s+=dot(385+d*(74+33*sin(j*pi/5)),110+j*44,7,'#195741')
        s+=tag(123,196,'Guard cell',lime,155)+path('M201 196L267 212',lime,2)
        if i==0 and num==4:s+=tag(555,410,'Stomatal pore',aqua,212)+path('M453 402L385 234',aqua,2)
        else:
            s+=flow([(370,27),(370,388)],t,blue,5)+flow([(400,388),(400,27)],t+.7,gold,5)+tag(295,26,'O₂' if night else 'CO₂',blue,88)+tag(479,27,'CO₂' if night else 'O₂',gold,88)
            if num==16:s+=tag(638,211,'Night' if night else 'Day',violet,120)
            else:s+=tag(630,204,'H₂O vapour',aqua,165)+flow([(431,251),(622,239)],t,aqua)
    elif kind=='test':
        for j,x in enumerate([133,390,636]):
            s+=oval(x,194,88,137,['#4fa55b','#d5c795','#262957'][j],pale,3)
            s+=path(f'M{x-77},148 q45 -77 86 -15 t65 63 q-57 39 -125 15Z','none',0,['#e4d795','#ece0bb','#ddb877'][j])
            s+=path(f'M{x} 95v256',ink,2)+tag(x,395,['Variegated','Decolourised','Starch test'][j],palette[j],218)
        for x in (230,485):s+=flow([(x,200),(x+57,200)],t,gold,1)
        s+=dot(632,35+u*102,9,gold)
        if i==3:
            s=''
            for j,x in enumerate([205,565]):
                s+=path(f'M{x-126} 337V145a126 105 0 0 1 252 0V337Z',dim,4,'#12334c')
                s+=rect(x-136,334,272,8,pale,2)+rect(x-44,274,88,56,'#b86548',9)+path(f'M{x} 271V170',lime,7)+leaf(x,204,.75)
                s+=tag(x,393,'CO₂ absorbed' if j==0 else 'Control • CO₂' ,gold if not j else lime,236)
                if not j:s+=tag(x-77,290,'KOH',aqua,83,17)
                else:s+=flow([(x-106,169),(x-16,186)],t,aqua)
                s+=text(x,107,'Less starch' if not j else 'Starch forms',22)

    elif kind=='amoeba':
        z=50*b
        s=path(f'M425 121 Q520 9 {626+z} 95 Q680 129 546 135 Q{390-z} 221 551 291 Q700 300 622 345 Q539 409 411 335 C299 312 205 443 130 315 Q38 238 155 169 Q193 67 308 92Z',aqua,5,'#166678')
        s+=dot(244,213,55,'#11516a',aqua,3)+dot(236,206,26,'#1d8791')
        x=613-253*(b if i<2 else 1);s+=dot(x,215,20,gold)
        if i>=2 or b>.75:s+=dot(x,215,44+4*a,'none',pale,3)
        s+=tag(193,389,'Nucleus',aqua,150)+path('M193 364L221 260',aqua,2)+tag(490,41,'Pseudopodia',lime,215)+path('M560 62L609 94',lime,2)+tag(600,242,'Food',gold,104)
    elif kind in ['gut','stomach']:
        if kind=='gut':
            s=path('M240 68 Q300 40 344 68 L344 205 Q404 165 428 216 C467 300 370 316 322 282 Q290 252 318 199 L318 90H240Z',red,4,'url(#tissue)')
            s+=path('M332 280Q481 300 471 337H275Q225 360 290 368H470Q520 396 433 406H291','#ffbc8b',22)
            s+=path('M126 191Q124 139 303 183Q270 241 128 235Z',red,3,'#983a42')+tag(205,208,'Liver',pale,101,17)
            s+=path('M390 299Q461 274 533 307Q453 333 390 315Z',gold,3,'#936e40')+tag(641,312,'Pancreas',gold,145,17)+path('M565 311L525 311',gold,2)
            s+=flow([(250,76),(331,76),(331,198),(378,238)],t,gold,2,5,9)
            for x,y,k,xx in [(142,75,'Mouth',240),(534,145,'Oesophagus',350),(563,247,'Stomach',426),(132,368,'Small intestine',257)]:
                s+=path(f'M{x} {y}H{xx}',dim,2)+tag(x,y,k,pale,196)
        else:
            s=path('M245 31 L313 31 Q295 150 389 97 C673 2 597 406 370 382 Q293 377 269 342 Q216 295 203 381L147 381 Q134 224 285 275 Q365 286 316 212 Q242 183 245 31Z','#ff887d',8,'url(#tissue)')
            s+=path('M266 42Q254 159 331 172C350 162 455 63 514 151Q600 307 384 351Q268 275 212 308',gold,9)
            for j in range(15):s+=dot(433+76*cos(j*7+t),236+67*sin(j*9+t*1.2),7+j%5,'#ffb988')
            for j,(y,label) in enumerate([(122,'Mucus'),(213,'HCl'),(303,'Pepsin')]):s+=path(f'M502 {y+30} L580 {y}',pale,2)+tag(647,y,label,[gold,aqua,lime][j],138)
            s+=tag(169,416,'Small intestine',red,206)
    elif kind=='fat':
        s=dot(130,209,80+4*a,'url(#sun)',gold,3)+tag(130,363,'Fat droplet',gold,195)
        for j in range(9):
            s+=dot(379+62*cos(2*pi*j/9+t*.25),209+82*sin(2*pi*j/9+t*.25),21,gold)+dot(633+65*cos(j*4+t*.6),213+97*sin(j*6.9+t*.5),9,lime)
        s+=flow([(226,207),(289,207)],t,aqua,1)+flow([(476,207),(538,207)],t,aqua,1)+tag(382,363,'Small droplets',gold,205)+tag(625,363,'Products',lime,182)
        s+=text(258,63,'Bile salts',24,aqua)+text(511,63,'Lipase',24,aqua)
    elif kind=='villi':
        for j in range(4):
            x=78+j*155
            s+=path(f'M{x} 349q30 2 30 -122v-76c0 -118 99 -118 99 0v82q0 116 26 116',gold,5,'#604e45')
            s+=path(f'M{x+51} 340V157q23 -81 56 0V340',red,10)+flow([(x+78,151),(x+78,351)],t+j,lime,4,7)
            for q in range(3):s+=dot(x+12+25*u,122+q*68,6,aqua)
        s+=tag(207,400,'Blood capillaries',red,229)+tag(548,400,'Lacteal • lymph',lime,225)+text(386,41,'Villi  •  अधिक सतह',25)
    elif kind=='paths':
        s=block(380,59,'Glucose','6 C',gold,200)+flow([(380,102),(380,148)],t,gold,1)+block(380,192,'2 × Pyruvate','3 C each • Cytoplasm',aqua,266)
        for j,(x,h,d,c) in enumerate([(137,'Yeast','Ethanol + CO₂',violet),(380,'Muscle','Lactic acid',red),(625,'Mitochondria','CO₂ + H₂O',blue)]):
            lit=(num==11 and j==2 or num==12 and (i==0 or j==i-1))
            s+=group(flow([(380,238),(x,289),(x,327)],t,c,2)+block(x,373,h,d,c,216)+tag(x,298,['No O₂','Low O₂','With O₂'][j],c,125,17),alpha=1 if lit else .43)
    elif kind=='lung':
        # Synchronise airflow with changes in thoracic volume.
        z=b
        exhale=sin(t*1.7)<0
        if num==14 and i in (0,1,2):
            exhale=(i==2)
            z=(1+(-1 if not exhale else 1)*cos(pi*((t*.42)%1)))/2
        for d in [-1,1]:
            x=385+d*24
            s+=path(f'M{x} 140 C{x+d*64} 25 {x+d*(181+15*z)} 187 {x+d*(158+30*z)} {305+20*z} Q{x+d*149} {379+23*z} {x} 301Z','#ff9e96',4,'url(#tissue)')
            for j in range(5):
                X=x+d*(61+14*j);Y=169+j*29
                s+=path(f'M385 134L{X} {Y}', '#f8d7be',7)+dot(X,Y,9+2*z,'#ffd1be')
            pts=[(385,25),(385,136),(x+74*d,239)]
            s+=flow(pts[::-1] if exhale else pts,t,aqua,4,5)
        for j in range(6):s+=rect(367,43+j*14,36,7,dim,3)
        s+=path(f'M144 393Q385 {251+125*z} 626 393',gold,11)+tag(385,415,'Diaphragm',gold,188)
        s+=tag(202,48,'Trachea',aqua,146)+path('M277 48L359 48',aqua,2)+tag(623,111,'Bronchi',aqua,144)+path('M550 111L426 170',aqua,2)
    elif kind=='alveoli':
        s=path('M324 28V81 C94 144 175 296 380 291 C603 301 650 130 445 81 V28', '#ffb0a1',10,'#6c4954')
        s+=text(385,129,'Alveolus',30)+text(385,161,'वायु कूपिका',23,'#ffd0b0')
        s+=rect(34,310,700,88,'#4b263f',43,red,4)
        for j in range(7):s+=rbc(80+(j*91+t*46)%610,355+sin(t*2+j)*8,.92)
        s+=flow([(317,201),(317,342)],t,aqua,3,5,7)+flow([(463,342),(463,201)],t,gold,3,5,7)
        s+=tag(245,222,'O₂',aqua,86)+tag(534,222,'CO₂',gold,91)+text(390,438,'Blood capillary  •  रक्त केशिका',23,red)
        for j in range(12):s+=dot(375+131*cos(j*2.4+t*.5),193+61*sin(j*4.7+t),4,'#eabdb8')
    elif kind=='blood':
        s=rect(31,81,708,269,'#672d44',116,red,6)
        for j in range(17):s+=rbc(119+(j*107+t*51)%523,134+(j*51)%162+8*sin(t+j),1.17)
        s+=dot(311+7*a,217,51,pale,violet,4)+dot(301+7*a,211,24,'#725b9a')+dot(330+7*a,229,18,'#725b9a')
        for j in range(10):s+=dot(517+27*cos(j*1.8+t),191+33*sin(j*.8+t),6,gold)
        for x,y,name,c,X,Y in [(127,44,'Plasma',pale,136,168),(523,44,'Platelets',gold,521,185),(283,408,'White cell',violet,307,247),(583,408,'Red cells',red,542,301)]:
            s+=path(f'M{x} {y}L{X} {Y}',c,2)+tag(x,y,name,c,169)
    elif kind=='heart':
        # Diagrammatic double circulation. Anatomical right appears on viewer left.
        s=tag(385,41,'Lungs  •  फेफड़े',aqua,238)+tag(385,409,'Body  •  शरीर',gold,238)
        loops=[([(265,409),(82,409),(82,152),(225,152)],blue), ([(287,309),(287,342),(162,342),(162,41),(264,41)],blue), ([(507,41),(690,41),(690,152),(540,152)],red), ([(480,309),(480,342),(606,342),(606,409),(507,409)],red)]
        for j,(pts,c) in enumerate(loops):s+=group(flow(pts,t,c,5,5,7),alpha=1 if num==18 or j==i else .51)
        for k,(x,c,lab) in enumerate([(293,blue,'Right'),(478,red,'Left')]):
            s+=text(x,97,lab,22,c)
            pulse=sin(t*5-.7)
            for j,word in enumerate(['Atrium','Ventricle']):
                yy=152+j*111
                s+=rect(x-67,yy-39,134,78,('#224e84' if not k else '#793848'),26,c,3+(4 if j*k else 0)+pulse)
                s+=text(x,yy+8,word,24)
            s+=flow([(x,193),(x,221)],t,c,1,4,4)
        s+=path('M385 112V312',dim,5)
        for x,y,l,c in [(95,111,'Vena cava',blue),(99,382,'Pulm. artery',blue),(665,99,'Pulm. veins',red),(659,372,'Aorta',red)]:
            s+=tag(x,y,l,c,162,17)
    elif kind in ('vessel','lymph'):
        s+=rect(45,49,674,85,'#682f42',40,red,11)+flow([(98,93),(663,93)],t,red,6,4,8)
        s+=rect(45,321,674,78,'#214a71',40,blue,4)+flow([(661,360),(99,360)],t,blue,6,4,8)
        for j in range(4):
            x=215+j*106
            s+=path(f'M{x} 139 Q{x-87} 233 {x} 320',red,4)+dot(x,211+7*sin(t+j),26,'#24516b',aqua,3)+dot(x,211+7*sin(t+j),9,dim)
        s+=text(379,30,'Artery  •  धमनी',20,red)+text(384,435,'Vein  •  शिरा',21,blue)
        if kind=='lymph':s+=flow([(216,248),(216,275),(648,275),(648,318)],t,lime,6)+tag(566,236,'Lymph',lime,142)
        else:s+=tag(381,275,'Capillaries',pale,165)+path('M204 323L188 345M204 396L188 378M490 323L474 345M490 396L474 378',pale,5)
    elif kind=='compare':
        for j,(x,k,name) in enumerate([(140,2,'Fish'),(385,3,'Frog'),(630,4,'Human')]):
            s+=text(x,73,name,27,palette[j])
            for row in range(2):
                parts=1 if k==2 or (k==3 and row==1) else 2
                for z in range(parts):
                    xx=x-88+z*92
                    s+=rect(xx,105+row*101,176 if parts==1 else 84,94,('#2f6291' if not z else '#8f434d') if k!=3 or not row else '#735491',22,pale,2+sin(t*4))
            s+=tag(x,359,str(k)+' chambers',palette[j],205)
    elif kind in ['plant','waste']:
        s+=path('M61 346H704','#b69370',6)+rect(365,109,42,245,'#3d8c67',8)
        for j in range(7):s+=path(f'M386 342Q{314+j*25} 400 {163+j*75} 431','#bd9a6c',7)
        s+=leaf(405,155,1.12)+leaf(400,317,.88)+'<g transform="translate(370 215) scale(-1 1)">'+leaf(0,0,1.25)+'</g>'
        if kind=='waste':
            s+=flow([(517,115),(640,59)],t,aqua,3)+tag(666,104,'O₂ / H₂O',aqua,154)+group(leaf(0,0,.43),193+21*a,151+u*187,1,1-u*.7)+tag(130,365,'Leaf fall',gold,135)
            s+=tag(557,306,'Gums & resins',gold,190)+dot(395,285+17*b,13,gold)
        else:
            s+=flow([(235,411),(374,353),(374,136),(304,114)],t,blue,6,5,6)+tag(126,242,'Xylem • H₂O',blue,195)
            if num==23:
                s+=flow([(249,105),(131,59)],t,aqua,3)+tag(137,123,'Water vapour',aqua,193)+tag(523,370,'Root pressure',gold,190)
            else:
                s+=flow([(462,97),(398,153),(398,349),(551,403)],t,gold,5,4,6)+flow([(398,206),(398,71)],t+.5,gold,3,4,5)+tag(583,194,'Phloem • Sucrose',gold,225)+tag(517,368,'Sink',gold,105)
    elif kind=='kidney':
        for d in [-1,1]:
            x=385+149*d
            s+='<g transform="translate(%d 128) scale(%d 1)">'%(x,d)+path('M-25 -15 C-100 -96 34 -130 65 -43 C121 98 -45 124 -36 57 Q-5 19 -25 -15Z',red,5,'url(#tissue)')+'</g>'
            s+=flow([(x-d*26,146),(x-d*40,246),(385+d*34,330)],t,gold,3,5)
            s+=path(f'M376 23V103H{x-33*d}',red,9)+path(f'M394 23V129H{x-33*d}',blue,9)
        s+=oval(385,340,72+3*a,45+2*a,'#a26c52',gold,4)+flow([(385,385),(385,430)],t,gold,1,6)
        for x,y,k,X,Y in [(116,41,'Kidney',199,94),(628,257,'Ureter',487,254),(582,346,'Bladder',458,345),(230,414,'Urethra',380,416)]:
            s+=path(f'M{x} {y}L{X} {Y}',dim,2)+tag(x,y,k,pale,156)
    elif kind=='nephron':
        s=path('M82 103C43 252 289 268 268 109','#efaa67',15)+path('M30 78L112 131Q174 220 217 139Q205 70 119 159Q98 70 209 107L298 45H565Q682 45 683 122V412',red,11)
        for j in range(6):s+=oval(170+32*cos(j*1.2),137+19*sin(j*1.2),28,21,'none',red,5)
        pts=[(176,224),(176,271),(313,271),(313,382),(425,382),(425,132),(566,132),(566,414)]
        s+=path('M'+' L'.join(f'{x},{y}' for x,y in pts),'#815538',29)+flow(pts,t,gold,10,6,7)
        s+=flow([(175,148),(175,216)],t,aqua,2)
        for j in range(3):
            y=188+j*77;s+=flow([(581,y),(666,y)],t+j,lime,2,4,5)
        s+=tag(150,37,'Glomerulus',red,180)+tag(148,332,'Bowman’s capsule',gold,242)+path('M118 308L91 173',gold,2)+tag(444,87,'Tubule',gold,143)+tag(655,43,'Blood',red,112)
        s+=text(565,442,'Urine',21,gold)+text(632,396,'Return',17,lime)
    elif kind=='dialysis':
        s=rect(61,65,647,135,'#5c2c47',34)+rect(61,235,647,135,'#144d5d',34)
        for j in range(7):s+=rbc(123+(j*79+41*t)%521,130+22*sin(j+t),1.1)
        for j in range(14):s+=rect(69+46*j,210,32,13,pale,4)
        for j in range(7):s+=flow([(108+92*j,161),(108+92*j,312)],t+j,gold,1,2,6)
        s+=text(387,44,'Blood  •  रक्त',23,red)+text(384,408,'Dialysis fluid',25,aqua)+tag(393,217,'Membrane',pale,156)
    elif kind=='recall':
        labels=[('Fat','पित्त लवण + लाइपेज'),('Heart','दो परिपथ'),('Plants','जाइलम / फ्लोएम'),('Exchange','कूपिका / नेफ्रॉन')]
        s=network(t,i,[(h,d if j<i or j==i and p>.38 else '?') for j,(h,d) in enumerate(labels)],('Recall',f'{i+1} / 4'))
    else:raise ValueError(kind)
    if num==16 and i==3:
        s=path('M568 221L710 98Q681 228 705 352Z',blue,4,'#27799b')
        s+=path('M65 213Q284 -26 575 208Q594 245 533 257Q245 461 65 244L117 232Z',aqua,4,'#266784')
        s+=dot(171,185,16,pale)+dot(169,187,9,ink)
        s+=path('M241 128Q337 218 244 307M259 125Q355 222 260 315M277 123Q372 224 276 323',red,8)
        s+=flow([(32,232),(161,232),(276,229),(307,335)],t,blue,6,5)
        s+=tag(234,54,'Gills',red,131)+path('M235 78L260 133',red,3)+tag(347,385,'Water leaves',blue,176)+tag(512,60,'Dissolved O₂',aqua,204)
    return s
SECTIONS={1:'Life processes',3:'Nutrition',11:'Respiration',17:'Transportation',25:'Excretion',29:'Rapid recall'}
def frame(row,t,i,p,showcase=False):
    num,kind,title,beats=row
    sec=max(n for n in SECTIONS if n<=num); col={1:aqua,3:lime,11:gold,17:blue,25:red,29:violet}[sec]
    s=rect(0,0,1280,720,'url(#bg)',0)
    s+=text(45,52,'SCIENCE    /    CLASS 10     +     CH 05',19,dim,'start')
    s+=text(1234,52,SECTIONS[sec].upper()+'     /     '+str(num).zfill(2),20,col,'end')
    s+=text(43,123,title,45,pale,'start',limit=1186)
    s+=rect(32,161,785,471,'#0a2036',26,'#24465e',2)
    for x in range(62,810,38):
        for y in range(186,624,38):s+=dot(x,y,1.05,'#234059')
    s+=group(scene(kind,t,i,num,p),40,169)
    for j,(heading,_) in enumerate(beats):
        y=168+j*115
        active=j==i
        s+=rect(841,y,407,99,'#193c53' if active else '#10263d',19,col if active else '#203950',2)
        s+=dot(880,y+50,21,col if active else '#1e3b55')+text(880,y+57,str(j+1),20,ink if active else dim)
        show=active and (num!=29 or p>.38)
        s+=text(919,y+(41 if show else 59),heading,27,pale if active else dim,'start',limit=302)
        if show:
            s+=group(text(919,y+74,FACTS[num-1][j],21,col,'start',500,303),alpha=min(1,p*15))
        if active:s+=rect(922,y+89,288*min(1,p),3,col,1)
    s+=text(42,685,'LIFE PROCESSES    /    जैव प्रक्रम',19,pale,'start')
    for j in range(30):s+=rect(470+j*25.5,672,21,7,col if j<num else '#36546a',3)
    return root(1280,720,s)

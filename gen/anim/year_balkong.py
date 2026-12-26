import math, os, sys, json, subprocess, wave
import numpy as np, cairosvg
from lib_anim import *
SRC,OUT=sys.argv[1],sys.argv[2]; os.makedirs(OUT,exist_ok=True)
def dur(p):
    return float(subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',p],capture_output=True,text=True).stdout)
lines=sorted(f for f in os.listdir(os.path.join(SRC,'tts')) if f.endswith('.mp3'))
LEAD,GAP,TAIL=0.15,0.2,0.9
starts=[];ds=[];t=LEAD
for f in lines:
    d=dur(os.path.join(SRC,'tts',f)); starts.append(t); ds.append(d); t+=d+GAP
TOTAL=t-GAP+TAIL
inputs=[];filt=[]
for i,f in enumerate(lines):
    inputs+=['-i',os.path.join(SRC,'tts',f)]; ms=int(starts[i]*1000)
    filt.append(f'[{i}:a]aresample=44100,adelay={ms}|{ms}[a{i}]')
filt.append(''.join(f'[a{i}]' for i in range(len(lines)))+f'amix=inputs={len(lines)}:normalize=0,apad=whole_dur={TOTAL}[out]')
subprocess.run(['ffmpeg','-v','error','-y',*inputs,'-filter_complex',';'.join(filt),'-map','[out]','-ac','1','-t',str(TOTAL),os.path.join(OUT,'voice.wav')],check=True)
w=wave.open(os.path.join(OUT,'voice.wav'));sr=w.getframerate()
a=np.frombuffer(w.readframes(w.getnframes()),dtype=np.int16).astype(np.float32)/32768
N=int(TOTAL*FPS);spf=sr//FPS
rms=np.array([np.sqrt(np.mean(a[i*spf:(i+1)*spf]**2)) if i*spf<len(a) else 0 for i in range(N)])
ref=np.percentile(rms[rms>0.01],90) if (rms>0.01).any() else 1
rms=np.clip(rms/ref,0,1)
def scene(t):
    for i in range(len(starts)-1,-1,-1):
        if t>=starts[i]-0.05: return i,t-starts[i]
    return 0,t

def print_(x,y,ang,col,sc=1,op=1):
    g=f'<g transform="translate({x},{y}) rotate({ang}) scale({sc})" opacity="{op}">'
    g+=f'<path d="M0,-40 C28,-40 36,-10 32,15 C28,40 12,50 0,50 C-14,50 -30,40 -30,12 C-30,-15 -24,-40 0,-40 Z" fill="{col}"/>'
    for (dx,dy,r) in [(-22,-58,9),(-7,-66,10),(9,-66,9),(23,-58,8),(33,-45,7)]:
        g+=f'<circle cx="{dx}" cy="{dy}" r="{r}" fill="{col}"/>'
    return g+'</g>'

def earth(x,y,r,t,blink):
    g=f'<g transform="translate({x},{y})"><defs><clipPath id="ec"><circle r="{r}"/></clipPath></defs>'
    g+=f'<circle r="{r+28}" fill="{LIME}" opacity="0.25"/>'
    g+=f'<circle r="{r}" fill="#3DA5D9"/><g clip-path="url(#ec)">'
    s=r/150
    g+=f'<g transform="scale({s})"><path d="M-160,-60 C-120,-90 -70,-70 -60,-30 C-50,10 -100,30 -90,70 C-80,110 -130,120 -170,100 Z" fill="#6CC46C"/><path d="M60,-110 C110,-120 170,-80 165,-20 C120,-30 100,10 70,0 C40,-10 30,-80 60,-110 Z" fill="#6CC46C"/><path d="M20,120 C60,100 120,120 130,170 L20,190 Z" fill="#6CC46C"/></g></g>'
    g+=f'<circle r="{r}" fill="none" stroke="{INK}" stroke-width="9"/>'
    g+=eyes(-r*0.25,r*0.25,-r*0.05,r*0.1,blink)+cheeks(-r*0.45,r*0.45,r*0.18,r*0.08)+mouth(0,r*0.22,r*0.22,0)
    return g+'</g>'

def heart(x,y,sc,op):
    return f'<g transform="translate({x},{y}) scale({sc})" opacity="{op}"><path d="M0,30 C-40,0 -45,-30 -22,-38 C-8,-42 0,-30 0,-22 C0,-30 8,-42 22,-38 C45,-30 40,0 0,30 Z" fill="#FF7A8A" stroke="{INK}" stroke-width="4"/></g>'

def icon2(kind,x,y,sc):
    g=f'<g transform="translate({x},{y}) scale({sc})"><circle r="95" fill="#fff" stroke="{INK}" stroke-width="7"/>'
    if kind=="tree":
        g+=f'<rect x="-9" y="10" width="18" height="45" fill="#8B5A2B" stroke="{INK}" stroke-width="4"/><circle cx="0" cy="-15" r="38" fill="{GREEN}" stroke="{INK}" stroke-width="5"/><circle cx="-28" cy="5" r="24" fill="{GREEN}" stroke="{INK}" stroke-width="5"/><circle cx="28" cy="5" r="24" fill="{GREEN}" stroke="{INK}" stroke-width="5"/>'
    elif kind=="bike":
        g+=f'<circle cx="-35" cy="20" r="24" fill="none" stroke="{INK}" stroke-width="7"/><circle cx="35" cy="20" r="24" fill="none" stroke="{INK}" stroke-width="7"/><path d="M-35,20 L-8,-15 L25,-15 L35,20 M-8,-15 L5,20 L25,-15 M-14,-28 L0,-28 M25,-15 L20,-32 L32,-32" fill="none" stroke="#2E8B57" stroke-width="7" stroke-linecap="round" stroke-linejoin="round"/>'
    else:
        g+=f'<path d="M-18,-40 L-18,-52 L18,-52 L18,-40" fill="none" stroke="{INK}" stroke-width="7"/><rect x="-45" y="-40" width="90" height="95" rx="14" fill="#F4A340" stroke="{INK}" stroke-width="6"/><path d="M-15,25 C-10,-5 20,-10 28,-2 C20,25 0,32 -15,25 Z" fill="{LIME}" stroke="{INK}" stroke-width="4"/>'
    return g+'</g>'

def sparkle(x,y,sc,rot):
    return f'<g transform="translate({x},{y}) rotate({rot}) scale({sc})"><path d="M0,-30 L7,-7 L30,0 L7,7 L0,30 L-7,7 L-30,0 L-7,-7 Z" fill="{LIME}" stroke="{INK}" stroke-width="3"/></g>'


def bez(p0,p1,p2,p3,q):
    u=1-q
    return tuple(u**3*a+3*u*u*q*b+3*u*q*q*c+q**3*d for a,b,c,d in zip(p0,p1,p2,p3))
def fpath(p):
    q=p*p*(3-2*p)
    x,y=bez((330,1040),(980,1120),(80,1380),(540,1640),q)
    scl=0.18+1.17*((y-1040)/600)**1.3
    return x,y,scl
def MEADOW(op):
    g=f'<g opacity="{op}"><path d="M0,1030 C300,995 780,995 1080,1030 L1080,1920 L0,1920 Z" fill="#A8DB95"/>'
    pts=[bez((330,1040),(980,1120),(80,1380),(540,1640),i/40) for i in range(41)]
    left=[];right=[]
    for (x,y) in pts:
        w=8+110*((y-1040)/600)**1.3
        left.append(f'{x-w:.0f},{y:.0f}'); right.append(f'{x+w:.0f},{y:.0f}')
    g+='<polygon points="'+' '.join(left+right[::-1])+'" fill="#E9DDB8" opacity="0.9"/>'
    for (x,y,sc) in [(150,1120,0.5),(900,1090,0.4),(980,1400,0.9),(90,1550,1.0)]:
        g+=f'<g transform="translate({x},{y}) scale({sc})"><rect x="-10" y="0" width="20" height="60" fill="#8B5A2B"/><circle cy="-20" r="55" fill="#2E8B57" stroke="#1E2B22" stroke-width="6"/></g>'
    return g+'</g>'


def icon3(kind,x,y,sc):
    g=f'<g transform="translate({x},{y}) scale({sc})"><circle r="95" fill="#fff" stroke="{INK}" stroke-width="7"/>'
    if kind=="train":
        g+=f'<rect x="-45" y="-50" width="90" height="85" rx="18" fill="#3DA5D9" stroke="{INK}" stroke-width="6"/><rect x="-32" y="-38" width="64" height="30" rx="6" fill="#DDF1FA" stroke="{INK}" stroke-width="4"/><circle cx="-22" cy="15" r="8" fill="#FFE27A" stroke="{INK}" stroke-width="3"/><circle cx="22" cy="15" r="8" fill="#FFE27A" stroke="{INK}" stroke-width="3"/><path d="M-30,35 L-42,58 M30,35 L42,58" stroke="{INK}" stroke-width="6" stroke-linecap="round"/>'
    elif kind=="tumbler":
        g+=f'<rect x="-30" y="-55" width="60" height="18" rx="6" fill="{DGREEN}" stroke="{INK}" stroke-width="5"/><path d="M-28,-37 L28,-37 L22,58 L-22,58 Z" fill="{GREEN}" stroke="{INK}" stroke-width="6" stroke-linejoin="round"/><path d="M-12,0 C-8,-20 14,-22 18,-14 C12,6 -2,10 -12,0 Z" fill="{LIME}" stroke="{INK}" stroke-width="3"/>'
    else:
        g+=f'<path d="M-22,-30 C-22,-62 22,-62 22,-30" fill="none" stroke="{INK}" stroke-width="7"/><path d="M-50,-30 L50,-30 L42,58 L-42,58 Z" fill="#F2E2B8" stroke="{INK}" stroke-width="6" stroke-linejoin="round"/><path d="M-14,20 C-10,-5 18,-8 24,0 C18,22 0,28 -14,20 Z" fill="{GREEN}"/>'
    return g+'</g>'

def firework(x,y,ph,col):
    if ph<=0 or ph>=1: return ''
    g=''
    for k in range(10):
        a=math.radians(k*36); r=30+150*ease(ph)
        g+=f'<circle cx="{x+r*math.cos(a):.1f}" cy="{y+r*math.sin(a):.1f}" r="{18*(1-ph)+5}" fill="{col}" opacity="{1-ph}"/>'
    return g


from PIL import Image, ImageDraw, ImageFont
_FC={}
def _font(sz):
    if sz not in _FC: _FC[sz]=ImageFont.truetype('/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc',sz,index=1)
    return _FC[sz]
_IC={}
def subimg(text,size):
    key=(text,size)
    if key in _IC: return _IC[key]
    parts=[];cur='';
    for ch in text:
        if ch in '[]':
            parts.append((cur,ch==']')); cur=''; continue
        cur+=ch
    parts.append((cur,False))
    f=_font(size); sw=max(3,int(size*0.13))
    widths=[f.getlength(p) for p,_ in parts]
    W_=int(sum(widths))+sw*4; H_=int(size*1.5)+sw*2
    im=Image.new('RGBA',(W_,H_),(0,0,0,0)); d=ImageDraw.Draw(im)
    x=sw*2
    for (p,h),w in zip(parts,widths):
        if p: d.text((x,sw),p,font=f,fill=(200,240,60,255) if h else (255,255,255,255),stroke_width=sw,stroke_fill=(30,43,34,255))
        x+=w
    _IC[key]=im
    return im
def subline(y,text,size,op=1,sc=1):
    return (y,text,size,op,sc)
SUBS=[[ (0,"2026년, 내 [탄소발자국]은 얼마나?") ],
      [ (0,"관광 = 전 세계 온실가스의 [약 8%]") ],
      [ (0,"기차 타면 [하나]"),(1,"텀블러 챙기면 [둘]"),(2,"장바구니 쓰면 [셋]!") ],
      [ (0,"2027년엔 [같이 줄여요!]") ],
      [ (0,"팔로우하고 [댓글로 약속!]") ]]
def overlay(sc,lt,L):
    g=[subline(235,"발콩이의 연말 점검",58),subline(330,"[2026] 내 탄소발자국은?",76)]
    items=SUBS[sc]
    if sc==2:
        idx=0
        for k,(j,tx) in enumerate(items):
            if lt>=0.25+j*(L-0.6)/3: idx=k
        tx=items[idx][1]; t0=0.25+idx*(L-0.6)/3 if idx else 0
    else:
        tx=items[0][1]; t0=0
    e=pop((lt-t0)/0.3)
    g.append(subline(1050,tx,66,1,max(e,0.01)))
    if sc==1: g.append(subline(1105,"Lenzen 외(2018), Nature Climate Change",30,0.9))
    return g

def frame(i):
    t=i/FPS; sc,lt=scene(t); L=ds[sc]
    s=f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}">'+bg(t)
    m=rms[i] if i<len(rms) else 0
    blink=1 if (t%3.1)<0.12 else 0
    la,ra,sq=150,-35+10*math.sin(t*3),1+0.03*math.sin(t*6)
    kx,ky,ksc=540,1380,1.35
    if sc==0:
        e=pop((t-0.05)/0.45)
        s+=f'<g transform="translate(540,660) scale({max(e*0.92,0.01)}) rotate({-4+3*math.sin(t*3)})"><rect x="-260" y="-230" width="520" height="440" rx="34" fill="#fff" stroke="{INK}" stroke-width="10"/><path d="M-260,-196 Q-260,-230 -226,-230 L226,-230 Q260,-230 260,-196 L260,-120 L-260,-120 Z" fill="#E86B5A" stroke="{INK}" stroke-width="10"/><circle cx="-150" cy="-230" r="16" fill="{INK}"/><circle cx="150" cy="-230" r="16" fill="{INK}"/>'+txt(0,110,"2026",190,"#1F2B22",900)+'</g>'
        for j,(x,y) in enumerate([(170,1100),(300,1180),(820,1120),(930,1210)]):
            ap=ease((t-0.4-j*0.15)/0.3)
            if ap>0: s+=print_(x,y,-20+j*12,'#9AA09C',1.2,ap*0.9)
        la=-140+15*math.sin(t*6); ra=-30
        ksc*=max(pop((t-0.25)/0.45),0.01)
    elif sc==1:
        e=pop(lt/0.45)
        s+=f'<g transform="translate(540,640) scale({max(e,0.01)})"><circle r="250" fill="#fff" stroke="{INK}" stroke-width="10"/>'
        ang=360*0.08*ease((lt-0.3)/0.8); a1=math.radians(-90+ang); r=250
        if ang>0.5: s+=f'<path d="M0,0 L0,-{r} A{r},{r} 0 0,1 {r*math.cos(a1):.1f},{r*math.sin(a1):.1f} Z" fill="{LIME}" stroke="{INK}" stroke-width="8"/>'
        s+=f'<circle r="175" fill="#fff"/>'+txt(0,70,"8%",200,"#1F5C3A",900)+'</g>'
        ra=-60+20*math.sin(t*8)
    elif sc==2:
        for j,k in enumerate(["train","tumbler","tote"]):
            t0=0.25+j*(L-0.6)/3
            e=pop((lt-t0)/0.45)
            if e>0.01:
                x=[250,540,830][j]; y=[640,560,640][j]+10*math.sin(t*3+j)
                s+=icon3(k,x,y,1.25*e)
                gp=ease((lt-t0-0.35)/0.3)
                if gp>0:
                    s+=print_(x,y+240,0,GREEN,1.9*pop(gp),1)
                    s+=txt(x,y+272,str(j+1),80,"#fff",900,INK,8) if gp>0.5 else ''
        ra=-60+20*math.sin(t*8); la=200-20*math.sin(t*8)
    elif sc==3:
        e=pop(lt/0.5)
        for k,(fx,fy,d,c) in enumerate([(250,400,0.1,LIME),(820,380,0.5,"#FF7A8A"),(540,300,0.9,"#3DA5D9"),(300,760,1.3,"#F4A340"),(800,780,1.7,LIME)]):
            s+=firework(fx,fy,(lt-d)/1.0,c)
        s+=f'<g transform="translate(540,640) scale({max(e,0.01)*(1+0.03*math.sin(t*8))})">'+txt(0,80,"2027",230,LIME,900,INK,16)+'</g>'
        ky=1380-120*abs(math.sin(lt*5)); ra=-70+30*math.sin(t*9); la=200+20*math.sin(t*9)
    else:
        e=pop(lt/0.45)
        s+=f'<g transform="translate(540,520) scale({max(e,0.01)*(1+0.04*math.sin(t*8))})"><rect x="-260" y="-90" width="520" height="170" rx="85" fill="#3B82F6" stroke="{INK}" stroke-width="9"/>'+txt(0,32,"+ 팔로우",92,"#fff",900)+'</g>'
        e2=pop((lt-0.9)/0.45)
        if e2>0.01:
            s+=f'<g transform="translate(540,830) scale({e2})"><path d="M-170,-80 Q-170,-110 -140,-110 L140,-110 Q170,-110 170,-80 L170,40 Q170,70 140,70 L-40,70 L-90,120 L-80,70 L-140,70 Q-170,70 -170,40 Z" fill="#fff" stroke="{INK}" stroke-width="8"/>'+heart(-70,-20,1.3,1)+print_(40,10,0,GREEN,1.0,1)+heart(110,-25,0.8,1)+'</g>'
        ra=-70+30*math.sin(t*9); la=200+15*math.sin(t*9)
    if ksc>0.01:
        s+=f'<g transform="translate({kx},{ky-10*abs(math.sin(t*4))}) scale({ksc})">'+kkugi2(blink,m,la,ra,sq,0)+'</g>'
    OVL[i]=overlay(sc,lt,L)
    return s+'</svg>'

OVL={}
only=sys.argv[3] if len(sys.argv)>3 else None
fd=os.path.join(OUT,'frames');os.makedirs(fd,exist_ok=True)
rng=range(N) if not only else [int(float(x)*FPS) for x in only.split(',')]
import io
for i in rng:
    png=cairosvg.svg2png(bytestring=frame(i).encode())
    im=Image.open(io.BytesIO(png)).convert('RGBA')
    for (y,tx,sz,op,scl) in OVL[i]:
        si=subimg(tx,sz)
        if scl<0.99: si=si.resize((max(1,int(si.width*scl)),max(1,int(si.height*scl))))
        if si.width>1040: si=si.resize((1040,int(si.height*1040/si.width)))
        im.alpha_composite(si,(540-si.width//2,int(y-si.height*0.75)))
    im.convert('RGB').save(os.path.join(fd,f'{i:05d}.png'))
json.dump({"starts":starts,"durs":ds,"total":TOTAL},open(os.path.join(OUT,'timing.json'),'w'))
print('frames',len(rng),'total',TOTAL,ds)

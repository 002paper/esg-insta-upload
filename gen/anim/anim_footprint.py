import math, os, sys, json, subprocess, io, wave
import numpy as np, cairosvg
from PIL import Image
from chars import *
W,H,FPS=1080,1920,30
FONT="Noto Sans CJK KR"
SRC=sys.argv[1]           # folder with tts/line_XX.mp3
OUT=sys.argv[2]
os.makedirs(OUT,exist_ok=True)

def dur(p):
    r=subprocess.run(['ffprobe','-v','error','-show_entries','format=duration','-of','csv=p=0',p],capture_output=True,text=True)
    return float(r.stdout.strip())

lines=sorted(f for f in os.listdir(os.path.join(SRC,'tts')) if f.endswith('.mp3'))
LEAD,GAP,TAIL=0.2,0.2,0.8
starts=[];t=LEAD;ds=[]
for f in lines:
    d=dur(os.path.join(SRC,'tts',f)); starts.append(t); ds.append(d); t+=d+GAP
TOTAL=t-GAP+TAIL
# combined audio
inputs=[];filt=[]
for i,f in enumerate(lines):
    inputs+=['-i',os.path.join(SRC,'tts',f)]
    filt.append(f'[{i}:a]aresample=44100,adelay={int(starts[i]*1000)}|{int(starts[i]*1000)}[a{i}]')
filt.append(''.join(f'[a{i}]' for i in range(len(lines)))+f'amix=inputs={len(lines)}:normalize=0,apad=whole_dur={TOTAL}[out]')
subprocess.run(['ffmpeg','-v','error','-y',*inputs,'-filter_complex',';'.join(filt),'-map','[out]','-ac','1','-t',str(TOTAL),os.path.join(OUT,'voice.wav')],check=True)
w=wave.open(os.path.join(OUT,'voice.wav'));sr=w.getframerate()
a=np.frombuffer(w.readframes(w.getnframes()),dtype=np.int16).astype(float)/32768
N=int(TOTAL*FPS); spf=sr//FPS
rms=np.array([np.sqrt(np.mean(a[i*spf:(i+1)*spf]**2)) if i*spf<len(a) else 0 for i in range(N)])
rms=np.clip(rms/ (np.percentile(rms[rms>0.01],90) if (rms>0.01).any() else 1),0,1)

def ease(x): x=min(max(x,0),1); return 1-(1-x)**3
def pop(x):  # elastic-ish 0..1
    x=min(max(x,0),1)
    return 1+ (2.70158)*(x-1)**3 + 1.70158*(x-1)**2 if x<1 else 1
def scene(t):
    for i in range(len(starts)-1,-1,-1):
        if t>=starts[i]-0.05: return i,t-starts[i]
    return 0,t

def kkugi2(blink,m,la,ra,sq=1.0,tilt=0):
    g=f'<g transform="rotate({tilt}) scale({1/sq**0.5},{sq})">'
    g+=feet(-45,45,190,DGREEN)
    g+=arm(-110,60,la,75,DGREEN,20,LIME)
    g+=arm(110,50,ra,80,DGREEN,20,LIME)
    for (x,y,r) in [(-95,-150,30),(-40,-185,34),(20,-192,32),(75,-172,28),(118,-130,24)]:
        g+=f'<ellipse cx="{x}" cy="{y}" rx="{r}" ry="{r*1.15}" fill="{GREEN}" stroke="{INK}" stroke-width="6"/>'
    g+=f'<path d="M-10,-130 C90,-135 135,-60 120,20 C108,90 80,120 60,150 C40,185 -50,195 -80,150 C-110,105 -95,60 -115,0 C-135,-70 -100,-128 -10,-130 Z" fill="{GREEN}" stroke="{INK}" stroke-width="7"/>'
    g+=f'<path d="M-70,-90 C-95,-60 -100,-20 -92,10" stroke="#5FBF86" stroke-width="14" fill="none" stroke-linecap="round" opacity="0.8"/>'
    g+=eyes(-30,35,-20,16,blink)+cheeks(-60,65,15)+mouth(2,22,34,m)
    g+=f'<path d="M-20,90 C-10,60 30,55 45,70 C35,100 0,110 -20,90 Z" fill="{LIME}" stroke="{INK}" stroke-width="4"/>'
    return g+'</g>'

def txt(x,y,s,size,fill="#fff",weight=900,stroke=INK,sw=0,anchor="middle"):
    st=f' stroke="{stroke}" stroke-width="{sw}" paint-order="stroke" stroke-linejoin="round"' if sw else ''
    return f'<text x="{x}" y="{y}" font-family="{FONT}" font-weight="{weight}" font-size="{size}" text-anchor="{anchor}" fill="{fill}"{st}>{s}</text>'

def bg(t):
    s=f'<defs><linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#D8F0FF"/><stop offset="1" stop-color="#EAF8E6"/></linearGradient></defs>'
    s+=f'<rect width="{W}" height="{H}" fill="url(#sky)"/>'
    for (cx,cy,sp,sc) in [(200,330,18,1),(820,260,12,0.8),(560,640,9,0.6)]:
        x=(cx+t*sp)%(W+300)-150
        s+=f'<g transform="translate({x},{cy}) scale({sc})" opacity="0.9"><ellipse cx="0" cy="0" rx="90" ry="40" fill="#fff"/><ellipse cx="-50" cy="12" rx="60" ry="32" fill="#fff"/><ellipse cx="55" cy="10" rx="65" ry="34" fill="#fff"/></g>'
    s+=f'<path d="M0,1560 C300,1500 780,1500 1080,1560 L1080,1920 L0,1920 Z" fill="#9BD48A"/>'
    s+=f'<path d="M0,1610 C320,1570 760,1570 1080,1620 L1080,1920 L0,1920 Z" fill="#7CC36E"/>'
    s+=txt(540,1820,"@esgtour.official",34,"#1F5C3A",700)
    return s

def icon(kind,x,y,sc):
    g=f'<g transform="translate({x},{y}) scale({sc})"><circle r="95" fill="#fff" stroke="{INK}" stroke-width="7"/>'
    if kind=="plane":
        g+=f'<g transform="rotate(-30)"><path d="M-60,0 L50,-8 Q70,0 50,8 Z" fill="#3DA5D9" stroke="{INK}" stroke-width="5"/><path d="M-5,-4 L-30,-55 L-12,-55 L25,-4 Z M-5,4 L-30,55 L-12,55 L25,4 Z M-55,-2 L-68,-28 L-58,-28 L-40,-2 Z M-55,2 L-68,28 L-58,28 L-40,2Z" fill="#3DA5D9" stroke="{INK}" stroke-width="5" stroke-linejoin="round"/></g>'
    elif kind=="bag":
        g+=f'<path d="M-25,-25 C-25,-60 25,-60 25,-25" fill="none" stroke="{INK}" stroke-width="8"/><rect x="-48" y="-28" width="96" height="88" rx="10" fill="#F4A340" stroke="{INK}" stroke-width="6"/>'
    else:
        g+=f'<path d="M-40,-35 L-10,-5 M-20,-45 L5,-5" stroke="{INK}" stroke-width="6" stroke-linecap="round"/><path d="M-65,-5 L65,-5 Q60,55 0,58 Q-60,55 -65,-5 Z" fill="#E86B5A" stroke="{INK}" stroke-width="6"/><ellipse cx="0" cy="-5" rx="65" ry="12" fill="#FFF6E3" stroke="{INK}" stroke-width="5"/>'
    return g+'</g>'

def frame(i):
    t=i/FPS; sc,lt=scene(t); L=ds[sc]
    s=f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}">'+bg(t)
    m=rms[i] if i<len(rms) else 0
    blink=1 if (t%3.1)<0.12 else 0
    la,ra,sq,tilt=150,-35+10*math.sin(t*3),1+0.03*math.sin(t*6),0
    kx,ky,ksc=540,1380,1.35
    if sc==0:
        p=pop(t/0.45); ksc*=max(p,0.01)
        e=pop((t-0.15)/0.5)
        # 8% ring + number (hook)
        s+=f'<g transform="translate(540,640) scale({max(e,0.01)})">'
        s+=f'<circle r="250" fill="#fff" stroke="{INK}" stroke-width="10"/>'
        ang=360*0.08*ease((t-0.4)/0.8); a0=-90; a1=math.radians(a0+ang); r=250
        if ang>0.5:
            s+=f'<path d="M0,0 L0,-{r} A{r},{r} 0 0,1 {r*math.cos(a1):.1f},{r*math.sin(a1):.1f} Z" fill="{LIME}" stroke="{INK}" stroke-width="8"/>'
        s+=f'<circle r="175" fill="#fff"/>'+txt(0,70,"8%",200,"#1F5C3A",900)+'</g>'
        ra=-60+25*math.sin(t*10)
    elif sc==1 and lt<1.6:
        e=pop(lt/0.45)*(1-ease((lt-1.3)/0.3))
        s+=f'<g transform="translate(540,640) scale({max(e,0.01)}) rotate(-4)"><rect x="-200" y="-260" width="400" height="520" rx="24" fill="#fff" stroke="{INK}" stroke-width="10"/>'
        for k in range(5): s+=f'<rect x="-140" y="{-60+k*55}" width="{280-(k%2)*80}" height="18" rx="9" fill="#CFE3D4"/>'
        s+=txt(0,-130,"2018",110,"#1F5C3A")+'</g>'
        la=-150+8*math.sin(t*4)  # point left/up
        ra=-30
    elif sc==1:
        lt-=1.4
        base=1500
        for j,(yr,val,lab) in enumerate([("2009",3.9,"39억 톤"),("2013",4.5,"45억 톤")]):
            x=290+j*500; g=ease((lt-0.1-j*1.2)/0.8); h=170*val*g
            s+=f'<rect x="{x-95}" y="{base-650-h+650-0}" width="190" height="{h}" rx="16" fill="{GREEN if j==0 else "#E86B5A"}" stroke="{INK}" stroke-width="8"/>' if h>2 else ''
            s+=txt(x,base+70-650+650-0,yr,64,"#1F2B22",900) if False else ''
            s+=txt(x,base-h-30,lab,62,"#1F2B22",900) if g>0.05 else ''
            s+=txt(x,base+75,yr,58,"#1F5C3A",800)
        kx,ky,ksc=540,1300,0.0  # hide character? keep small at side
        kx,ky,ksc=540,1650,0.55; ksc*=1+0.12*ease((lt-1.2)/1.5)
        ra=-80
    elif sc==2:
        for j,k in enumerate(["plane","bag","food"]):
            e=pop((lt-0.1-j*L/3.2)/0.45)
            if e>0.01: s+=icon(k,[260,540,820][j],[700,520,700][j]+12*math.sin(t*3+j),1.25*e)
        ra=-60+20*math.sin(t*8); la=200-20*math.sin(t*8)
    else:
        e=pop(lt/0.45)
        s+=f'<g transform="translate(540,{640+15*math.sin(t*4)}) scale({max(e,0.01)}) rotate({6*math.sin(t*3)})">'+txt(0,110,"?",380,LIME,900,INK,18)+'</g>'
        ra=-70+30*math.sin(t*9)
    if ksc>0.01:
        s+=f'<g transform="translate({kx},{ky+ -10*abs(math.sin(t*4))}) scale({ksc})">'+kkugi2(blink,m,la,ra,sq,tilt)+'</g>'
    return s+'</svg>'

if __name__=="__main__":
    only=sys.argv[3] if len(sys.argv)>3 else None
    fd=os.path.join(OUT,'frames');os.makedirs(fd,exist_ok=True)
    rng=range(N) if not only else [int(float(x)*FPS) for x in only.split(',')]
    for i in rng:
        cairosvg.svg2png(bytestring=frame(i).encode(),write_to=os.path.join(fd,f'{i:05d}.png'))
    json.dump({"starts":starts,"durs":ds,"total":TOTAL},open(os.path.join(OUT,'timing.json'),'w'))
    print("frames",len(rng),"total",TOTAL)

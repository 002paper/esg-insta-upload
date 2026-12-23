import math
from chars import *
W,H,FPS=1080,1920,30
FONT='Noto Sans CJK KR'
def ease(x): x=min(max(x,0),1); return 1-(1-x)**3
def pop(x):  # elastic-ish 0..1
    x=min(max(x,0),1)
    return 1+ (2.70158)*(x-1)**3 + 1.70158*(x-1)**2 if x<1 else 1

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


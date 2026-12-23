# Original esgtour mascot drafts. Each fn returns SVG <g> for a character centered at (0,0),
# about 400px tall. Params: blink 0..1, mouth 0..1, arm angle deg (right arm wave), squash.
import math
INK="#1E2B22"; LIME="#C8F03C"; GREEN="#2E8B57"; DGREEN="#1F5C3A"; CHEEK="#FF9C8A"; CREAM="#FFF6E3"

def eyes(x1,x2,y,r=16,blink=0,col=INK):
    h=max(1.5,r*(1-blink))
    s=""
    for x in (x1,x2):
        s+=f'<ellipse cx="{x}" cy="{y}" rx="{r*0.8}" ry="{h}" fill="{col}"/>'
        if blink<0.5:
            s+=f'<circle cx="{x+r*0.28}" cy="{y-h*0.4}" r="{r*0.28}" fill="#fff"/>'
    return s

def mouth(x,y,w=30,open_=0):
    if open_<0.1:
        return f'<path d="M{x-w/2},{y} Q{x},{y+w*0.55} {x+w/2},{y}" stroke="{INK}" stroke-width="6" fill="none" stroke-linecap="round"/>'
    h=w*0.35+w*0.55*open_
    return (f'<path d="M{x-w/2},{y} Q{x},{y+h*1.6} {x+w/2},{y} Z" fill="#7A2A2A" stroke="{INK}" stroke-width="5" stroke-linejoin="round"/>'
            f'<ellipse cx="{x}" cy="{y+h*0.55}" rx="{w*0.2}" ry="{h*0.25}" fill="#FF7A7A"/>')

def cheeks(x1,x2,y,r=13):
    return "".join(f'<ellipse cx="{x}" cy="{y}" rx="{r*1.3}" ry="{r*0.8}" fill="{CHEEK}" opacity="0.75"/>' for x in (x1,x2))

def arm(x,y,ang,length=80,col=INK,w=14,hand=None):
    a=math.radians(ang)
    ex,ey=x+length*math.cos(a),y+length*math.sin(a)
    s=f'<line x1="{x}" y1="{y}" x2="{ex:.1f}" y2="{ey:.1f}" stroke="{col}" stroke-width="{w}" stroke-linecap="round"/>'
    if hand: s+=f'<circle cx="{ex:.1f}" cy="{ey:.1f}" r="{w*1.0}" fill="{hand}" stroke="{INK}" stroke-width="5"/>'
    return s

def feet(x1,x2,y,col=INK):
    return "".join(f'<ellipse cx="{x}" cy="{y}" rx="34" ry="16" fill="{col}"/>' for x in (x1,x2))

# A. 투리 – 새싹 여행자 (green bean body + two-leaf sprout + backpack straps)
def turi(blink=0,mouth_=0,wave=-40,bob=0):
    g=f'<g transform="translate(0,{bob})">'
    g+=feet(-55,55,190,DGREEN)
    g+=arm(-120,40,160,70,GREEN,24,GREEN)  # left arm down
    g+=arm(120,30,wave,80,GREEN,24,GREEN)
    # sprout
    g+=f'<path d="M0,-150 C-5,-185 5,-200 0,-215" stroke="{DGREEN}" stroke-width="10" fill="none" stroke-linecap="round"/>'
    g+=f'<path d="M0,-212 C-30,-250 -85,-245 -95,-215 C-60,-195 -25,-195 0,-212 Z" fill="{LIME}" stroke="{INK}" stroke-width="6"/>'
    g+=f'<path d="M0,-212 C25,-260 85,-262 98,-230 C65,-205 25,-200 0,-212 Z" fill="{LIME}" stroke="{INK}" stroke-width="6"/>'
    # body
    g+=f'<path d="M0,-160 C110,-160 135,-40 130,60 C125,160 70,190 0,190 C-70,190 -125,160 -130,60 C-135,-40 -110,-160 0,-160 Z" fill="{GREEN}" stroke="{INK}" stroke-width="7"/>'
    g+=f'<path d="M-60,-120 C-90,-90 -100,-40 -98,0" stroke="#5FBF86" stroke-width="14" fill="none" stroke-linecap="round" opacity="0.8"/>'
    # backpack straps
    g+=f'<path d="M-95,-30 C-80,40 -80,90 -85,140" stroke="#8B5A2B" stroke-width="16" fill="none" stroke-linecap="round"/>'
    g+=f'<path d="M95,-30 C80,40 80,90 85,140" stroke="#8B5A2B" stroke-width="16" fill="none" stroke-linecap="round"/>'
    # face panel
    g+=f'<ellipse cx="0" cy="0" rx="85" ry="72" fill="{CREAM}" stroke="{INK}" stroke-width="5"/>'
    g+=eyes(-32,32,-12,16,blink)+cheeks(-58,58,22)+mouth(0,28,30,mouth_)
    return g+'</g>'

# B. 지구니 – 지구 + 여행 모자
def jiguni(blink=0,mouth_=0,wave=-40,bob=0):
    g=f'<g transform="translate(0,{bob})">'
    g+=feet(-50,50,185,INK)
    g+=f'<line x1="-35" y1="150" x2="-48" y2="180" stroke="{INK}" stroke-width="12" stroke-linecap="round"/><line x1="35" y1="150" x2="48" y2="180" stroke="{INK}" stroke-width="12" stroke-linecap="round"/>'
    g+=arm(-140,40,150,70,INK,12,"#fff")
    g+=arm(140,30,wave,80,INK,12,"#fff")
    g+='<defs><clipPath id="gc"><circle cx="0" cy="20" r="150"/></clipPath></defs>'
    g+=f'<circle cx="0" cy="20" r="150" fill="#3DA5D9"/>'
    g+='<g clip-path="url(#gc)">'
    g+=f'<path d="M-160,-60 C-120,-90 -70,-70 -60,-30 C-50,10 -100,30 -90,70 C-80,110 -130,120 -170,100 Z" fill="#6CC46C"/>'
    g+=f'<path d="M60,-110 C110,-120 170,-80 165,-20 C120,-30 100,10 70,0 C40,-10 30,-80 60,-110 Z" fill="#6CC46C"/>'
    g+=f'<path d="M20,120 C60,100 120,120 130,170 L20,190 Z" fill="#6CC46C"/>'
    g+='</g>'
    g+=f'<circle cx="0" cy="20" r="150" fill="none" stroke="{INK}" stroke-width="7"/>'
    # hat (safari bucket)
    g+=f'<ellipse cx="0" cy="-105" rx="150" ry="28" fill="#E9D3A0" stroke="{INK}" stroke-width="6"/>'
    g+=f'<path d="M-95,-110 C-95,-190 95,-190 95,-110 Z" fill="#F2E2B8" stroke="{INK}" stroke-width="6"/>'
    g+=f'<rect x="-95" y="-132" width="190" height="20" fill="{DGREEN}"/>'
    g+=f'<path d="M60,-140 C80,-175 110,-170 115,-150 C95,-135 75,-135 60,-140 Z" fill="{LIME}" stroke="{INK}" stroke-width="4"/>'
    g+=f'<ellipse cx="0" cy="35" rx="80" ry="62" fill="{CREAM}" opacity="0.95"/>'
    g+=eyes(-30,30,20,15,blink)+cheeks(-55,55,52)+mouth(0,58,28,mouth_)
    return g+'</g>'

# C. 꾹이 – 초록 발자국(탄소발자국 줄이기)
def kkugi(blink=0,mouth_=0,wave=-40,bob=0):
    g=f'<g transform="translate(0,{bob})">'
    g+=feet(-45,45,190,DGREEN)
    g+=arm(-110,60,155,70,DGREEN,20,LIME)
    g+=arm(110,50,wave,80,DGREEN,20,LIME)
    # toes
    for (x,y,r) in [(-95,-150,30),(-40,-185,34),(20,-192,32),(75,-172,28),(118,-130,24)]:
        g+=f'<ellipse cx="{x}" cy="{y}" rx="{r}" ry="{r*1.15}" fill="{GREEN}" stroke="{INK}" stroke-width="6"/>'
    # sole
    g+=f'<path d="M-10,-130 C90,-135 135,-60 120,20 C108,90 80,120 60,150 C40,185 -50,195 -80,150 C-110,105 -95,60 -115,0 C-135,-70 -100,-128 -10,-130 Z" fill="{GREEN}" stroke="{INK}" stroke-width="7"/>'
    g+=f'<path d="M-70,-90 C-95,-60 -100,-20 -92,10" stroke="#5FBF86" stroke-width="14" fill="none" stroke-linecap="round" opacity="0.8"/>'
    g+=eyes(-30,35,-20,16,blink)+cheeks(-60,65,15)+mouth(2,20,30,mouth_)
    # leaf vein badge
    g+=f'<path d="M-20,90 C-10,60 30,55 45,70 C35,100 0,110 -20,90 Z" fill="{LIME}" stroke="{INK}" stroke-width="4"/>'
    return g+'</g>'

# D. 트렁키 – 여행가방 + 잎 스티커
def trunky(blink=0,mouth_=0,wave=-40,bob=0):
    g=f'<g transform="translate(0,{bob})">'
    g+=f'<circle cx="-70" cy="185" r="18" fill="{INK}"/><circle cx="70" cy="185" r="18" fill="{INK}"/>'
    g+=arm(-125,40,155,70,INK,12,"#fff")
    g+=arm(125,30,wave,80,INK,12,"#fff")
    g+=f'<path d="M-45,-150 L-45,-185 Q-45,-200 -30,-200 L30,-200 Q45,-200 45,-185 L45,-150" stroke="{INK}" stroke-width="14" fill="none" stroke-linejoin="round"/>'
    g+=f'<rect x="-125" y="-155" width="250" height="330" rx="45" fill="#F4A340" stroke="{INK}" stroke-width="7"/>'
    g+=f'<rect x="-125" y="70" width="250" height="22" fill="#D9822B"/>'
    g+=f'<rect x="-125" y="-155" width="250" height="330" rx="45" fill="none" stroke="{INK}" stroke-width="7"/>'
    g+=f'<line x1="-75" y1="-150" x2="-75" y2="170" stroke="#D9822B" stroke-width="8"/><line x1="75" y1="-150" x2="75" y2="170" stroke="#D9822B" stroke-width="8"/>'
    g+=f'<ellipse cx="0" cy="-30" rx="80" ry="66" fill="{CREAM}" stroke="{INK}" stroke-width="5"/>'
    g+=eyes(-30,30,-42,15,blink)+cheeks(-55,55,-10)+mouth(0,-4,28,mouth_)
    # stickers
    g+=f'<circle cx="-55" cy="125" r="28" fill="{LIME}" stroke="{INK}" stroke-width="4"/><path d="M-68,132 C-62,110 -45,108 -40,115 C-45,132 -58,138 -68,132 Z" fill="{GREEN}"/>'
    g+=f'<rect x="20" y="105" width="64" height="40" rx="8" fill="#fff" stroke="{INK}" stroke-width="4" transform="rotate(-8 52 125)"/>'
    g+=f'<text x="52" y="133" font-family="Noto Sans CJK KR" font-weight="900" font-size="20" text-anchor="middle" fill="{DGREEN}" transform="rotate(-8 52 125)">ESG</text>'
    return g+'</g>'

CHARS={"A":("투리","새싹 여행자",turi,"#EAF7D6"),"B":("지구니","여행 모자 쓴 지구",jiguni,"#DDF1FA"),
       "C":("꾹이","초록 발자국",kkugi,"#E6F5E9"),"D":("트렁키","여행가방",trunky,"#FCEBD3")}

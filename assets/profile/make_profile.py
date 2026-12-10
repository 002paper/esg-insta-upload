import sys
from PIL import Image, ImageDraw, ImageFont, ImageEnhance, ImageFilter
S=1080; LIME=(182,242,58); WHITE=(255,255,255)
P='/home/user/esg-insta-upload/assets/photos/'
BLK='/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc'
def f(sz): return ImageFont.truetype(BLK, sz, index=1)
def bg(name, fx=0.5, fy=0.5):
    im=Image.open(P+name+'.jpg').convert('RGB')
    s=max(S/im.width,S/im.height); im=im.resize((int(im.width*s)+1,int(im.height*s)+1),Image.LANCZOS)
    x=int((im.width-S)*fx); y=int((im.height-S)*fy); im=im.crop((x,y,x+S,y+S))
    im=ImageEnhance.Brightness(im).enhance(0.55)
    # 가운데 어둡게(글자 가독)
    m=Image.new('L',(S,S),0); d=ImageDraw.Draw(m); d.ellipse((140,140,S-140,S-140),fill=90)
    m=m.filter(ImageFilter.GaussianBlur(160))
    return Image.composite(Image.new('RGB',(S,S),(10,14,10)),im,m)
def ctext(d,y,t,font,fill):
    w=d.textlength(t,font=font); d.text(((S-w)/2,y),t,font=font,fill=fill)
def make(name,out,fx=.5,fy=.5,ring=True):
    im=bg(name,fx,fy); d=ImageDraw.Draw(im)
    fE=f(330); fK=f(250)
    # ESG
    bb=d.textbbox((0,0),'ESG',font=fE); hE=bb[3]-bb[1]
    bb2=d.textbbox((0,0),'관광',font=fK); hK=bb2[3]-bb2[1]
    gap=40; bar=18; tot=hE+gap+bar+gap+hK; y0=(S-tot)/2
    ctext(d,y0-bb[1],'ESG',fE,WHITE)
    yb=y0+hE+gap; d.rounded_rectangle((S/2-150,yb,S/2+150,yb+bar),radius=9,fill=LIME)
    ctext(d,yb+bar+gap-bb2[1],'관광',fK,LIME)
    if ring: d.ellipse((14,14,S-14,S-14),outline=LIME,width=16)
    im.save(out,quality=95)
make('jeju_coast','/home/user/prof/A_jeju.jpg',.5,.5)
make('gyeongju_bridge','/home/user/prof/B_gyeongju.jpg',.5,.5)
make('pc_mountain_field','/home/user/prof/C_field.jpg',.5,.5)

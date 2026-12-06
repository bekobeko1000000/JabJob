# Draw simple illustrated "presenters" as looping Y4M files for Chromium's fake camera.
import sys, math, random
from PIL import Image, ImageDraw, ImageFilter
W,H,N=720,1280,90
PEOPLE={
 'sara':  dict(bg=((236,214,190),(186,140,110)), skin=(224,172,140), hair=(52,34,28), top=(23,32,43), shirt=(245,245,245), long=True, hijab=None),
 'omar':  dict(bg=((206,220,232),(120,140,170)), skin=(196,142,104), hair=(30,24,22), top=(60,72,95), shirt=(230,236,245), long=False, hijab=None),
 'mariam':dict(bg=((240,226,214),(200,160,140)), skin=(230,184,150), hair=None, top=(140,40,50), shirt=None, long=False, hijab=(43,53,120)),
 'ahmed': dict(bg=((222,232,214),(130,160,120)), skin=(176,124,90), hair=(20,18,18), top=(40,40,40), shirt=(250,250,250), long=False, hijab=None),
 'nour':  dict(bg=((244,232,206),(214,170,110)), skin=(214,160,124), hair=(90,56,36), top=(43,53,255), shirt=(250,250,250), long=True, hijab=None),
}
def frame(p,t,seed):
    random.seed(seed)
    a,b=p['bg']; im=Image.new('RGB',(W,H))
    d=ImageDraw.Draw(im)
    for y in range(H):
        k=y/H; d.line([(0,y),(W,y)],fill=tuple(int(a[i]*(1-k)+b[i]*k) for i in range(3)))
    bok=Image.new('RGBA',(W,H),(0,0,0,0)); bd=ImageDraw.Draw(bok)
    for _ in range(14):
        x,y,r=random.randint(0,W),random.randint(0,H//2),random.randint(30,90)
        bd.ellipse([x-r,y-r,x+r,y+r],fill=(255,250,235,70))
    im=Image.alpha_composite(im.convert('RGBA'),bok.filter(ImageFilter.GaussianBlur(18))).convert('RGB')
    d=ImageDraw.Draw(im)
    sway=int(6*math.sin(t*2*math.pi/N)); cx=W//2+sway; hy=560+int(3*math.sin(t*4*math.pi/N))
    # body
    d.rounded_rectangle([cx-300,hy+260,cx+300,H+200],radius=180,fill=p['top'])
    if p['shirt']: d.polygon([(cx-70,hy+250),(cx+70,hy+250),(cx,hy+420)],fill=p['shirt'])
    d.rectangle([cx-55,hy+150,cx+55,hy+280],fill=tuple(int(c*0.9) for c in p['skin']))
    if p['hijab']:
        d.ellipse([cx-190,hy-230,cx+190,hy+250],fill=p['hijab']); d.polygon([(cx-200,hy+60),(cx+200,hy+60),(cx+260,hy+330),(cx-260,hy+330)],fill=p['hijab'])
    elif p['long'] and p['hair']:
        d.rounded_rectangle([cx-185,hy-200,cx+185,hy+300],radius=150,fill=p['hair'])
    d.ellipse([cx-145,hy-190,cx+145,hy+190],fill=p['skin'])
    if p['hair'] and not p['hijab']:
        d.chord([cx-160,hy-215,cx+160,hy+60],180,360,fill=p['hair'])
        d.pieslice([cx-160,hy-215,cx+60,hy+40],170,290,fill=p['hair'])
    blink = (t%45) in (0,1,2)
    for ex in (cx-55,cx+55):
        if blink: d.line([ex-16,hy-10,ex+16,hy-10],fill=(40,30,30),width=5)
        else: d.ellipse([ex-13,hy-24,ex+13,hy+2],fill=(40,30,30))
        d.arc([ex-26,hy-52,ex+26,hy-22],200,340,fill=(60,40,35),width=6)
    m=abs(math.sin(t*2*math.pi/9))*22
    d.chord([cx-48,hy+58,cx+48,hy+82+m],0,180,fill=(150,60,60))
    d.ellipse([cx-150,hy-20,cx-120,hy+40],fill=p['skin']); d.ellipse([cx+120,hy-20,cx+150,hy+40],fill=p['skin'])
    return im
name=sys.argv[1]; out=sys.argv[2]; p=PEOPLE[name]
with open(out,'wb') as f:
    f.write(f'YUV4MPEG2 W{W} H{H} F30:1 Ip A1:1 C420jpeg\n'.encode())
    for t in range(N):
        im=frame(p,t,hash(name)%1000).convert('YCbCr'); y,cb,cr=im.split()
        f.write(b'FRAME\n'); f.write(y.tobytes()); f.write(cb.resize((W//2,H//2)).tobytes()); f.write(cr.resize((W//2,H//2)).tobytes())
im=frame(p,10,hash(name)%1000); im.save(out.replace('.y4m','.png'))

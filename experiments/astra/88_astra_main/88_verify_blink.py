"""左の格子と画像を使用した正投影のPIL検査。深度や顔による遮蔽は対象外。"""
from bisect import bisect_right
import json
from pathlib import Path
import runpy
from PIL import Image,ImageDraw,ImageFont

ROOT=Path(__file__).resolve().parent
src=ROOT/'入力'
assets=src/'87_eyeL'
lib=runpy.run_path(str(ROOT/'88_face_common.py'))
curve=lib['data'](assets/'curves.json')
closed=lib['data'](assets/'closed.json')['line']
grid,_=lib['left_grids'](curve,closed)
rest=grid(0)
for t in (0,.25,.45,.5,.55,.75,.96,1):
    rows=grid(t)
    assert all(row[i][0]>row[i+1][0] for row in rows for i in range(len(row)-1))
    assert all(b[1]>=a[1]-1e-8 for u,v in zip(rows,rows[1:]) for a,b in zip(u,v))
right=lib['data'](src/'84_eye'/'eye84_curves.json')
for k in ('top','bot'):
    assert all(y==curve[k][f'{1024-float(x):.2f}'] for x,y in right[k].items())
for x,y in lib['data'](src/'84_eye'/'eye85_closed.json')['line']:
    if right['xa']<=x<=right['xb']:
        assert dict(closed)[1024-x]==y
box=curve['box']
x0,y0,x1,y1=box
def layer(name):
    return Image.open(assets/f'eye87L_{name}.png').convert('RGBA')
base=Image.open(src/'face_paste_front_noeyeRL.png').crop(box).resize(layer('lid').size,Image.Resampling.LANCZOS)
bg=Image.alpha_composite(Image.alpha_composite(base,layer('sclera')),Image.open(ROOT/'eye88_L_iris.png'))
def warp(layer,rows,count):
    # uvの列は正面で垂直、間隔2px。列間を線形補間、行方向は変形の逆写像。
    # 出力2倍、元テクスチャ4倍。全点を変形後の同じ格子で逆引きする。
    im=Image.new('RGBA',((x1-x0)*2,(y1-y0)*2))
    pixels=im.load()
    tex=layer.load()
    for xx in range(im.width):
        x=x0+(xx+.5)/2
        col=(rest[0][0][0]-x)/2
        i=int(col)
        if not (0<=col<len(rest[0])-1):
            continue
        r=col-i
        def trace(g):
            return [row[i][1]*(1-r)+row[i+1][1]*r for row in g[:count]]
        a,b=trace(rest),trace(rows)
        for yy in range(max(0,int((b[0]-y0)*2)),min(im.height,int((b[-1]-y0)*2)+1)):
            y=y0+(yy+.5)/2
            j=bisect_right(b,y)-1
            if j<0 or j>=len(b)-1:
                continue
            v=a[j]+(a[j+1]-a[j])*(y-b[j])/(b[j+1]-b[j])
            pixels[xx,yy]=tex[int((x-x0)*4),int((v-y0)*4)]
    return im

font=ImageFont.truetype('/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc',17)
sheet=Image.new('RGB',(800,448),'#faf7f3')
for i,(label,t) in enumerate([('開',0),('45%',.45),('半目 50%',.5),('55%',.55),('75%',.75),('閉',1)]):
    size=((x1-x0)*2,(y1-y0)*2)
    if t==1:
        pic=Image.alpha_composite(base,layer('closed')).resize(size,Image.Resampling.LANCZOS)
    else:
        pic=bg.resize(size,Image.Resampling.LANCZOS)
        pic=Image.alpha_composite(pic,warp(layer('lid'),grid(t),35))
        pic=Image.alpha_composite(pic,warp(layer('crease'),grid(t),19))
    picture=pic.crop((20,58,510,246))
    picture.thumbnail((258,145),Image.Resampling.LANCZOS)
    x=(i%3)*266+5
    y=(i//3)*200+26
    ImageDraw.Draw(sheet).text((x,y),label,font=font,fill='#332723')
    sheet.paste(picture,(x,y+30),picture.getchannel('A'))
ImageDraw.Draw(sheet).text((8,408),'左まぶた・PIL正投影　　顔の奥行きと横からの遮蔽はBlenderで確認',font=font,fill='#332723')
sheet.save(ROOT/'_blink88.png')
print('左格子 35行×120列・8段階で行逆転0。開きの上下各241点、閉じ線の開き内は右と一致。')

"""入力84の黒目工程を置き換える。色の標本は head_front.png。python3 88_eye_layers.py"""
from pathlib import Path
import json
import math
from bisect import bisect_right
from statistics import median
from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent
SRC = ROOT / '入力'
RIGHT, LEFT = SRC/'84_eye', SRC/'87_eyeL'
META = json.loads((RIGHT/'eye84_curves.json').read_text())
S = META['scale']
BOX = META['box']
DOWN = 0.0015 * 1024 * 2.9124  # build の 1.5 mm を元絵の画素へ
LANCZOS = Image.Resampling.LANCZOS


def smooth(t):
    t = max(0., min(1., t))
    return t*t*(3-2*t)


def mix(a, b, t):
    return tuple(round(v*(1-t)+w*t) for v,w in zip(a,b))


def remake():
    head = Image.open(SRC/'head_front.png').convert('RGB')
    old = Image.open(RIGHT/'eye84_iris.png').convert('RGBA')
    result = old.copy()
    top = sorted((float(x),y) for x,y in META['top'].items())
    def lash(x):
        i = bisect_right(top,(x,math.inf))
        (u,a),(v,b) = top[i-1:i+1]
        return a+(b-a)*(x-u)/(v-u)
    # 元絵で虹彩の両側が見える y=534..536 の輪郭と、その内側の茶色。
    def sample(xs,ys):
        return tuple(round(median(c)) for c in zip(*(head.getpixel((x,y)) for x in xs for y in ys)))
    def bilinear(x,y):
        a,b = math.floor(x),math.floor(y)
        return mix(mix(head.getpixel((a,b)),head.getpixel((a+1,b)),x-a),
                   mix(head.getpixel((a,b+1)),head.getpixel((a+1,b+1)),x-a),y-b)
    brown_l = sample(range(608,621),range(527,530))
    brown_r = sample(range(648,669),range(525,529))
    edge_l = sample(range(596,599),range(533,537))
    edge_r = sample(range(680,683),range(533,537))
    # 左右の見える輪郭の中心間と、旧14px延長で許された上限を通る半楕円。
    cx,cy,rx = 639.,537.,44.6
    ry = cy-(META['iris'][1]-META['iris_ext'])
    for j in range((int(cy)+6-BOX[1])*S):
        y = BOX[1]+(j+.5)/S-.5
        for i in range((588-BOX[0])*S,(691-BOX[0])*S):
            x = BOX[0]+(i+.5)/S-.5
            e = math.hypot((x-cx)/rx,(y-cy)/ry)
            # 等値線までの符号付き近似法線距離（px）。
            g = math.hypot((x-cx)/(rx*rx),(y-cy)/(ry*ry))
            d = (1-e)*e/max(.0001,g) if e>.01 else ry
            side = smooth((x-607)/63)
            edge = mix(edge_l,edge_r,side)
            brown = mix(brown_l,brown_r,side)
            cap = mix(edge,brown,smooth((d-.65)/3.3))
            # まつ毛下の色だけを戻す。輪郭近くは先に円弧をつなぎ、
            # 瞳孔とハイライトはまぶたを抜けた直後から元の色を使う。
            keep = smooth((y-lash(x)-.6)/2.8)*smooth((d-1.4)/3.2)
            rgb = mix(cap,bilinear(x,y),keep)
            alpha = round(255*smooth((d+.48)/.96))
            t = smooth((y-cy)/5)
            # 半透明の縁も premultiplied で連結する。
            a = old.getpixel((i,j))
            opacity = alpha*(1-t)+a[3]*t
            rgba = mix(rgb,a[:3],a[3]*t/opacity) + (round(opacity),) if opacity else (0,0,0,0)
            result.putpixel((i,j),rgba)
    return result


def proof(right,left):
    face = Image.open(SRC/'face_paste_front_noeyeRL.png').convert('RGBA')
    canvas = Image.new('RGB',(960,610),'#faf7f3')
    draw = ImageDraw.Draw(canvas)
    font_path = '/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc'
    font = ImageFont.truetype(font_path,20)
    for col,(directory,prefix,box,iris) in enumerate([
            (RIGHT,'eye84_',BOX,right),
            (LEFT,'eye87L_',json.loads((LEFT/'curves.json').read_text())['box'],left)]):
        old = Image.open(directory/(prefix+'iris.png')).convert('RGBA')
        scl,lid,crease = [Image.open(directory/(prefix+k+'.png')).convert('RGBA') for k in ('sclera','lid','crease')]
        base = face.crop(box).resize(old.size,LANCZOS)
        x = col*480
        draw.text((x+14,6),['右目','左目'][col],font=font,fill='#332723')
        for row,(label,tex,delta,solo) in enumerate([
                ('旧・視線 下',old,DOWN,False),('新・視線 下',iris,DOWN,False),
                ('新・正面',iris,0,False),('新・黒目の上端',iris,0,True)]):
            im = Image.new('RGBA',old.size,(241,237,230,255)) if solo else Image.alpha_composite(base,scl)
            moved = tex.transform(tex.size,Image.Transform.AFFINE,(1,0,0,0,1,-delta*S),
                                  resample=Image.Resampling.BICUBIC)
            im = Image.alpha_composite(im,moved)
            if not solo:
                im = Image.alpha_composite(Image.alpha_composite(im,lid),crease)
            region = (560,497,758,576) if not solo else (583,503,695,575)
            x0,y0,x1,y1=region
            if col: x0,x1=1024-x1,1024-x0
            crop = im.crop(((x0-box[0])*S,(y0-box[1])*S,(x1-box[0])*S,(y1-box[1])*S))
            crop.thumbnail((450,115),LANCZOS)
            y=40+row*142
            draw.text((x+14,y),label,font=font,fill='#332723')
            canvas.paste(crop,(x+(480-crop.width)//2,y+26))
    canvas.save(ROOT/'_viz88.png')


def upper_edge_step(iris):
    """旧版の段が現れる元絵 y=517..529未満で、隣り合う4倍行のα50%境界を調べる。"""
    alpha = iris.getchannel('A')
    edges = []
    for j in range((517-BOX[1])*S,(529-BOX[1])*S):
        span = alpha.crop((0,j,alpha.width,j+1)).point(lambda a: 255 if a>=128 else 0).getbbox()
        if not span:
            raise ValueError('黒目の上端がありません')
        edges.append((span[0],span[2]-1))
    return max(abs(x-y) for a,b in zip(edges,edges[1:]) for x,y in zip(a,b))


if __name__ == '__main__':
    right = remake()
    left = ImageOps.mirror(right)
    old_step = upper_edge_step(Image.open(RIGHT/'eye84_iris.png'))
    new_step = upper_edge_step(right)
    if new_step>2 or upper_edge_step(left)!=new_step:
        raise ValueError('上端の輪郭に2テクセルを超える段差があります')
    print(f'黒目上端の行間段差（4倍画像）: {old_step} → {new_step} texels。視線_下 {DOWN:.4f}px。')
    for side,im in [('R',right),('L',left)]:
        im.save(ROOT/f'eye88_{side}_iris.png')
    proof(right,left)

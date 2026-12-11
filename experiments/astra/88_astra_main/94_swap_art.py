"""94の中間絵を採用素材から再現する（通常のPython/Pillow。Blenderでは実行不要）。"""
from pathlib import Path
from statistics import median
import json
import math
import runpy
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent
OUT = ROOT / '94_素材'
old = runpy.run_path(str(ROOT / '93_crease_art.py'))
ocular = runpy.run_path(str(ROOT / '92_ocular_art.py'))
SIZE = old['SIZE']
COUNT, COLS, PAD = 64, 8, 3
X, Y, _, _ = old['BOX']
LZ = Image.Resampling.LANCZOS
curve = old['CURVES']
neutral = old['source']('crease')


def smooth(t):
    t = max(0., min(1., t))
    return t*t*(3-2*t)


def pair(path, stem):
    rgb = Image.open(path / (stem+'_rgb.png')).convert('RGBA')
    rgb.putalpha(Image.open(path / (stem+'_mask.png')).convert('L'))
    return rgb.resize(SIZE, LZ)


def blend(a, b, f):
    # 位置合わせ済みの一枚分の色と被覆を補間。線が重なる所では被覆1を維持する。
    if f <= 0: return a
    if f >= 1: return b
    return Image.blend(a.convert('RGBa'), b.convert('RGBa'), f).convert('RGBA')


def upper_centers(image, fallback, aperture=False):
    # 虹彩を拾わないよう上まぶたの格子下端までで、最も濃い連続した毛束を測る。
    p = image.load()
    centers = []
    for x, approx in enumerate(fallback):
        hi = min(SIZE[1], math.ceil(approx + (2 if aperture else 20)))
        lo = max(0, int(approx - (44 if aperture else 28)))
        runs = []
        for y in range(lo, hi):
            r,g,b,a = p[x,y]
            w = a * max(0, 170-g)
            if w > 7000:
                if not runs or runs[-1][-1][0] != y-1: runs.append([])
                runs[-1].append((y,w))
        if runs:
            group = max(runs, key=lambda run: sum(w for _,w in run))
            centers.append(sum((y+.5)*w for y,w in group)/sum(w for _,w in group))
        else: centers.append(approx-3 if aperture else approx)
    return centers


def translated(image, shifts):
    mesh = []
    w,h = SIZE
    for x in range(w):
        a = (shifts[x-1]+shifts[x])/2 if x else shifts[x]
        b = (shifts[x]+shifts[x+1])/2 if x+1<w else shifts[x]
        mesh.append(((x,0,x+1,h), (x,-a,x,h-a,x+1,h-b,x+1,-b)))
    return image.transform(SIZE, Image.Transform.MESH, mesh, Image.Resampling.BILINEAR)


def short_mix(a, c, t):
    # Cの線は元の位置。中立の主線と重なる同座標だけで薄く・短くする。
    return blend(a, c, t)


def pack_tile(sheet, frame, idx):
    # 色付きαの境界をBlenderの線形フィルターで正しく扱う。外周は透明。
    w,h = SIZE
    tx,ty = (idx%COLS)*(w+2*PAD), (idx//COLS)*(h+2*PAD)
    sheet.paste(frame, (tx+PAD, ty+PAD))


def generate():
    OUT.mkdir(exist_ok=True)
    short = old['curves']()['C']
    top, bottom, closed = ocular['features']('L')[1:]
    def trace(fn): return [(fn(X+(i+.5)/2)-Y)*2 for i in range(SIZE[0])]
    clamp = lambda x: min(max(top(x),closed(x)),max(top(x),bottom(x)))
    open_y, shut_y = trace(top), trace(clamp)
    neutral_y=upper_centers(old['source']('lid'),open_y,True)
    def tidy(values):
        # まつ毛の枝先が断面の主線に取って代わる1列だけの揺れを運動へ移さない。
        def at(i): return values[max(0,min(len(values)-1,i))]
        return [median(at(i+k) for k in (-2,-1,0,1,2)) for i in range(len(values))]
    neutral_y=tidy(neutral_y)
    end_j = pair(ROOT/'93_素材','93_じと目_C_L')
    end_w = pair(ROOT/'89_assets','wide_L')
    smile = pair(ROOT/'91_assets','smileeye_L')
    smile_y = upper_centers(smile, trace(lambda x: 552-37*max(0,1-((x-357)/98)**2)))
    closed_pics = {}
    for side in ('L','R'):
        end = Image.open(ROOT/'92_ocular'/f'{side}_closed_skin92.png').convert('RGBA').resize(SIZE,LZ)
        closed_pics[side] = end if side=='L' else ImageOps.mirror(end)
    targets = {'笑い目':smile, **{'まばたき'+s:p for s,p in closed_pics.items()}}
    paths = ('じと目','おどろき',*targets)
    sheets = {n:Image.new('RGBA', ((SIZE[0]+2*PAD)*COLS,(SIZE[1]+2*PAD)*(COUNT//COLS))) for n in paths}
    ends = {n:(smile_y if n=='笑い目' else upper_centers(pic,trace(closed))) for n,pic in targets.items()}
    registration = {s:Image.new('L',(SIZE[0],COUNT)) for s in ('L','R')}
    ends={name:tidy(y) for name,y in ends.items()}
    proof = {n:[] for n in paths}
    for i in range(COUNT):
        t=i/(COUNT-1)
        for name, extent, end in [('じと目',.52,end_j),('おどろき',-.24,end_w)]:
            base, crease = old['components'](extent*t)
            if name=='じと目': crease=short_mix(neutral,short,smooth(t))
            frame=Image.alpha_composite(base,crease) if i<COUNT-1 else end
            pack_tile(sheets[name],frame,i)
            if i in (0,9,19,28,38,56,63):proof[name].append(frame)
        # 一つの開口と虹彩を狭める。線が近づいた後の最後の区間でだけ閉線の筆致に渡す。
        # 先に眼裂を閉じる。白目・虹彩・下まつ毛の開いた残像を閉線に混ぜ続けない。
        native_t=min(.995,t+(1-t)*smooth((t-.70)/.19))
        native,crease=old['components'](native_t)
        # 上端から22px以内の92格子の実変位。虹彩の黒から線心を推定し直さない。
        native_y=[a+(c-a)*native_t+(y-a)*(1-.60*native_t)
                  for a,c,y in zip(open_y,shut_y,neutral_y)]
        # 同時にまばたきが入った笑い目にも同じ列位置の閉線を使う。
        for side,table in registration.items():
            for x,(a,b,c) in enumerate(zip(native_y,smile_y,ends['まばたき'+side])):
                delta=(c-a)*smooth((t-.70)/.30)-(b-a)*smooth((t-.22)/.78)
                table.putpixel((x,i),round(255*max(0,min(1,.5+delta/320))))
        for name,target in targets.items():
            is_smile=name=='笑い目'
            move=smooth((t-(.22 if is_smile else .70))/(.78 if is_smile else .30))
            ink=smooth((t-.70)/.18)
            dy=[b-a for a,b in zip(native_y,ends[name])]
            # 両ドナーの線心を同じ場所へ。虹彩と白目を持つドナーは常に一枚のみ。
            src=translated(native,[v*move for v in dy]) if move and i<COUNT-1 else native
            dst=translated(target,[-v*(1-move) for v in dy]) if ink and i<COUNT-1 else target
            frame=blend(src,dst,ink)
            if is_smile:
                crease_g=1-smooth(t/.72)
                overlay=crease.copy()
            else:
                rise=max(0.,min(1.,(t-.06)/.24))
                fall=max(0.,min(1.,(.93-t)/.23))
                overlay=blend(crease,short,rise)
                crease_g=fall
            if crease_g and i<COUNT-1:
                overlay.putalpha(overlay.getchannel('A').point(lambda a:round(a*crease_g)))
                frame=Image.alpha_composite(frame,overlay)
            pack_tile(sheets[name],frame,i)
            if i in ((44,48,51,55,59,61,63) if name.startswith('まばたき') else (0,9,19,28,38,56,63)):proof[name].append(frame)
    for side,table in registration.items(): table.save(OUT/f'94_笑閉位置{side}.png')
    for name,sheet in sheets.items(): sheet.save(OUT/f'94_{name}.png')
    font=ImageFont.truetype('/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc',19)
    page=Image.new('RGB',(1020,468),'#fffbf6'); draw=ImageDraw.Draw(page)
    draw.text((10,5),'案C　途中の目（PIL・左目）',font=font,fill='#302723')
    for row,n in enumerate(('じと目','笑い目','おどろき','まばたきL')):
        y=42+104*row
        draw.text((12,y+25),n.rstrip('L'),font=font,fill='#302723')
        for col,im in enumerate(proof[n]):
            view=Image.alpha_composite(old['skin'](),im).convert('RGB').resize((128,71),LZ)
            x=110+128*col
            page.paste(view,(x,y)); label=(0,9,19,28,38,56,63)[col]/63
            draw.text((x+36,y+68),f'{((70,75,80,85,90,93,100)[col] if row==3 else label*100/3):.0f}%',font=font,fill='#302723')
    page.save(ROOT/'94_途中予想.png')

if __name__=='__main__': generate()

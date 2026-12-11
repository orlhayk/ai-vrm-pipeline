"""採用素材から笑い目と笑顔の線を再配置。本体とまぶたの眉間側の被覆を合わせる。Pillow。"""
import json
import math
from pathlib import Path
from statistics import median
from PIL import Image, ImageChops, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parent
OLD = ROOT / '89_assets'
OUT = ROOT / '91_assets'
OUT.mkdir(exist_ok=True)
LZ = Image.Resampling.LANCZOS

def smooth(t):
    t = max(0, min(1, t))
    return t*t*(3-2*t)

def interp(samples, x):
    x = max(0, min(len(samples)-1, x))
    i = int(x)
    return samples[i] + (samples[min(i+1,len(samples)-1)]-samples[i])*(x-i)

def eye():
    folder = ROOT / '入力/87_eyeL'
    x0,y0,x1,y1 = json.loads((folder/'curves.json').read_text())['box']
    trace = json.loads((folder/'closed.json').read_text())['line']
    assert all(b[0]==a[0]+1 for a,b in zip(trace,trace[1:]))
    closed = Image.open(folder/'eye87L_closed.png').convert('RGBA')
    s = closed.width // (x1-x0)
    rgb = closed.convert('RGB')
    alpha = ImageChops.multiply(closed.getchannel('A'),rgb.getchannel('G').point(lambda g:round(255*smooth((222-g)/42))))
    # 裾と毛先を含む採用線だけを移す。肌・二重や遠方の画素は転写しない。
    # 各列の元の線心を取り除いてから、新しい∩の線心に合わせる。
    result = Image.new('RGB',closed.size)
    mask = Image.new('L',closed.size)
    values = [y for x,y in trace]
    left,right = trace[0][0], trace[-1][0]
    for i in range(closed.width):
        x=x0+(i+.5)/s
        if not left-4<=x<=right+4:
            continue
        t=max(0,min(1,(x-left)/(right-left)))
        base=interp(values,x-left)
        peak=552-37*(4*t*(1-t))
        dy=round((peak-base)*s)
        lo=round((base-23-y0)*s); hi=round((base+10-y0)*s)
        strip=(i,lo,i+1,hi)
        a=alpha.crop(strip)
        # 端は元のまつ毛と同じ向きのまま細く消す。
        fade=smooth((x-left+4)/6)*smooth((right+4-x)/6)
        if fade<1:a=a.point(lambda v:round(fade*v))
        mask.paste(a,(i,lo+dy))
        result.paste(rgb.crop(strip),(i,lo+dy))
    for side,flip in [('L',False),('R',True)]:
        for kind,im in [('rgb',result),('mask',mask)]:
            (ImageOps.mirror(im) if flip else im).save(OUT/f'smileeye_{side}_{kind}.png')
    def center(frac,im):
        x=round((left+(right-left)*frac-x0)*s)
        active=[y for y in range(im.height) if im.getpixel((x,y))>=128]
        return round(y0+median(active)/s,2)
    return {'線心y_左端寄り_中央_右端寄り':[center(t,mask) for t in (.06,.5,.94)],'元閉じ目の中央y':round(interp(values,(right-left)/2),2)}

def mouth():
    # 06の薄い中央を含む全幅の線心。肌を含む小さな四角を拡大せず、
    # 幅方向は06の実測線、断面は86由来の高解像度の口線を使う。
    src = Image.open(ROOT/'90_assets/smile_rgb.png').convert('RGB')
    centers=[]; color=[]
    for x in range(2,32):
        column=[src.getpixel((x,y)) for y in range(src.height)]
        skin=median([column[0][1],column[-1][1]])
        weights=[max(0,skin-p[1]-3)**1.4 for p in column]
        centers.append(sum((y+.5)*w for y,w in enumerate(weights))/sum(weights))
        color.append(min(column,key=lambda p:p[1]))
    # 重心を平滑化して、元絵1pxの上下段差を消す。
    centers=[sum(w*interp(centers,i+d) for d,w in [(-1,.21),(0,.58),(1,.21)]) for i in range(len(centers))]
    pen=Image.open(ROOT/'90_assets/mouth90_neutral.png').convert('RGB')
    skin=Image.open(ROOT/'90_assets/mouth_clean_rgb.png').convert('RGB')
    s=16; out=Image.new('RGB',(src.width*s,src.height*s));mask=Image.new('L',out.size)
    for i in range(out.width):
        x=(i+.5)/s
        t=max(0,min(1,(x-2)/30));k=(x-2.5)
        # 左右とも実線の外側〜中程の断面を使う。色は06の列別の最暗画素。
        col=round(4*(49+22*(1-abs(2*t-1)))) if t<.5 else round(4*(126-22*(1-abs(2*t-1))))
        profile=[max(0,skin.getpixel((col,y))[1]-pen.getpixel((col,y))[1]) for y in range(116,204)]
        tip=max(profile); cy=sum(i*p**2 for i,p in enumerate(profile))/sum(p**2 for p in profile)
        # head_front換算で86と同じ線幅。中心の白ハイライトを含めない。
        ymid=interp(centers,k)
        fade=smooth((x-1.4)/1.45)*smooth((32.45-x)/1.5)
        taper=.28+.72*smooth(min(x-1.4,32.45-x)/3.2)
        rgb=tuple(round(interp([p[c] for p in color],k)) for c in range(3))
        for j in range(out.height):
            offset=(j+.5)/s-ymid
            sy=cy+offset*(25.7615/9)*4/taper
            a=0 if not 0<=sy<len(profile) else smooth(interp(profile,sy)/tip)
            mask.putpixel((i,j),round(255*fade*a))
            out.putpixel((i,j),rgb)
    out.save(OUT/'smile_rgb.png');mask.save(OUT/'smile_mask.png')
    return {'元の絵px':src.size,'再構成px':out.size,'線の出どころ':'依頼06 上段4の口の線心・色、依頼86由来の中立口の断面'}

def skin():
    original=Image.open(OLD/'face89_clean.png').convert('RGBA')
    head=Image.open(ROOT/'入力/head_front.png').convert('RGB')
    face=original.copy()
    cut=Image.new('L',face.size)
    # 旧本体alphaは眉の高さで横長に一斉に立ち上がる。上まぶたの影の領域だけ
    # 丸く残す。眉は元々独立した墨のみで、開眼・表情もそれぞれの線を持つ。
    for y in range(360,516):
        for x in range(228,800):
            u=x if x<512 else 1023-x
            zone=smooth((u-219)/43)*smooth((510-u)/47)*smooth((y-360)/31)*smooth((516-y)/28)
            if zone<=0:continue
            # 鼻寄りの淡い赤みを中心にする。頬と鼻の絵は入力89のまま。
            radius=((u-393)/125)**2+((y-489)/72)**2
            shade=.64*smooth(1-radius)
            r,g,b,a=original.getpixel((x,y))
            target=round(a*(1-zone+zone*shade))
            rgb=(r,g,b)
            # 実際の眉インクを外した眉より下の帯だけ、影の色を元絵から戻す。
            if 450<y<489:
                rgb=head.getpixel((x,y))
                weight=zone*smooth((y-450)/8)*smooth((489-y)/8)
                rgb=tuple(round(c+(n-c)*weight) for c,n in zip((r,g,b),rgb))
            face.putpixel((x,y),(*rgb,target))
            cut.putpixel((x,y),round(zone*(1-shade)*255))
    face.save(OUT/'face91_clean.png')
    for side in ('L','R'):
        box=json.loads((ROOT/('入力/87_eyeL/curves.json' if side=='L' else '入力/84_eye/eye84_curves.json')).read_text())['box']
        for kind in ('lid','closed'):
            im=Image.open(OLD/f'{side}_{kind}_skin89.png').convert('RGBA')
            zone=cut.crop(box).resize(im.size,Image.Resampling.BICUBIC)
            # 頬の補正と同様、暗線周囲のアンチエイリアスも保護する。
            ink=im.getchannel('G').point(lambda g:255 if g<205 else 0).filter(ImageFilter.MaxFilter(19))
            erase=ImageChops.subtract(zone,ink)
            im.putalpha(ImageChops.multiply(im.getchannel('A'),ImageOps.invert(erase)))
            im.save(OUT/f'{side}_{kind}_skin91.png')
    def boundary(im):
        alpha=im.getchannel('A')
        return [round(sum(abs(alpha.getpixel((x,y+1))-alpha.getpixel((x,y))) for x in range(300,446))/146,2) for y in (400,404,407)]
    return {'本体alphaの横146列平均行差_y400_404_407':{'89':boundary(original),'91':boundary(face)}}

if __name__=='__main__':
    metrics={'笑い目':eye(),'にっこり':mouth(),'眉間':skin()}
    (OUT/'素材の実測.json').write_text(json.dumps(metrics,ensure_ascii=False,indent=2))
    print(metrics)

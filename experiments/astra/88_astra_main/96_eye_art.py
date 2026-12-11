"""採用画像から中間を再作成。生成は通常のPython/Pillowで一度だけ。"""
from pathlib import Path
import math
import runpy
from statistics import median
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'96_素材'
A=runpy.run_path(str(ROOT/'94_swap_art.py'))
old=A['old']
size=A['SIZE']
X,Y=old['BOX'][:2]
smooth=A['smooth']
shift=A['translated']
blend=A['blend']
N=60

def generate():
    OUT.mkdir(exist_ok=True)
    curve,top,bottom,closed=A['ocular']['features']('L')
    trace=lambda fun:[(fun(X+(x+.5)/2)-Y)*2 for x in range(size[0])]
    open_y=trace(top)
    shut=trace(lambda x:min(max(top(x),closed(x)),max(top(x),bottom(x))))
    def tidy(values):
        return [median(values[max(0,x-2):x+3]) for x in range(len(values))]
    lid=old['source']('lid')
    start=tidy(A['upper_centers'](lid,open_y,True))
    ink=lid.getchannel('G').point(lambda v:255 if v<209 else 0).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(.7))
    lash=lid.copy()
    lash.putalpha(ImageChops.multiply(ink,lid.getchannel('A')))
    lash.paste((0,0,0,0),(0,0,size[0],(487-Y)*2))
    cut=Image.new('L',size)
    pen=ImageDraw.Draw(cut)
    for x,y in enumerate(open_y):pen.line((x,0,x,int(y+2)),fill=255)
    upper=lash.copy();upper.putalpha(ImageChops.multiply(lash.getchannel('A'),cut))
    lower=lash.copy();lower.putalpha(ImageChops.subtract(lash.getchannel('A'),upper.getchannel('A')))
    sclera=Image.open(ROOT/'入力/87_eyeL/eye87L_sclera.png').convert('RGB').resize(size,A['LZ']).convert('RGBA')
    eyeball=Image.alpha_composite(sclera,old['source']('iris'))
    short=old['curves']()['C'];neutral=old['source']('crease')
    targets={'笑い目':A['pair'](ROOT/'91_assets','smileeye_L')}
    centers={'笑い目':tidy(A['upper_centers'](targets['笑い目'],trace(lambda x:552-37*max(0,1-((x-357)/98)**2))))}
    for side in 'LR':
        end=Image.open(ROOT/'92_ocular'/f'{side}_closed_skin92.png').convert('RGBA').resize(size,A['LZ'])
        name='まばたき'+side
        targets[name]=end if side=='L' else ImageOps.mirror(end)
        centers[name]=tidy(A['upper_centers'](targets[name],trace(closed)))
    endj=A['pair'](ROOT/'93_素材','93_じと目_C_L')
    sheets={n:Image.new('RGBA',(4208,2352)) for n in ('じと目',*targets)}
    tables={s:Image.new('L',(520,64)) for s in 'LR'}
    for i in range(N+1):
        t=i/N
        base,crease_j=old['components'](.52*t)
        j=Image.alpha_composite(base,blend(neutral,short,smooth(t))) if i<N else endj
        A['pack_tile'](sheets['じと目'],j,i)
        g=old['grid'](min(.999,t))
        warp=lambda im,count:old['warp'](im,g,count)
        native_y=[a+(c-a)*t+(y-a)*(1-.60*t) for a,c,y in zip(open_y,shut,start)]
        up=warp(upper,35); low=warp(lower,35)
        crease=warp(neutral,19)
        # 眼球は顔のUVに固定し、開口の輪郭だけ移す。瞳孔の各列を個別に曲げない。
        cols=[k for k,(x,y) in enumerate(g[18]) if curve['xa']<=x<=curve['xb'] and g[26][k][1]-y>.03]
        mask=Image.new('L',size)
        if len(cols)>1:
            contour=[((g[r][k][0]-X)*2,(g[r][k][1]-Y)*2) for r,order in ((18,cols),(26,reversed(cols))) for k in order]
            ImageDraw.Draw(mask).polygon(contour,fill=255)
        mask=ImageChops.multiply(mask.filter(ImageFilter.GaussianBlur(.8)),ImageOps.invert(warp(lid,35).getchannel('A')))
        moves={}
        for name,end in targets.items():
            smile=name=='笑い目'
            # 笑い目の線心は開眼から∩へ直進。閉眼は50%の実メッシュから閉線まで直進。
            weight=t if smile else max(0,2*t-1)
            native_at_end=[c+(y-a)*.4 for a,c,y in zip(open_y,shut,start)]
            moves[name]=[weight*(e-z) for e,z in zip(centers[name],native_at_end)]
            dy=moves[name]
            eye=eyeball.copy();eye.putalpha(shift(mask,dy))
            bottom_ink=shift(low,dy)
            bottom_ink.putalpha(bottom_ink.getchannel('A').point(lambda a:round(a*(1-smooth((t-.76)/.24)))))
            top_ink=shift(up,dy)
            match=[n+d-e for n,d,e in zip(native_y,dy,centers[name])]
            f=smooth((t-.56)/.44)
            if f: top_ink=blend(top_ink,shift(end,match),f)
            frame=Image.alpha_composite(Image.alpha_composite(eye,bottom_ink),top_ink)
            if smile:
                overlay=crease.copy();gain=1-smooth(t/.86)
            else:
                overlay=blend(crease,short,max(0,min(1,(t-.06)/.24)))
                gain=max(0,min(1,(.93-t)/.23))
            overlay.putalpha(overlay.getchannel('A').point(lambda a:round(a*gain)))
            frame=Image.alpha_composite(frame,overlay) if i<N else end
            A['pack_tile'](sheets[name],frame,i)
        for s,table in tables.items():
            for x,(c,h) in enumerate(zip(moves['まばたき'+s],moves['笑い目'])):
                table.putpixel((x,i),round(255*max(0,min(1,.5+(c-h)/320))))
    for s,im in tables.items():im.save(OUT/f'96_笑閉位置{s}.png')
    for n,im in sheets.items():im.save(OUT/f'96_{n}.png')

if __name__=='__main__':generate()

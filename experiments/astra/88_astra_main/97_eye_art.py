"""97の途中素材。形と色の供給元は既存の上・下まつ毛、眼球、採用済みの閉線。"""
from pathlib import Path
from statistics import median
import math
import runpy
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'97_素材'
a=runpy.run_path(str(ROOT/'94_swap_art.py'))
old=a['old']
SIZE=a['SIZE']; X,Y=old['BOX'][:2]
smooth=a['smooth'];shift=a['translated']
N=60

def reslice(pic,old_rows,new_rows,scale):
    """列方向に位置と厚さだけを変える。透明色はPillowの乗算済み補間。"""
    h=SIZE[1]
    # Pillow MESHは逆写像。区切り座標を左右の列で共有する。
    offsets=[u-v/scale for u,v in zip(old_rows,new_rows)]
    edges=[offsets[0]]+[(p+q)/2 for p,q in zip(offsets,offsets[1:])]+[offsets[-1]]
    mesh=[((x,0,x+1,h),(x,b,x,h/scale+b,x+1,h/scale+c,x+1,c)) for x,(b,c) in enumerate(zip(edges,edges[1:]))]
    return pic.transform(SIZE,Image.Transform.MESH,mesh,Image.Resampling.BILINEAR)

def stroke_bounds(pic,centers):
    px=pic.load();top=[];bottom=[]
    for x,c in enumerate(centers):
        ys=[y for y in range(max(0,int(c)-46),min(SIZE[1],int(c)+28))
            if px[x,y][3]>90 and px[x,y][1]<158]
        top.append(ys[0] if ys else c-.7);bottom.append(ys[-1]+1 if ys else c+.7)
    return top,bottom

def fit_envelope(im,lo,hi,des_lo,des_hi):
    h=SIZE[1];params=[]
    for a,b,c,d in zip(lo,hi,des_lo,des_hi):
        m=max(.62,min(1.8,(b-a)/max(1.,d-c)))
        offset=(a+b-m*(c+d))*.5
        params.append((offset,offset+m*h))
    edge=[params[0]]+[((a+c)*.5,(b+d)*.5) for (a,b),(c,d) in zip(params,params[1:])]+[params[-1]]
    mesh=[((x,0,x+1,h),(x,v,x,w,x+1,z,x+1,y)) for x,((v,w),(y,z)) in enumerate(zip(edge,edge[1:]))]
    return im.transform(SIZE,Image.Transform.MESH,mesh,Image.Resampling.BILINEAR)

def area(mask):
    return sum(j*n for j,n in enumerate(mask.histogram()))/1020

def opacity(pic,weight):
    out=pic.copy()
    out.putalpha(out.getchannel('A').point(lambda v:round(v*weight)))
    return out

def interpolated(left,right,t):
    return [p+(q-p)*t for p,q in zip(left,right)]

def lower_support(aperture,lower):
    total=hits=0
    for gx in range(350,420):
        x=2*(gx-X)
        ys=[y for y in range(SIZE[1]) if aperture.getpixel((x,y))>=128]
        if not ys:continue
        edge=ys[-1];total+=1
        hits+=any((lambda c:c[1]<150 and c[3]>=110)(lower.getpixel((x,y)))
                  for y in range(max(0,edge-2),min(SIZE[1],edge+5)))
    return [hits,total]

def make():
    OUT.mkdir(exist_ok=True)
    curve,top,bot,closed=a['ocular']['features']('L')
    trace=lambda fn:[2*(fn(X+(i+.5)/2)-Y) for i in range(SIZE[0])]
    open_y=trace(top); shut=trace(lambda x:min(max(top(x),closed(x)),max(top(x),bot(x))))
    tidy=lambda xs:[median(xs[max(0,i-2):i+3]) for i in range(len(xs))]
    lid=old['source']('lid');start=tidy(a['upper_centers'](lid,open_y,True))
    ink=lid.getchannel('G').point(lambda g:255 if g<209 else 0).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(.7))
    lash=lid.copy();lash.putalpha(ImageChops.multiply(ink,lid.getchannel('A')))
    lash.paste((0,0,0,0),(0,0,SIZE[0],(487-Y)*2))
    cut=Image.new('L',SIZE);pen=ImageDraw.Draw(cut)
    for x,y in enumerate(open_y):pen.line((x,0,x,int(y+2)),fill=255)
    upper=lash.copy();upper.putalpha(ImageChops.multiply(lash.getchannel('A'),cut))
    lower=lash.copy();lower.putalpha(ImageChops.subtract(lash.getchannel('A'),upper.getchannel('A')))
    sclera=Image.open(ROOT/'入力/87_eyeL/eye87L_sclera.png').convert('RGB').resize(SIZE,a['LZ']).convert('RGBA')
    ball=Image.alpha_composite(sclera,old['source']('iris'))
    neutral=old['source']('crease');short=old['curves']()['C']
    targets={'笑い目':a['pair'](ROOT/'91_assets','smileeye_L')}
    ends={'笑い目':tidy(a['upper_centers'](targets['笑い目'],trace(lambda x:552-37*max(0,1-((x-357)/98)**2))))}
    for side in 'LR':
        dst=Image.open(ROOT/'92_ocular'/f'{side}_closed_skin92.png').convert('RGBA').resize(SIZE,a['LZ'])
        k='まばたき'+side
        targets[k]=dst if side=='L' else ImageOps.mirror(dst)
        ends[k]=tidy(a['upper_centers'](targets[k],trace(closed)))
    def native(t):
        return [p+(q-p)*t+(c-p)*(1-.60*t) for p,q,c in zip(open_y,shut,start)]
    def baseline(t):
        grid=old['grid'](t)
        cols=[j for j,(x,y) in enumerate(grid[18]) if curve['xa']<=x<=curve['xb'] and grid[26][j][1]-y>.03]
        contour=[((grid[r][j][0]-X)*2,(grid[r][j][1]-Y)*2) for r,order in ((18,cols),(26,reversed(cols))) for j in order]
        mask=Image.new('L',SIZE);ImageDraw.Draw(mask).polygon(contour,fill=255)
        mask=ImageChops.multiply(mask.filter(ImageFilter.GaussianBlur(.8)),ImageOps.invert(old['warp'](lid,grid,35).getchannel('A')))
        u=[];l=[]
        for x,y0 in enumerate(native(t)):
            ys=[y for y in range(SIZE[1]) if mask.getpixel((x,y))>=128]
            u.append(ys[0] if ys else y0);l.append(ys[-1]+1 if ys else y0)
        return mask,old['warp'](lower,grid,35),u,l
    bases={v:baseline(v) for v in (0.,.5)}
    sheets={k:Image.new('RGBA',(4208,2352)) for k in targets}
    tables={s:Image.new('L',(520,64)) for s in 'LR'}
    old_b={s:Image.open(ROOT/'96_素材'/f'96_まばたき{s}.png') for s in 'LR'}
    proofs=[];borders={}
    baseline_area={}
    for v,(mask,bottom,hi,lo) in bases.items():
        up=old['warp'](upper,old['grid'](v),35)
        baseline_area[v]=area(ImageChops.multiply(ImageChops.multiply(mask,ImageOps.invert(bottom.getchannel('A'))),ImageOps.invert(up.getchannel('A'))))
    bounds={k:stroke_bounds(pic,ends[k]) for k,pic in targets.items()}
    for i in range(N+1):
        t=i/N;g=old['grid'](min(.999,t));up=old['warp'](upper,g,35)
        ctr=native(t);positions={}
        for name,end in targets.items():
            smile=name=='笑い目';base=0. if smile else .5
            u=max(0.,(t-base)/(1-base))
            center=interpolated(native(base),ends[name],u) if t>=base else ctr
            positions[name]=center
            if not smile and i<=30:
                x=3+(i%8)*526;y=3+(i//8)*294
                frame=old_b[name[-1]].crop((x,y,x+520,y+288))
            elif i==60:frame=end
            else:
                mask,low,hi,lo=bases[base]
                # 線心だけでなく上縁・下縁を同位置へ写してから筆致を渡す。
                # 太さや毛先の違う二本を、そのまま半透明で重ねない。
                top_ink=shift(up,[v-c for v,c in zip(center,ctr)])
                f=smooth((t-.51)/.49)
                if f:
                    ol,oh=stroke_bounds(top_ink,center);el,eh=bounds[name]
                    left=interpolated(ol,[y+c-e for y,c,e in zip(el,center,ends[name])],f)
                    right=interpolated(oh,[y+c-e for y,c,e in zip(eh,center,ends[name])],f)
                    top_ink=a['blend'](fit_envelope(top_ink,ol,oh,left,right),
                                       fit_envelope(end,el,eh,left,right),f)
                ceiling=interpolated(hi,[v-.8 for v in bounds[name][1]],u)
                gain=.90*smooth((t-(.30 if smile else .52))/(.31 if smile else .18))
                region=Image.new('L',(SIZE[0],1))
                for x in range(SIZE[0]):
                    original=X+(x+.5)/2
                    region.putpixel((x,0),round(255*gain*smooth((original-305)/30)*smooth((450-original)/18)))
                region=region.resize(SIZE)
                free=ImageOps.invert(top_ink.getchannel('A'))
                def opening(height):
                    floor=[v+(z-h)*height for v,z,h in zip(ceiling,lo,hi)]
                    aperture=reslice(mask,hi,ceiling,height)
                    lower_art=reslice(low,lo,floor,max(.10,1-.90*u))
                    rim=reslice(end,ends[name],floor,.17)
                    rim.putalpha(ImageChops.multiply(rim.getchannel('A'),region))
                    lower_art=Image.alpha_composite(lower_art,rim)
                    visible=ImageChops.multiply(ImageChops.multiply(aperture,free),ImageOps.invert(lower_art.getchannel('A')))
                    return aperture,lower_art,area(visible)
                # 上下の線を重ねた後の可視眼球面積に合わせる。白目だけの列で速度を決めない。
                target=baseline_area[base]*(1-u)*(1-(.16 if smile else .02)*u)
                height=1-u;low_h,high_h=.0001,1.30
                for it in range(10):
                    aperture,bot_ink,measured=opening(height)
                    if abs(measured-target)<max(2,baseline_area[base]*.0015):break
                    if measured>target:high_h=height
                    else:low_h=height
                    height=(low_h+high_h)*.5
                eye=ball.copy();eye.putalpha(aperture)
                frame=Image.alpha_composite(Image.alpha_composite(eye,bot_ink),top_ink)
                if smile:
                    # 96の二重は閉眼格子に従い、持ち上がる笑い線の上に被っていた。
                    # 中立の位置で消し、上まつ毛から3元絵px以内には出さない。
                    crease=opacity(neutral,1-smooth(t/.27))
                    if t<.27:
                        clear=Image.new('L',SIZE);pen=ImageDraw.Draw(clear)
                        for x,v in enumerate(center):
                            pen.line((x,0,x,int(v-10)),fill=255)
                        crease.putalpha(ImageChops.multiply(crease.getchannel('A'),clear))
                        frame=Image.alpha_composite(frame,crease)
                else:
                    frame=Image.alpha_composite(frame,opacity(short,max(0,min(1,(.93-t)/.23))))
                if name in ('笑い目','まばたきL'):
                    # この開口のうち上下の線に覆われていない割合（実際の眼球寄与）。
                    uncovered=ImageChops.multiply(aperture,ImageOps.invert(bot_ink.getchannel('A')))
                    uncovered=ImageChops.multiply(uncovered,ImageOps.invert(top_ink.getchannel('A')))
                    hist=uncovered.histogram()
                    proofs.append((name,i,round(sum(j*c for j,c in enumerate(hist))/255/4,2)))
                    if name=='まばたきL' and i in (45,48,51):
                        borders[str(i)]=lower_support(aperture,bot_ink)
            a['pack_tile'](sheets[name],frame,i)
        for side,table in tables.items():
            for x,(c,s) in enumerate(zip(positions['まばたき'+side],positions['笑い目'])):
                table.putpixel((x,i),round(255*max(0,min(1,.5+(c-s)/320))))
    for k,p in sheets.items():p.save(OUT/f'97_{k}.png')
    for s,p in tables.items():p.save(OUT/f'97_笑閉位置{s}.png')
    import json
    (OUT/'97_下縁計測.json').write_text(json.dumps(borders))
    (OUT/'97_眼球寄与面積.json').write_text(json.dumps(proofs,ensure_ascii=False))
if __name__=='__main__':make()

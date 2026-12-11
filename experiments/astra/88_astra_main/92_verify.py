"""実メッシュと同じ格子・ドライバーの係数で、元の肌に口をPILで正面投影する。"""
from pathlib import Path
from bisect import bisect_right
from functools import lru_cache
import math,json,runpy
from PIL import Image,ImageDraw,ImageFont,ImageChops,ImageStat

root=Path(__file__).resolve().parent
m=runpy.run_path(str(root/'92_mouth_build.py'));assets=m['ASSETS']
cols=json.loads((assets/'columns.json').read_text());ids=m['IDS'];labels=m['NAMES']
origin=(459,698,565,782);scale=3
n=m['COLS'];lerp=m['lerp'];bounds=m['bounds_for']
lin=[m['lin'](v) for v in range(256)]
gamma=[m['srgb'](v/8192) for v in range(8193)]
def encoded(x):return gamma[max(0,min(8192,round(x*8192)))]
old=root/'90_assets';neutral=Image.open(old/'mouth90_neutral.png').convert('RGB')
clean=Image.composite(Image.open(old/'mouth_clean_rgb.png'),neutral,Image.open(old/'mouth_erase_mask.png'))
def background(cap):
    base=Image.open(root/'入力/head_front.png').convert('RGB').crop(origin).resize((106*scale,84*scale),Image.Resampling.BICUBIC)
    rect=(424,676,600,750)
    base.paste(cap.resize(((rect[2]-424)*scale,(rect[3]-676)*scale),Image.Resampling.LANCZOS),((424-origin[0])*scale,(676-origin[1])*scale))
    return base
background0=background(neutral);under=background(clean)
tex={}
for stem in ('omega','pen',*ids[:-1]):
    rgb=Image.open(assets/(stem+'_rgb.png')).convert('RGB');alpha=Image.open(assets/(stem+'_mask.png')).convert('L')
    tex[stem]=(rgb.load(),alpha.load(),rgb.width,rgb.height)
def sample(poses,measure=False):
    (rest,mid,end),weights=m['coefficients'](poses)
    t=sum(poses);join,_=m['phases'](t)
    pen=min(1.,max(0.,(join-.70)/.30))
    if t==0:return background0.copy(),None
    im=under.copy();pix=im.load();alpha=Image.new('L',im.size);am=alpha.load()
    for part in ('inside','ink'):
        vs=sum(poses[:5])
        if part=='inside':
            if not vs or t<=.22:continue
            styles=[(id,w/vs) for id,w in zip(ids[:5],poses[:5]) if w>0]
        else:
            if end>=.68 and poses[5]==0:continue
            styles=[(s,w) for s,w in [('omega',1-pen),('pen',pen)] if w>0]
        for side in (0,1):
            start=side*(n+1);grid=[]
            for i in range(start,start+n+1):
                def coordinates(id,phase):
                    col=cols[id][i];x,top,bot=bounds(col,part,phase,id=='smile')
                    return (x,top,bot,m['row_y'](col,part,phase,id=='smile',.375))
                a=coordinates('a','rest')
                v=[rest*g for g in a]
                for id,w in zip(ids,weights):
                    if w==0:continue
                    for phase,q in [('mid',mid),('end',end)]:
                        b=coordinates(id,phase)
                        for j in range(4):v[j]+=b[j]*q*w
                if part=='ink':
                    fold=sum(weights[:5])*(min(1,end/.68)-end)*(6-.0001)
                    v[1]+=fold;v[2]-=fold;v[3]+=.25*fold
                grid.append(v)
            xs=[v[0] for v in grid]
            assert all(b>a for a,b in zip(xs,xs[1:]))
            for ix in range(max(0,math.ceil((xs[0]-origin[0])*scale-.5)),min(im.width,math.ceil((xs[-1]-origin[0])*scale-.5))):
                x=origin[0]+(ix+.5)/scale
                k=max(0,min(n-1,bisect_right(xs,x)-1));frac=(x-xs[k])/(xs[k+1]-xs[k])
                y0=lerp(grid[k][1],grid[k+1][1],frac);y1=lerp(grid[k][2],grid[k+1][2],frac)
                ym=lerp(grid[k][3],grid[k+1][3],frac)
                assert y1>=y0-1e-8
                u=(side+(k+frac)/n)/2
                for iy in range(max(0,math.ceil((y0-origin[1])*scale-.5)),min(im.height,math.ceil((y1-origin[1])*scale-.5))):
                    gy=origin[1]+(iy+.5)/scale
                    v=.375*(gy-y0)/max(1e-10,ym-y0) if gy<ym else .375+.625*(gy-ym)/max(1e-10,y1-ym)
                    total=0;rgb=[0.,0.,0.]
                    for stem,w in styles:
                        pc,ac,ww,hh=tex[stem]
                        tx=max(0,min(ww-1,int(u*ww)));ty=max(0,min(hh-1,int(v*hh)))
                        aw=ac[tx,ty]/255*w
                        if not aw:continue
                        total+=aw
                        color=pc[tx,ty]
                        for j in range(3):rgb[j]+=aw*lin[color[j]]
                    if total:
                        prev=pix[ix,iy]
                        pix[ix,iy]=tuple(encoded(c+(1-total)*lin[b]) for c,b in zip(rgb,prev))
                        am[ix,iy]=round(total*255+(1-total)*am[ix,iy])
    return im,alpha

def digest_pose(im,alpha):
    comp=alpha.point(lambda a:255 if a>=128 else 0);bbox=comp.getbbox()
    if not bbox:return {}
    x0,y0,x1,y1=bbox
    active_cols=[x for x in range(x0,x1) if comp.crop((x,0,x+1,comp.height)).getbbox()]
    intervals=1+sum(b>a+1 for a,b in zip(active_cols,active_cols[1:]))
    dark=ImageChops.subtract(under,im).getchannel('G').point(lambda c:255 if c>65 else 0)
    dark_cols=[x for x in range(im.width) if dark.crop((x,0,x+1,im.height)).getbbox()]
    return {'幅px':round((x1-x0)/scale,2),'高さpx':round((y1-y0)/scale,2),'横の連続区間数':intervals,
            '暗線の横の連続区間数':1+sum(b>a+1 for a,b in zip(dark_cols,dark_cols[1:])),
            '最暗G':im.crop(bbox).getchannel('G').getextrema()[0]}

def components(alpha):
    mask=alpha.point(lambda v:255 if v>=128 else 0);count=0
    while (b:=mask.getbbox()):
        y=b[1];x=mask.crop((0,y,mask.width,y+1)).getbbox()[0]
        ImageDraw.floodfill(mask,(x,y),0)
        count+=1
    return count

def stroke_stats(im):
    from statistics import median
    green=im.getchannel('G');counts=[];inks=[]
    for x in range(im.width):
        col=[green.getpixel((x,y)) for y in range(im.height)]
        dark=min(col)
        if dark<150:
            inks.append(dark)
            counts.append(sum(v<(230+dark)/2 for v in col)/scale)
    return {'有効列の中心G中央値':median(inks),'半値線幅中央値px':round(median(counts),3)}

def oblique_check(label,im,alpha):
    # 実写と同じ30%/75%の行で輪郭の中央を測る。PIL側は遮蔽・照明を含まない。
    from math import sqrt
    old=Image.open(root/'92_口の途中'/f'45度_{label}_100.png').convert('RGB')
    ne=Image.open(root/'92_口の途中/45度_あ_000.png').convert('RGB')
    msk=ImageChops.subtract(ne,old).getchannel('G').point(lambda v:255 if v>30 else 0)
    def centers(mask,project):
        mids=[]
        for y in range(mask.height):
            row=mask.crop((0,y,mask.width,y+1)).getbbox()
            if row:mids.append((project(row[0])+project(row[2]-1))/2)
        return round(mids[int((len(mids)-1)*.75)]-mids[int((len(mids)-1)*.30)],3)
    def project(px):
        x=origin[0]+(px+.5)/scale
        return 2.13/sqrt(2)*(x-512+1024*3.0788*.00018*((x-512)/50)**2)
    return {'91撮影_中心横ずれpx':centers(msk,lambda x:x),'92支持面を45度に投影した予測px':centers(alpha.point(lambda a:255 if a>=128 else 0),project)}

def lower_lip_width(im):
    """口の中央列の下端で、肌とのG差がピークの80%→20%に減る距離。"""
    cfg=runpy.run_path(str(root/'90_mouth_settings.py'))
    box=cfg['pose_box']('B','お',1,cfg['metadata']())
    rgb=Image.open(old/'o_rgb.png').convert('RGB')
    mask=Image.open(old/'o_mask.png').convert('L')
    def distance(samples):
        peak=max(samples);start=samples.index(peak)
        def edge(ratio):
            k=next(j for j in range(start+1,len(samples)) if samples[j]<=ratio*peak)
            return k-1+(samples[k-1]-ratio*peak)/(samples[k-1]-samples[k])
        return round((edge(.2)-edge(.8))/scale,2)
    before=[];after=[]
    x=round(scale*(512-origin[0]))
    for y in range(round(scale*(754-origin[1])),round(scale*(770-origin[1]))):
        gy=origin[1]+(y+.5)/scale;bg=under.getpixel((x,y))[1]
        ix=(512-box[0])/(box[2]-box[0])*mask.width-.5
        j=(gy-box[1])/(box[3]-box[1])*mask.height-.5
        j=min(mask.height-1,max(0,j));iy=int(j);ny=min(iy+1,mask.height-1)
        vals=[]
        for row in (iy,ny):
            cov=mask.getpixel((int(ix),row))/255
            tone=lin[rgb.getpixel((int(ix),row))[1]]
            vals.append(bg-encoded(cov*tone+(1-cov)*lin[bg]))
        before.append(lerp(*vals,j-iy));after.append(bg-im.getpixel((x,y))[1])
    return {'91元絵px':distance(before),'92元絵px':distance(after)}
def make():
    vals=(0,.1,.2,.35,.5,.75,1)
    page=Image.new('RGB',(1540,1635),'#fbf8f3');d=ImageDraw.Draw(page)
    def mark(x,y,s,size):
        d.text((x,y),s,font=ImageFont.truetype('/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc',size),fill='#392c29')
    mark(22,8,'候補6　閉じたωから各表情へ',32)
    mark(630,22,'上は91の撮影　下は92のPIL正面合成　｜　口は案B',20)
    for i,t in enumerate(vals):mark(170+195*i,76,str(t),21)
    metrics={'45度':{},'線の太さと濃さ':{'中立':stroke_stats(background0)}}
    # 92の実写は横420px。既知の案B幅64px、顔の縦横投影倍率にそろえる。
    # 顔元絵の固定窓 x459..565, y698..782。表示時も縦横比を保つ。
    def tile(im):
        return im.resize((151,119),Image.Resampling.LANCZOS)
    for row,(idx,label) in enumerate(zip(ids,labels)):
        y=110+row*218
        mark(12,y+81,label,20);mark(92,y+19,'91',15);mark(92,y+121,'92',15)
        metrics[label]={}
        for i,t in enumerate(vals):
            fn=root/'92_口の途中'/f'正面_{label if t else "あ"}_{round(t*100):03d}.png'
            photo=Image.open(fn).convert('RGB')
            # 実際の90/91の近接カメラ (420x300、元絵に対して x2.13・y2.26)。
            photo=photo.crop((97,110,323,300))
            x=140+i*195
            # 比較枠は同一倍率で、下方余白を削る。上下とも切る元絵領域は一定。
            def fit(im):return im.resize((141,105),Image.Resampling.LANCZOS)
            page.paste(fit(photo),(x,y))
            poses=[0.]*6;poses[row]=t
            im,alpha=sample(poses)
            page.paste(fit(im),(x,y+106))
            if alpha:metrics[label][str(t)]=digest_pose(im,alpha)
            if t in (.1,.2,.35):assert metrics[label][str(t)]['暗線の横の連続区間数']==(1 if t==.35 else 2)
            if t==1 and label in ('あ','お'):metrics['45度'][label]=oblique_check(label,im,alpha)
            if t==1 and label=='お':metrics['おの下縁_中心列G差80から20パーセント']=lower_lip_width(im)
            if t==1 and label=='にっこり':metrics['線の太さと濃さ'][label]=stroke_stats(im)
    mark(20,1441,'2つの口を各0.5で混ぜた例',23)
    for i,(label,p) in enumerate([('あ ＋ い',[.5,.5,0,0,0,0]),('にっこり ＋ あ',[.5,0,0,0,0,.5])]):
        x=470+i*390;mark(x,1440,label,19);im,alpha=sample(p)
        page.paste(tile(im),(x,1475));metrics[label]=digest_pose(im,alpha)
        metrics[label]['口の連結成分']=components(alpha)
        assert metrics[label]['口の連結成分']==1
    small,alpha=sample([.001,0,0,0,0,0])
    diff=ImageChops.difference(small,background0)
    metrics['中立と0.001の同位置RGB平均絶対差']=ImageStat.Stat(diff).mean
    page.save(root/'_viz92.png')
    (assets/'PIL測定.json').write_text(json.dumps(metrics,ensure_ascii=False,indent=2))
    print(metrics['あ'],metrics['にっこり ＋ あ'],metrics['中立と0.001の同位置RGB平均絶対差'])
if __name__=='__main__':make()

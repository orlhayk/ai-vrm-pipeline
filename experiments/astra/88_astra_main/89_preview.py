"""各キー1の正面PIL見本と寸法・原因照合。GPUの画像ではない。"""
import json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont,ImageChops,ImageStat
from statistics import mean
import runpy
c=runpy.run_path(str(Path(__file__).with_name('89_common.py')))
root=c['ROOT']; a=c['ASSETS']; g=c['G']; inp=root/'入力'
font=lambda s:ImageFont.truetype('/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc',s)
def paste(im,t,box):
    l,u,r,d=[round(v) for v in box]
    t=t.resize((r-l,d-u),Image.Resampling.LANCZOS)
    im.paste(t.convert('RGB'),(l,u),t.getchannel('A'))
def rgba(stem):
    im=Image.open(a/(stem+'_rgb.png')).convert('RGBA')
    im.putalpha(Image.open(a/(stem+'_mask.png')).convert('L'))
    return im
head=Image.open(inp/'head_front.png').convert('RGB')
base=Image.open(inp/'86_mouth/mouth86.png').convert('RGBA')
mouthbox=(424,676,600,750)
def mouth(label):
    im=head.copy()
    cap=base.copy()
    if label:
        clean=Image.open(a/'mouth_clean_rgb.png');m=Image.open(a/'mouth_erase_mask.png')
        col=Image.composite(clean,cap.convert('RGB'),m);col.putalpha(cap.getchannel('A'));cap=col
    paste(im,cap,mouthbox)
    if label:
        f=g['mouths'][label];paste(im,rgba(f['id']),f['box'])
    return im
clean=Image.open(a/'face89_clean.png').convert('RGBA')
def underlying(box):
    body=head.crop(box)
    patch=clean.crop(box)
    # 表情の顔面内だけは元のインクを消す。元画像の外周線は維持する。
    skin=Image.new('RGB',patch.size,(254,232,226));skin.paste(patch.convert('RGB'),mask=patch.getchannel('A'))
    return skin
def eyeview(stem):
    im=head.copy()
    for side,box in [('L',(224,462,484,606)),('R',(540,462,800,606))]:
        p=underlying(box)
        # 本体貼りの外は元絵の輪郭を残す。
        zone=Image.new('L',p.size);draw=ImageDraw.Draw(zone)
        if side=='L':draw.polygon([(13,38),(44,12),(240,4),(259,131),(52,139),(30,100)],fill=255)
        else:draw.polygon([(247,38),(216,12),(20,4),(1,131),(208,139),(230,100)],fill=255)
        from PIL import ImageFilter
        im.paste(p,box[:2],zone.filter(ImageFilter.GaussianBlur(2)))
        paste(im,rgba(stem+'_'+side),box)
    return im
def browview(kind):
    im=head.copy()
    for side,b in g['brows'].items():
        box=b['box']
        from PIL import ImageFilter
        old_ink=head.crop(box).getchannel('G').point(lambda g:255 if g<220 else 0).filter(ImageFilter.MaxFilter(13)).filter(ImageFilter.GaussianBlur(1))
        im.paste(clean.crop(box).convert('RGB'),box[:2],old_ink)
        tex=rgba('brow_'+side).resize((box[2]-box[0],box[3]-box[1]),Image.Resampling.LANCZOS)
        for x in range(tex.width):
            gx,gy=c['brow_xy'](kind,side,box[0]+x,box[1],box)
            strip=tex.crop((x,0,x+1,tex.height))
            im.paste(strip.convert('RGB'),(round(gx),round(gy)),strip.getchannel('A'))
    return im
sheet=Image.new('RGB',(1200,1080),'#faf7f3');d=ImageDraw.Draw(sheet)
def put(x,y,im,region,size):
    cut=im.crop(region);cut.thumbnail(size,Image.Resampling.LANCZOS);sheet.paste(cut,(x+(size[0]-cut.width)//2,y))
def title(x,y,s,sz=20):d.text((x,y),s,font=font(sz),fill='#352923')
title(16,8,'候補6　表情の正面確認（PIL）',26)
for i,label in enumerate(g['mouths']):
    x=10+i*198;im=mouth(label)
    title(x+7,58,label)
    put(x,91,im,(195,330,827,866),(190,165))
    put(x,265,im,(399,650,625,830),(190,152))
title(16,430,'まゆ　元絵の山と毛先を含む格子',21)
for i,n in enumerate(('まゆ_上げ','まゆ_下げ','まゆ_怒り','まゆ_困り')):
    x=12+i*296;title(x+6,469,n.replace('まゆ_',''))
    put(x,503,browview(n),(237,354,785,590),(282,126))
title(16,646,'目　左右とも同じ元絵から折り返し',21)
for i,(k,s) in enumerate([('笑い目','smileeye'),('じと目','jito'),('おどろき','wide')]):
    x=12+i*394;title(x+6,685,k)
    put(x,717,eyeview(s),(232,377,792,602),(378,156))
title(16,882,'「あ」の大きさ　左から依頼06の設定画、88のBlender撮影、89のPIL配置',19)
for i,(im,box) in enumerate([(Image.open(a/'依頼06_目標_正面.png'),(123,640,337,798)),
    (Image.open(root/'88_shots/口正面_あ.png'),(99,180,661,548)),(mouth('あ'),(228,476,796,866))]):
    put(16+i*390,917,im,box,(370,151))
sheet.save(root/'_viz89.png')

# 既存88の同一カメラの中立・あから採取。旧口線と新口の内側は除外。
old=Image.open(root/'mouth88_A.png').convert('RGBA')
opened=Image.open(root/'88_shots/口正面_あ.png').convert('RGB')
neutral=Image.open(root/'88_shots/顔全体_開.png').convert('RGB')
def project(x,y):
    return (round(380+760/.26*(x/1024-.49996)/3.0788),round(280-760/.26*((1-y/1024+3.7467)/2.9124-1.43)))
bins=[[] for k in range(11)];xs=[];ys=[]
for y in range(676,750):
    for x in range(424,600):
        if abs(x-512)<54 and 693<y<733:continue
        alpha=old.getpixel(((x-424)*4+2,(y-676)*4+2))[3]/255
        pos=project(x+.5,y+.5);dg=neutral.getpixel(pos)[1]-opened.getpixel(pos)[1]
        bins[int(alpha*10)].append(dg);xs.append(alpha*(1-alpha));ys.append(dg)
mx,my=mean(xs),mean(ys)
corr=sum((x-mx)*(y-my) for x,y in zip(xs,ys))/(sum((x-mx)**2 for x in xs)*sum((y-my)**2 for y in ys))**.5
alpha0=[p[:3] for p in old.getdata() if p[3]==0]
small=Image.open(a/'a_mask.png').convert('L')
cheek=(400,345,620,470)
d1=Image.open(root/'89_diag/A_面あり.png').convert('RGB').crop(cheek)
d2=Image.open(root/'89_diag/B_面なし.png').convert('RGB').crop(cheek)
ss=ImageStat.Stat(ImageChops.difference(d1,d2))
m0=Image.open(inp/'face_paste_front_noeyeRL.png')
result={'old_alpha0_count':len(alpha0),'old_alpha0_black':alpha0.count((0,0,0)),'ring_pixels':len(xs),
        'old_ring_corr_with_alpha_times_one_minus_alpha':round(corr,4),
        'green_darkening_by_alpha_decile':[round(mean(b),3) if b else None for b in bins],
        'cheek_AB_ROI':cheek,'cheek_AB_mean_abs_rgb':ss.mean,'cheek_AB_max_rgb':[v[1] for v in ss.extrema],
        'face_rgba_before_after':{str(p):[m0.getpixel(p),clean.getpixel(p)] for p in [(710,592),(720,592),(729,600),(745,610),(680,471)]},
        'brows':g['brows'],'mouths':g['mouths']}
(a/'PIL照合.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))

plate=Image.new('RGB',(960,540),'#faf7f3')
pd=ImageDraw.Draw(plate)
pd.text((14,10),'目じりの下　司令役の同一カメラと、本体テクスチャの比較',font=font(22),fill='#352923')
def panel(col,row,label,im):
    x=12+col*474;y=55+row*240
    pd.text((x,y),label,font=font(17),fill='#352923')
    im=im.copy();im.thumbnail((455,201),Image.Resampling.LANCZOS)
    plate.paste(im,(x+(455-im.width)//2,y+30))
for i,f in enumerate(['A_面あり.png','B_面なし.png']):
    panel(i,0,['88・目の面あり','88・目の面なし'][i],Image.open(root/'89_diag'/f).crop((235,190,725,465)))
for i,im in enumerate([m0,clean]):
    tex=im.crop((563,571,776,655))
    skin=Image.new('RGB',tex.size,(254,232,226))
    skin.paste(tex.convert('RGB'),mask=tex.getchannel('A'))
    panel(i,1,['88・本体の頬色を表示する範囲','89・元絵の頬色を広く表示（PIL）'][i],skin.resize((426,168),Image.Resampling.LANCZOS))
plate.save(root/'89_頬の比較.png')

"""旧素材を層別に再現して保存済みRGBAと照合。97の面積・線・Yの上限をPILで点検。"""
from pathlib import Path
from statistics import median
import json,runpy
from PIL import Image,ImageChops,ImageDraw,ImageFilter,ImageFont,ImageOps
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'97_素材'
art=runpy.run_path(str(ROOT/'97_eye_art.py'))
a=art['a'];old=a['old'];S=a['SIZE'];X,Y=old['BOX'][:2]
tile=runpy.run_path(str(ROOT/'96_verify.py'))['tile']
font=ImageFont.truetype('/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc',18)
def analyse96():
    c,top,bot,closed=a['ocular']['features']('L')
    trace=lambda fn:[(fn(X+(i+.5)/2)-Y)*2 for i in range(S[0])]
    up_y=trace(top);shut=trace(lambda x:min(max(top(x),closed(x)),max(top(x),bot(x))))
    tidy=lambda v:[median(v[max(0,i-2):i+3]) for i in range(len(v))]
    sm=a['smooth'];shift=a['translated'];src=old['source'];lid=src('lid')
    start=tidy(a['upper_centers'](lid,up_y,True))
    al=lid.getchannel('G').point(lambda v:255 if v<209 else 0).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(.7))
    layer=lid.copy();layer.putalpha(ImageChops.multiply(lid.getchannel('A'),al));layer.paste((0,0,0,0),(0,0,S[0],(487-Y)*2))
    cut=Image.new('L',S);pen=ImageDraw.Draw(cut)
    for x,y in enumerate(up_y):pen.line((x,0,x,int(y+2)),fill=255)
    up=layer.copy();up.putalpha(ImageChops.multiply(cut,layer.getchannel('A')))
    low=layer.copy();low.putalpha(ImageChops.subtract(layer.getchannel('A'),up.getchannel('A')))
    neutral=src('crease')
    target=a['pair'](ROOT/'91_assets','smileeye_L')
    end=tidy(a['upper_centers'](target,trace(lambda x:552-37*max(0,1-((x-357)/98)**2))))
    close=Image.open(ROOT/'92_ocular/L_closed_skin92.png').convert('RGBA').resize(S,a['LZ'])
    end_b=tidy(a['upper_centers'](close,trace(closed)))
    sclera=Image.open(ROOT/'入力/87_eyeL/eye87L_sclera.png').convert('RGB').resize(S,a['LZ']).convert('RGBA')
    ball=Image.alpha_composite(sclera,src('iris'));bg=old['skin']()
    sheet=Image.open(ROOT/'96_素材/96_笑い目.png')
    areas={};diagnosis={};lower={}
    for i in sorted(set(range(0,61,6))|{45,51}):
        t=i/60
        if t==1:areas[i]=0;continue
        grid=old['grid'](t)
        warp=lambda p,n:old['warp'](p,grid,n)
        ct=[p+(q-p)*t+(v-p)*(1-.60*t) for p,q,v in zip(up_y,shut,start)]
        final=[c+(y-p)*.4 for p,c,y in zip(up_y,shut,start)]
        move=[t*(e-z) for e,z in zip(end,final)]
        cols=[k for k,(x,y) in enumerate(grid[18]) if c['xa']<=x<=c['xb'] and grid[26][k][1]-y>.03]
        contour=[((grid[r][k][0]-X)*2,(grid[r][k][1]-Y)*2) for r,order in ((18,cols),(26,reversed(cols))) for k in order]
        mask=Image.new('L',S);ImageDraw.Draw(mask).polygon(contour,fill=255)
        mask=ImageChops.multiply(mask.filter(ImageFilter.GaussianBlur(.8)),ImageOps.invert(warp(lid,35).getchannel('A')))
        aperture=shift(mask,move);eye=ball.copy();eye.putalpha(aperture)
        bottom=art['opacity'](shift(warp(low,35),move),1-sm((t-.76)/.24))
        top_layer=shift(warp(up,35),move)
        if t>.56:
            top_layer=a['blend'](top_layer,shift(target,[v+d-e for v,d,e in zip(ct,move,end)]),sm((t-.56)/.44))
        before=Image.alpha_composite(Image.alpha_composite(eye,bottom),top_layer)
        crease=art['opacity'](warp(neutral,19),1-sm(t/.86))
        after=Image.alpha_composite(before,crease)
        assert after.tobytes()==tile(sheet,i).tobytes(),('96素材の再現',i)
        left=aperture
        for part in (bottom,top_layer,crease):
            left=ImageChops.multiply(left,ImageOps.invert(part.getchannel('A')))
        areas[i]=round(art['area'](left),2)
        if i in (18,24,30):
            p=Image.alpha_composite(bg,before).getchannel('G')
            z=Image.alpha_composite(bg,after).getchannel('G')
            diff=ImageChops.difference(p,z)
            # 視認された「線の上」に限る。まつ毛の暗線上で二重の有無だけが違う画素。
            overlap=ImageChops.multiply(top_layer.getchannel('A').point(lambda v:255 if v>180 else 0),diff.point(lambda v:255 if v>=5 else 0))
            diagnosis[i]={'まつ毛上の変化画素_2倍素材':overlap.histogram()[255],
                          'G最大差':ImageChops.multiply(overlap,diff).getextrema()[1]}
        if i in (45,48,51):
            dy=[max(0,2*t-1)*(e-z) for e,z in zip(end_b,final)]
            lower[i]=art['lower_support'](shift(mask,dy),art['opacity'](shift(warp(low,35),dy),1-sm((t-.76)/.24)))
    return areas,diagnosis,lower

def source_photo_measure():
    def xy(x,y):return round(520+(x/1024-.49996)/3.0788*1040/.202),round(200-((1-y/1024+3.7467)/2.9124-1.448)*1040/.202)
    result={}
    for pct in [0,10,20,30,40,50,100]:
        im=Image.open(ROOT/'96_shots'/f'96_X_髪なし_正面_両目_笑い目_{pct:03}.png').convert('RGB')
        counts=[]
        for x in range(352,380):
            pix=[im.getpixel(xy(x,y)) for y in range(499,588)]
            counts.append(sum(60<g<213 and r-g>29 and b<201 for r,g,b in pix))
        result[pct]=median(counts)
    return result

def preview_hair():
    import math
    root=ROOT/'96_shots';name='96_X_髪あり_45度_両目_笑い目_100.png'
    inp=[name,name.replace('髪あり','髪なし'),name.replace('髪あり','髪なし').replace('笑い目','まばたき')]
    x,f,k=[Image.open(root/p).convert('RGB') for p in inp]
    d=runpy.run_path(str(ROOT/'96_depth.py'))
    hair,_,eyes=d['read']()
    hd=d['raster']([hair],45);ed=d['raster'](eyes['笑い目'],45)
    predicted=x.copy()
    def lin(v):return v/12.92 if v<.04045 else ((v+.055)/1.055)**2.4
    def encode(v):return round(255*(12.92*v if v<=.0031308 else 1.055*v**(1/2.4)-.055))
    table=[lin(v/255) for v in range(256)];weights=(.2126,.7152,.0722)
    clamp=lambda v:max(0,min(1,v))
    for y in range(130,185):
        for u in range(700,840):
            i=y*x.width+u
            if ed[i]<-1 or hd[i]<=ed[i]:continue
            c,e,b=[[table[v] for v in im.getpixel((u,y))] for im in (x,f,k)]
            lg=sum(v*w for v,w in zip(e,weights));sg=sum(v*w for v,w in zip(b,weights))
            alpha=.14*clamp((sg-lg-.025)*8)*clamp((.36-lg)*10)
            predicted.putpixel((u,y),tuple(encode(v+(z-v)*alpha) for v,z in zip(c,e)))
    crop=(690,110,850,203);page=Image.new('RGB',(700,237),'#fffaf5');draw=ImageDraw.Draw(page)
    for j,(im,caption) in enumerate([(x,'X　96実写'),(predicted,'97 Y　PIL予測（髪の交点）')]):
        page.paste(im.crop(crop).resize((342,199),a['LZ']),(350*j,0));draw.text((350*j+5,204),caption,fill='#302627',font=font)
    page.save(ROOT/'97_前髪予測.png')
    return predicted

def verify():
    areas,overlap,lower=analyse96();current=json.loads((OUT/'97_眼球寄与面積.json').read_text())
    new_area={i:v for n,i,v in current if n=='笑い目'};new_area[60]=0
    result={'96笑い目_旧素材RGBA再現一致':True,'96実写_黒目の茶が見える高さの中央値_元絵px':source_photo_measure(),
            '96二重線の切除比較':overlap,'笑い目可視眼球面積_元絵px2':{'96':areas,'97':new_area},
            '下縁に線がある列数と調査列数':{'96':lower,'97':json.loads((OUT/'97_下縁計測.json').read_text())}}
    page=Image.new('RGB',(1350,570),'#fffaf5');draw=ImageDraw.Draw(page);bg=old['skin']()
    for row,(v,n) in enumerate([(96,'笑い目'),(97,'笑い目'),(96,'まばたきL'),(97,'まばたきL')]):
        sheet=Image.open(ROOT/f'{v}_素材'/f'{v}_{n}.png'); y=40+row*130
        draw.text((7,y+28),f'{v} {n.rstrip("L")}',fill='#302627',font=font)
        samples=list(range(0,101,10)) if row<2 else [50,60,65,70,75,80,85,90,95,100]
        for col,pct in enumerate(samples):
            im=Image.alpha_composite(bg,tile(sheet,round(pct*.60))).crop((35,36,501,261)).resize((110,68),a['LZ'])
            x=123+110*col;page.paste(im,(x,y));draw.text((x+22,y+73),f'{pct}%',font=font,fill='#302627')
    draw.text((8,6),'左目の途中　同じ肌・同じ元絵座標で合成（PIL）',font=font,fill='#302627')
    page.save(ROOT/'97_途中比較.png')
    ends={'笑い目':a['pair'](ROOT/'91_assets','smileeye_L')}
    for side in 'LR':
        p=Image.open(ROOT/'92_ocular'/f'{side}_closed_skin92.png').convert('RGBA').resize(S,a['LZ'])
        ends['まばたき'+side]=p if side=='L' else ImageOps.mirror(p)
    for n,im in ends.items():assert im.tobytes()==tile(Image.open(OUT/f'97_{n}.png'),60).tobytes(),n
    sheet=Image.open(OUT/'97_笑い目.png');iris=old['source']('iris')
    for pct in [20,30]:
        p=tile(sheet,round(.6*pct));pts=[(x,y) for x in range(316,350) for y in range(134,176) if iris.getpixel((x,y))[1]<=52 and iris.getpixel((x,y))[3]==255]
        result[f'笑い目{pct}_瞳孔元RGBA一致数と全数']=[sum(p.getpixel(q)==iris.getpixel(q) for q in pts),len(pts)]
    first=tile(Image.open(ROOT/'96_素材/96_笑い目.png'),0)
    assert first.tobytes()==tile(sheet,0).tobytes()
    result['終端一致']=list(ends);result['開眼一致']=True
    qc=runpy.run_path(str(ROOT/'97_shots.py'),run_name='_97_library')
    folder=ROOT/'96_shots'
    old_y={}
    for angle in ('正面','45度'):
        for pose in ('中立','怒','驚','閉'):
            pattern='96_%s_髪あり_'+angle+'_顔全体_組み合わせ_'+pose+'.png'
            old_y[angle+pose]=qc['check_pair'](folder/(pattern%'X'),folder/(pattern%'Y'))
    result['96Yの実写検査']=old_y
    preview_hair()
    (OUT/'97_照合.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print('50%面積',areas[30]/areas[0],new_area[30]/new_area[0],overlap,lower,result['下縁に線がある列数と調査列数']['97'])
if __name__=='__main__':verify()

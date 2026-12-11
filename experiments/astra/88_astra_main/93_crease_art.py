"""依頼89のじと目を層から再合成し、二重だけを選び直す。Blender不要。"""
from bisect import bisect_right
from pathlib import Path
from statistics import median
import json, math, runpy
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageOps, ImageFont

ROOT=Path(__file__).resolve().parent
OUT=ROOT/'93_素材'
OLD=ROOT/'89_assets'
SRC=ROOT/'入力/87_eyeL'
CURVES=json.loads((SRC/'curves.json').read_text())
BOX=CURVES['box']
X,Y,X1,Y1=BOX
S=2
SIZE=((X1-X)*S,(Y1-Y)*S)
LZ=Image.Resampling.LANCZOS
grid,_=runpy.run_path(str(ROOT/'88_face_common.py'))['left_grids'](CURVES,json.loads((SRC/'closed.json').read_text())['line'])
rest=grid(0)

def source(name):
    path=ROOT/'eye88_L_iris.png' if name=='iris' else SRC/f'eye87L_{name}.png'
    return Image.open(path).convert('RGBA').resize(SIZE,LZ)

def warp(im,end,count):
    # 89の格子・画素中心・最近傍サンプリング。保存済みじと目で実装を照合する。
    dst=Image.new('RGBA',SIZE);src=im.load();pix=dst.load()
    for i in range(SIZE[0]):
        x=X+(i+.5)/S;k=(rest[0][0][0]-x)/2
        j=math.floor(k);w=k-j
        if not 0<=j<len(rest[0])-1:continue
        def trace(g):return [r[j][1]*(1-w)+r[j+1][1]*w for r in g[:count]]
        a,b=trace(rest),trace(end)
        for v in range(max(0,math.ceil((b[0]-Y)*S-.5)),min(SIZE[1],math.ceil((b[-1]-Y)*S-.5))):
            y=Y+(v+.5)/S;q=bisect_right(b,y)-1
            if 0<=q<len(b)-1:
                sy=a[q]+(y-b[q])*(a[q+1]-a[q])/(b[q+1]-b[q])
                pix[i,v]=src[i,min(SIZE[1]-1,max(0,int((sy-Y)*S)))]
    return dst

def components(t):
    end=grid(t);lid=source('lid')
    cols=[i for i,(x,y) in enumerate(end[18]) if CURVES['xa']<=x<=CURVES['xb'] and end[26][i][1]-y>.2]
    contour=[((end[row][i][0]-X)*S,(end[row][i][1]-Y)*S)
             for row,order in [(18,cols),(26,reversed(cols))] for i in order]
    mask=Image.new('L',SIZE);ImageDraw.Draw(mask).polygon(contour,fill=255)
    mask=ImageChops.multiply(mask.filter(ImageFilter.GaussianBlur(.8)),ImageOps.invert(warp(lid,end,35).getchannel('A')))
    sclera=Image.open(SRC/'eye87L_sclera.png').convert('RGB').resize(SIZE,LZ).convert('RGBA')
    under=Image.alpha_composite(sclera,source('iris'))
    under.putalpha(mask)
    ink=lid.getchannel('G').point(lambda v:255 if v<209 else 0).filter(ImageFilter.MaxFilter(5)).filter(ImageFilter.GaussianBlur(.7))
    lid.putalpha(ImageChops.multiply(ink,lid.getchannel('A')))
    lid.paste((0,0,0,0),(0,0,SIZE[0],(487-Y)*S))
    return Image.alpha_composite(under,warp(lid,end,35)),warp(source('crease'),end,19)

def packed(pic):
    # 89と同じ透明縁のRGB拡張。αの外側の黒を線形補間へ持ち込まない。
    mask=pic.getchannel('A');work=mask;rgb=pic.convert('RGB')
    for _ in range(3):
        valid=work.point(lambda v:255 if v>3 else 0)
        rim=ImageChops.subtract(valid.filter(ImageFilter.MaxFilter(3)),valid)
        rgb.paste(rgb.filter(ImageFilter.MaxFilter(3)),mask=rim)
        work=ImageChops.lighter(work,rim)
    return rgb,mask

def curves():
    orig=source('crease')
    # 中立でまつ毛に隠れていた白い皮膚と離れた小点を静止線へ持ち出さない。
    # 各列の連続した主線を保持。RGBは元のまま、外側の被覆だけを落とす。
    alpha=orig.getchannel('A');clean=Image.new('L',SIZE);g=orig.getchannel('G')
    for ix in range(SIZE[0]):
        runs=[]
        for j in range(SIZE[1]):
            if alpha.getpixel((ix,j))>35 and g.getpixel((ix,j))<210:
                if not runs or j!=runs[-1][-1]+1:runs.append([])
                runs[-1].append(j)
        if not runs:continue
        main=max(runs,key=len);top,bottom=main[0],main[-1]
        for j in range(max(0,top-2),min(SIZE[1],bottom+3)):
            # 白いフリンジを落とし、肌より暗い半透明な1pxを残す。
            f=min(1,max(0,(226-g.getpixel((ix,j)))/20))
            clean.putpixel((ix,j),round(alpha.getpixel((ix,j))*f))
    edges={}
    for ix in range(SIZE[0]):
        bb=clean.crop((ix,0,ix+1,SIZE[1])).point(lambda a:255 if a>45 else 0).getbbox()
        if bb:edges[ix]=bb[3]-1
    first,last=min(edges),max(edges)
    for ix,edge in edges.items():
        # 左右対称な近傍対の中央値で曲線の傾きを保ち、下側に突き出る毛先片を切る。
        pairs=[(edges[ix-d]+edges[ix+d])/2 for d in range(3,14) if ix-d in edges and ix+d in edges]
        limit=median(pairs)+.45 if pairs else edge+1
        tip=max(0,min(1,(ix-first+.5)/9,(last-ix+.5)/16))
        for j in range(max(0,edge-26),min(SIZE[1],edge+5)):
            fade=tip*tip*(3-2*tip)*min(1,max(0,limit+1-j))
            clean.putpixel((ix,j),round(clean.getpixel((ix,j))*fade))
    orig.putalpha(clean)
    oldbox=alpha.point(lambda a:255 if a>=32 else 0).getbbox()
    newbox=clean.point(lambda a:255 if a>=32 else 0).getbbox()
    # 白縁を除いた主線の両端を、中立の水平範囲へ戻す。中央の座標と断面は固定。
    left,right=oldbox[0],oldbox[2]
    for lo,hi,anchor,was,now in [(0,left+45,left+45,newbox[0],left),
                                  (right-45,SIZE[0],right-45,newbox[2],right)]:
        ratio=(was-anchor)/(now-anchor)
        ends=orig.transform((hi-lo,SIZE[1]),Image.Transform.AFFINE,
                            (ratio,0,anchor+(lo-anchor)*ratio,0,1,0),Image.Resampling.BICUBIC)
        orig.paste(ends,(lo,0))
    short=Image.new('RGBA',SIZE)
    for ix in range(SIZE[0]):
        gx=X+(ix+.5)/S
        f=max(0,min(1,(gx-395)/16))
        if f<=0:continue
        strip=orig.crop((ix,0,ix+1,SIZE[1]))
        a=strip.getchannel('A');ys=[i for i in range(SIZE[1]) if a.getpixel((0,i))>=64]
        if not ys:continue
        mid=median(ys)+.5
        # 目頭側の線だけ。曲線中央を軸に厚みを80%にし、切り端は16元絵pxで消す。
        strip=strip.transform(strip.size,Image.Transform.AFFINE,(1,0,0,0,1/.8,mid*(1-1/.8)),Image.Resampling.BICUBIC)
        strip.putalpha(strip.getchannel('A').point(lambda v:round(v*.54*f*f*(3-2*f))))
        short.paste(strip,(ix,0))
    return {'A':Image.new('RGBA',SIZE),'B':orig,'C':short}

def write_pair(pic,stem):
    for suffix,im in zip(('rgb','mask'),packed(pic)):im.save(OUT/f'93_{stem}_{suffix}.png')

def face_xy(x,y):
    return 380+760/.26*(x/1024-.49996)/3.0788,280-760/.26*((1-y/1024+3.7467)/2.9124-1.43)

def frame(name):
    return Image.open(ROOT/'92_shots'/f'顔_髪なし_正面_{name}.png').convert('RGB')

def skin():
    im=Image.open(ROOT/'92_ocular/face92_clean.png').convert('RGBA').crop(BOX).resize(SIZE,LZ)
    # 基本色は86の顔材質で使っている値。検証用の肌下地。
    bg=Image.new('RGBA',SIZE,(254,232,226,255))
    return Image.alpha_composite(bg,im)

def metrics(im,expected,side,render=False):
    # x=343..417 の左右対応列。局所の肌からのG低下を、元絵yの0.25px間隔で測る。
    green=im.getchannel('G');values={k:[] for k in ('線心y','半値線幅px','線心G','肌からの最大G低下','線のG低下積分','まつ毛までの空きpx','間の肌G','まつ毛上端y')}
    for x in range(343,418):
        ix=(x-X)*S
        a=expected.getchannel('A').crop((ix,0,ix+1,SIZE[1]))
        ys=[j for j in range(SIZE[1]) if a.getpixel((0,j))>=64]
        if not ys:continue
        cy=Y+(median(ys)+.5)/S
        def get(y):
            if render:xx,yy=face_xy(x if side=='L' else 1024-x,y)
            else:xx,yy=(x-X)*S,(y-Y)*S
            # 列に沿って縦に線形補間。画素の中心は n+0.5。
            xx=round(xx-.5);yy-=.5;j=math.floor(yy);f=yy-j
            return green.getpixel((xx,j))*(1-f)+green.getpixel((xx,j+1))*f
        bg=median(get(cy+k) for k in range(-14,-8))
        trace=[get(cy+(i-36)/4) for i in range(73)]
        i=min(range(10,63),key=trace.__getitem__);contrast=bg-trace[i]
        if contrast<6:continue
        half=bg-contrast/2;l=r=i
        while l>0 and trace[l-1]<half:l-=1
        while r+1<len(trace) and trace[r+1]<half:r+=1
        ly=cy+(l-36)/4;ry=cy+(r-36)/4
        # 最初の連続した暗いまつ毛（毛先1点を除く）。
        scan=[ry+j/4 for j in range(1,220)]
        lash=next((y for y in scan if get(y)<105 and get(y+.75)<105),None)
        if lash is None:continue
        area=sum(max(0,bg-v) for v in trace[l:r+1])/4
        midband=[get(y) for y in scan if ry+1<=y<=lash-1]
        for k,v in zip(values,(cy+(i-36)/4,(r-l+1)/4,trace[i],contrast,area,lash-ry,median(midband) if midband else get((ry+lash)/2),lash)):
            values[k].append(v)
    return {'列数':len(values['線心y']),**{k:round(median(v),2) for k,v in values.items() if v}}

def compose_local(base,crease):
    return Image.alpha_composite(Image.alpha_composite(skin(),base),crease)

def generate():
    OUT.mkdir(exist_ok=True)
    base,old=components(.52);variants=curves()
    original=Image.alpha_composite(base,old)
    for side in ('L','R'):
        flip=lambda im:im if side=='L' else ImageOps.mirror(im)
        for suffix,im in zip(('rgb','mask'),packed(flip(original))):
            actual=Image.open(OLD/f'jito_{side}_{suffix}.png')
            assert ImageChops.difference(actual,im).getbbox() is None,(side,suffix)
        for v,pic in variants.items():
            write_pair(flip(Image.alpha_composite(base,pic)),f'じと目_{v}_{side}')
            write_pair(flip(pic),f'半目_{v}_{side}')
    cases={'中立':source('crease'),'じと目':old,'怒':old,'まばたき0.5':warp(source('crease'),grid(.5),19)}
    results={'92撮影':{pose:{side:metrics(frame(pose),curve,side,True) for side in ('L','R')} for pose,curve in cases.items()}}
    neutral_base,neutral_line=components(0)
    results['同一素材の格子変形PIL']={key:metrics(compose_local(b,c),c,'L') for key,b,c in [('中立格子',neutral_base,neutral_line),('じと目格子',base,old)]}
    results['案別のPIL']={}
    for v,pic in variants.items():
        mask=pic.getchannel('A').point(lambda a:255 if a>=32 else 0)
        bb=mask.getbbox()
        results['案別のPIL'][v]={'二重の水平範囲px_α32':(bb[2]-bb[0])/S if bb else 0,'二重のα最大':pic.getchannel('A').getextrema()[1],**metrics(compose_local(base,pic),pic,'L')}
    results['元のじと目RGBとマスクの再合成一致']='左右・全画素'
    (OUT/'93_実測.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
    return base,old,variants

def details():
    out=json.loads((OUT/'93_実測.json').read_text())
    orig=source('crease');warped=warp(orig,grid(.52),19)
    bbox=lambda im:im.getchannel('A').point(lambda a:255 if a>=32 else 0).getbbox()
    widths=[(bbox(im)[2]-bbox(im)[0])/S for im in (orig,warped)]
    out['二重の水平範囲_中立とじと目α32px']=widths
    # 線心の属する格子の縦寸法比。圧縮・拡大の向きを絵の濃度と独立に検査。
    end=grid(.52);ratios=[]
    for x in range(343,418):
        i=(x-X)*S;alpha=orig.getchannel('A')
        center=Y+(median(y for y in range(SIZE[1]) if alpha.getpixel((i,y))>=64)+.5)/S
        k=(rest[0][0][0]-x)/2;j=math.floor(k);w=k-j
        def tr(g):return [row[j][1]*(1-w)+row[j+1][1]*w for row in g[:19]]
        a,b=tr(rest),tr(end);q=bisect_right(a,center)-1
        ratios.append((b[q+1]-b[q])/(a[q+1]-a[q]))
    out['二重線心を含む格子の縦倍率_75列中央値']=round(median(ratios),3)
    brow_gap={}
    for pose in ('じと目','怒'):
        im=frame(pose).getchannel('G');gaps=[]
        for x in range(402,434):
            def g(y):return im.getpixel(tuple(round(n-.5) for n in face_xy(x,y)))
            brow=[y for y in range(384,451) if g(y)<202]
            line=[y for y in range(501,523) if g(y)<202]
            if brow and line:gaps.append(min(line)-max(brow)-1)
        brow_gap[pose]={'列数':len(gaps),'上下の空きpx中央値':median(gaps)}
    out['左目頭側_まゆ下端から二重上端までG202']=brow_gap
    (OUT/'93_実測.json').write_text(json.dumps(out,ensure_ascii=False,indent=2))

def proof(base,variants):
    # 実写は92の正面。予想は顔・眉・まつ毛・目の同じ素材を元絵平面で合成。
    region=(248,382,470,577);l,t,r,b=region;scale=2
    face=Image.open(ROOT/'92_ocular/face92_clean.png').convert('RGBA')
    patch=face.crop(region).resize(((r-l)*scale,(b-t)*scale),LZ)
    background=Image.alpha_composite(Image.new('RGBA',patch.size,(254,232,226,255)),patch)
    def simulated(photo,basepic,oldcurve,newcurve):
        # 現行写真の眉・まつ毛・開口をそのまま使い、二重の近傍だけを再合成。
        # 3D投影と平面投影の微差を吸収するため、置換域だけ元絵約3px広げる。
        offset=((X-l)*scale,(Y-t)*scale)
        clean=background.copy()
        clean.alpha_composite(basepic,offset)
        erase=Image.new('L',photo.size)
        mask=oldcurve.getchannel('A').point(lambda a:255 if a>6 else 0)
        mask=mask.filter(ImageFilter.MaxFilter(15)).filter(ImageFilter.GaussianBlur(1.2))
        erase.paste(mask,offset)
        im=photo.convert('RGBA')
        im.paste(clean,(0,0),erase)
        im.alpha_composite(newcurve,offset)
        return im.convert('RGB')
    def shot(label):
        box=(*face_xy(l,t),*face_xy(r,b))
        return frame(label).resize(background.size,Image.Resampling.BICUBIC,box)
    page=Image.new('RGB',(1390,1190),'#fcfaf6');d=ImageDraw.Draw(page)
    def label(x,y,s,size):
        f=ImageFont.truetype('/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc',size)
        d.text((x,y),s,font=f,fill='#3d302b')
    label(24,12,'候補6　二重まぶたの線',31)
    label(555,23,'正面・髪なし・左目　｜　現行は92の撮影、A〜CはPIL予想',20)
    for n,text in enumerate(('現行92','A　線なし','B　中立と同じ線','C　目頭側だけ')):
        label(130+n*315,80,text,22)
    for i,(name,val) in enumerate([('じと目',.52),('怒',.52),('哀',.30),('まばたき0.5',.50)]):
        im,oldcurve=(base,warp(source('crease'),grid(.52),19)) if i<2 else components(val)
        y=123+i*246
        label(10,y+66,name,16)
        if i==1:label(10,y+95,'じと目0.5',13)
        if i==2:label(10,y+95,'まばたき0.3',13)
        photo=shot(name)
        images=[photo]+[simulated(photo,im,oldcurve,variants[c]) for c in 'ABC']
        for j,pic in enumerate(images):
            page.paste(pic.resize((268,236),LZ),(130+315*j,y))
    label(24,1125,'B・Cはまつ毛が下がっても元の二重の位置を保つ。閉眼と中立は全案共通。',20)
    page.save(ROOT/'93_予想図.png')

if __name__=='__main__':
    b,old,variants=generate()
    details()
    proof(b,variants)

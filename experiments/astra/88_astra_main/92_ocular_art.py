"""本体の眼窩の肌、まぶた・閉じ目の被覆、まばたき時の開口の参照表。PIL。"""
import json
import math
from bisect import bisect_right
from pathlib import Path
from statistics import median
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent
OUT = ROOT/'92_ocular'
PRE = ROOT/'91_assets'
OUT.mkdir(exist_ok=True)
RAMP = (254,232,226)       # 平面確認用のみ。84と同じ。
CUT = {'L': '87_eyeL', 'R': '84_eye'}
def smooth(t):
    t=max(0,min(1,t))
    return t*t*(3-2*t)
def flat(pic):
    bg=Image.new('RGB',pic.size,RAMP)
    bg.paste(pic.convert('RGB'),mask=pic.getchannel('A'))
    return bg
def features(side):
    folder=ROOT/'入力'/CUT[side]
    curves=json.loads((folder/('curves.json' if side=='L' else 'eye84_curves.json')).read_text())
    end=json.loads((folder/('closed.json' if side=='L' else 'eye85_closed.json')).read_text())['line']
    def table(rows):
        data=sorted((float(x),v) for x,v in rows)
        xx,yy=zip(*data)
        def value(x):
            j=bisect_right(xx,x)
            if not 0<j<len(xx):return yy[0 if j==0 else -1]
            w=(x-xx[j-1])/(xx[j]-xx[j-1])
            return (1-w)*yy[j-1]+w*yy[j]
        return value
    return curves,table(curves['top'].items()),table(curves['bot'].items()),table(end)
def make_skin():
    base=Image.open(PRE/'face91_clean.png').convert('RGBA')
    # 91の消去済みの肌の上下から補間。αとRGBの積を同時に扱い、
    # 透明画素のRGBを混ぜず、元のほおの赤みを下端の色として使う。
    # 不透明度の小さい供給点がある。8bitの乗算済みRGBで丸めると
    # 淡い縦縞になるため、重み付き採色と除算までは浮動小数で計算する。
    pixels=base.load()
    offsets=[(dx,dy,math.exp(-(dx*dx+dy*dy)/(2*11**2))) for dx in range(-30,31,3) for dy in range(-30,31,3)]
    total=sum(w for _,_,w in offsets)
    from functools import lru_cache
    @lru_cache(maxsize=None)
    def donor(x,y):
        pm=[0.,0.,0.,0.]
        for dx,dy,v in offsets:
            r,g,b,a=pixels[x+dx,y+dy]
            pm[3]+=v*a
            for k,ch in enumerate((r,g,b)):pm[k]+=v*a*ch/255
        return tuple(z/total for z in pm)
    out=base.copy()
    for y in range(386,635):
        for x in range(203,821):
            u=min(x,1023-x)
            if u<214 or u>501:continue
            t=(u-364)/147
            hi=421+15*t*t
            lo=624-9*t*t
            w=smooth((u-214)/41)*smooth((501-u)/33)*smooth((y-hi)/39)*smooth((lo-y)/27)
            if not w:continue
            # 元絵の二重の上側のごく淡い短い線だけは局所的に保護する。
            shade=math.exp(-.5*(((u-425)/22)**2+((y-465)/7)**2))
            w*=1-.62*shade
            a=donor(x,round(hi));b=donor(x,round(lo))
            n=smooth((y-hi)/(lo-hi))**1.5
            fill=[a[k]+n*(b[k]-a[k]) for k in range(4)]
            # 旧画素の乗算丸めが端に出ないよう、補間後のstraight RGBを直接求める。
            old=base.getpixel((x,y));den=(1-w)*old[3]+w*fill[3]
            rgb=tuple(max(0,min(255,round(((1-w)*old[k]*old[3]+w*fill[k]*255)/den))) for k in range(3)) if den>.1 else old[:3]
            out.putpixel((x,y),(*rgb,round(den)))
    out.save(OUT/'face92_clean.png')
    return base,out

def make_eye(side):
    c,top,bot,closed=features(side)
    # 85右の折れ線は目尻より外で顔の輪郭に乗り、x763でy589まで下がる。
    # 格子の開口計算は元のまま、閉じ絵の毛先を抜く帯と位置差のみ、修正済み87Lを反転。
    left_trace=features('L')[-1]
    def art_center(x):return left_trace(1024-x) if side=='R' and x>751 else closed(x)
    l,t,r,b=c['box'];h=b-t
    folder=ROOT/'入力'/CUT[side]
    lid=Image.open(PRE/f'{side}_lid_skin91.png').convert('RGBA')
    slit=Image.open(PRE/f'{side}_closed_skin91.png').convert('RGBA')
    scale=lid.width/(r-l)
    # 開眼のまつ毛や肌の下の白目が必要な場所は残す。上まぶたの上の肌だけ薄める。
    row=Image.new('L',(1,lid.height))
    for j in range(lid.height):
        y=t+(j+.5)/scale
        row.putpixel((0,j),round(255*(1-.80*smooth((490-y)/14))))
    ink=lid.getchannel('G').point(lambda v:255 if v<208 else 0).filter(ImageFilter.MaxFilter(15))
    lid.putalpha(ImageChops.multiply(lid.getchannel('A'),ImageChops.lighter(row.resize(lid.size),ink)))
    lid.save(OUT/f'{side}_lid_skin92.png')
    # 閉じ目の肌の長方形が上に重なるのを防ぎ、採用済みの線・毛先とそのAAを残す。
    near=Image.new('L',slit.size)
    data=slit.load();ap=near.load()
    for i in range(slit.width):
        x=l+(i+.5)/scale
        if not ((251<=x<=461) if side=='L' else (563<=x<=773)):continue
        cy=art_center(x)
        for j in range(max(0,int((cy-t-26)*scale)),min(slit.height,int((cy-t+12)*scale))):
            ap[i,j]=round(255*smooth((226-data[i,j][1])/32))
    near=near.filter(ImageFilter.MaxFilter(5))
    slit.putalpha(ImageChops.multiply(slit.getchannel('A'),near))
    slit.save(OUT/f'{side}_closed_skin92.png')
    # 4倍の1次元表。開口（R上・G下・B終端）、閉線の開始位置とのずれ。
    tex=Image.new('RGB',(4*(r-l),2));offset=Image.new('L',tex.size)
    d=[]
    for i in range(tex.width):
        x=l+(i+.5)/4; ytop=top(x);ybot=max(ytop,bot(x));cy=closed(x);close=min(ybot,max(ytop,cy))
        # 上まぶたの黒い線の中心と新閉線を揃えてから、両者を受け渡す。
        col=lid.load()
        ys=[j/scale+t for j in range(max(0,int((ytop-19-t)*scale)),min(lid.height,math.ceil((ytop+1-t)*scale)))
            if col[i,j][1]<115 and col[i,j][3]>140]
        center=median(ys) if ys else ytop-3
        start=.74
        warped=ytop+(close-ytop)*start-(ytop-center)*(1-.6*start)
        d.append(max(-31,min(31,warped-art_center(x))))
        for j in (0,1):
            tex.putpixel((i,j),tuple(round(255*max(0,min(1,(k-t)/h))) for k in (ytop,ybot,close)))
    for i in range(tex.width):
        v=sum(d[max(0,min(len(d)-1,i+j))] for j in range(-7,8))/15
        for j in (0,1):offset.putpixel((i,j),round(255*(.5+v/64)))
    tex.save(OUT/f'{side}_開口.png');offset.save(OUT/f'{side}_閉線位置.png')
    return c,tex,offset

def screen_to_source(x,y):
    return (1024*(.49996+3.0788*((x-380)*.085/760-.047)),1024*(1+3.7467-2.9124*((280-y)*.085/760+1.447)))

def late_pose(side,t):
    # シェーダーと同じUV逆写像。93%を過ぎた姿勢では閉じ目の層だけが残る。
    c,*_=features(side)
    eye=Image.open(OUT/f'{side}_closed_skin92.png').convert('RGBA')
    lut=Image.open(OUT/f'{side}_閉線位置.png').convert('L')
    x=lut.load();result=Image.new('RGBA',eye.size)
    scale=eye.width/(c['box'][2]-c['box'][0])
    rem=1-smooth((t-.74)/.26)
    for i in range(eye.width):
        shift=(x[i,0]/255-.5)*64*rem*scale
        strip=eye.crop((i,0,i+1,eye.height)).transform((1,eye.height),Image.Transform.AFFINE,(1,0,0,0,1,-shift),Image.Resampling.BILINEAR)
        result.paste(strip,(i,0))
    return result

def evidence(base,new):
    old45=Image.open(ROOT/'88_shots/左正面_45pct.png').convert('RGB')
    iris=Image.open(ROOT/'eye88_L_iris.png')
    curves,up,down,close=features('L')
    dot=[]
    for x,y in ((370,188),(371,189),(372,187),(375,185)):
        gx,gy=screen_to_source(x,y)
        cy=min(down(gx),max(up(gx),close(gx)));ey=up(gx)*.55+cy*.45
        dot.append({'写真xy':[x,y],'写真RGB':old45.getpixel((x,y)),'黒目素材RGB':iris.getpixel((round((gx-224)*4),round((gy-462)*4)))[:3],'開口上縁より上_px':round(ey-gy,2)})
        assert ey-gy>3
    numbers={'左45_点':dot,'96と閉線の中心y_撮影x380':{},'新しい96と100のPIL線心差_srcpx':{}}
    for s,files in [('L',[ROOT/'88_shots'/f'左正面_{v}.png' for v in ('96pct','閉')]),('R',[ROOT/'入力/84_eye/shots85b'/f'髪なし_正面_{v}.png' for v in ('閉96','閉')])]:
        nums=[]
        for p in files:
            im=Image.open(p).convert('RGB')
            nums.append(median(y for y in range(190,350) if im.getpixel((380,y))[1]<70))
        numbers['96と閉線の中心y_撮影x380'][s]=nums
        middle=[]
        for t in (.96,1.):
            im=late_pose(s,t)
            col=round((im.width*.54));pix=im.load()
            middle.append(median(y for y in range(im.height) if pix[col,y][3]>150 and pix[col,y][1]<110)/4)
        numbers['新しい96と100のPIL線心差_srcpx'][s]=round(middle[1]-middle[0],3)
    def step(im,box):
        # 目の消去域の下端、短い水平境界の緑chの変化を同じROIで測る。
        g=flat(im).getchannel('G')
        return round(sum(abs(g.getpixel((x,y+3))-g.getpixel((x,y-3))) for x in range(box[0],box[2]) for y in range(box[1],box[3]))/((box[2]-box[0])*(box[3]-box[1])),3)
    boxes=[(272,580,336,589),(688,580,752,589)]
    numbers['本体_色差G_6px上下平均_座標と91/92']=[(b,step(base,b),step(new,b)) for b in boxes]
    return numbers

def proof(base,new,stats):
    im=Image.new('RGB',(1200,825),'#faf7f1');draw=ImageDraw.Draw(im)
    def label(x,y,text,size=19):
        f=ImageFont.truetype('/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc',size)
        draw.text((x,y),text,font=f,fill='#3a2f29')
    def tile(pic,x,y,w,h):
        pic=pic.copy();pic.thumbnail((w,h),Image.Resampling.LANCZOS);im.paste(pic,(x,y))
    label(17,12,'眼のまわりの肌と、まばたきの切り替わり',29)
    cut=(235,413,481,624)
    for i,(src,tag) in enumerate(((base,'91 本体だけ'),(new,'92 本体だけ'))):
        skin=flat(src).crop(cut);eye=Image.open(PRE/'smileeye_L_rgb.png').convert('RGBA')
        eye.putalpha(Image.open(PRE/'smileeye_L_mask.png'));eye=eye.resize((260,144),Image.Resampling.LANCZOS)
        skin.paste(eye.convert('RGB'),(224-cut[0],462-cut[1]),eye.getchannel('A'))
        x=18+i*296;label(x,68,tag+' ＋笑い目');tile(skin,x,108,269,224)
        g=flat(src).crop(cut).getchannel('G').point(lambda n:max(0,min(255,(n-211)*10)))
        tile(g,x,335,269,172)
    label(615,68,'左45%　88の撮影');old=Image.open(ROOT/'88_shots/左正面_45pct.png')
    tile(old.crop((270,146,481,240)).resize((480,214)),615,108,480,214)
    label(615,346,'96%　左右の撮影（左88・右85b）')
    for i,path in enumerate((ROOT/'88_shots/左正面_96pct.png',ROOT/'入力/84_eye/shots85b/髪なし_正面_閉96.png')):
        tile(Image.open(path).crop((105,221,655,355)),615,391+76*i,463,75)
    label(18,549,'上：正面テクスチャのPIL合成。下：同じ範囲の緑チャンネルを10倍に強調。',16)
    for i,t in enumerate((.96,1)):
        tag=f'92　左{round(t*100)}%（PIL）'
        x=18+i*300;label(x,602,tag,17)
        sample=late_pose('L',t).crop((80,256,1000,469))
        tile(flat(sample),x,636,273,72)
    label(615,602,'右50%・85bの同じ領域に黒点は見えない。',16)
    label(615,635,'今の右45%は撮影待ち。',16)
    label(18,720,'左の黒点4画素は開口の上。92は黒目・白目を上下の開口線に沿って切り抜く。',16)
    label(18,760,'92は両側とも93%で閉線に移行。肌の3Dでの色とまばたき途中の線・遮蔽は未確認。',16)
    im.save(ROOT/'92_目と肌の照合.png')

if __name__=='__main__':
    before,after=make_skin()
    for s in CUT:make_eye(s)
    result=evidence(before,after)
    proof(before,after,result)
    (OUT/'照合.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print(result)

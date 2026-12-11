"""依頼90のカメラ投影を使った2D合成・出どころの照合。45度は入力の実写のみ。"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageChops, ImageOps, ImageFilter, ImageStat
import json, runpy

root=Path(__file__).resolve().parent
out=root/'91_assets';old=root/'89_assets';s90=root/'90_shots_B';s89=root/'89_shots'
geo=json.loads((old/'geometry.json').read_text())
LZ=Image.Resampling.LANCZOS
def rgba(directory,stem):
    im=Image.open(directory/(stem+'_rgb.png')).convert('RGBA')
    im.putalpha(Image.open(directory/(stem+'_mask.png')))
    return im
def flat(directory,name):
    layer=Image.open(directory/name).convert('RGBA')
    # 元の86が使っている顔の基本色。以下はテクスチャのPIL比較専用。
    im=Image.new('RGB',layer.size,(254,232,226))
    im.paste(layer.convert('RGB'),mask=layer.getchannel('A'))
    return im
def xy(x,y):
    return round(380+760/.26*(x/1024-.49996)/3.0788),round(280-760/.26*((1-y/1024+3.7467)/2.9124-1.43))
def screen(box):
    return (*xy(*box[:2]),*xy(*box[2:]))
def put_projected(im,layer,box):
    x,y,r,b=screen(box)
    layer=layer.resize((r-x,b-y),LZ)
    im.paste(layer.convert('RGB'),(x,y),layer.getchannel('A'))
def clean_face():
    im=Image.open(s89/'顔全体_正面_笑い目.png').convert('RGB')
    skin=flat(out,'face91_clean.png')
    for side,box in [('L',(224,360,494,607)),('R',(530,360,800,607))]:
        x,y,r,b=screen(box)
        bg=skin.crop(box).resize((r-x,b-y),LZ)
        # 元の撮影に写った眉・まつ毛だけを含む、顔の内側の投影域。
        poly=[(243,474),(258,410),(298,380),(463,370),(484,409),(481,565),(435,596),(292,587),(252,554)]
        if side=='R':poly=[(1024-a,b) for a,b in poly]
        mask=Image.new('L',im.size)
        ImageDraw.Draw(mask).polygon([xy(a,b) for a,b in poly],fill=255)
        im.paste(bg,(x,y),mask.filter(ImageFilter.GaussianBlur(3)).crop((x,y,r,b)))
    return im
def expression(joy):
    im=clean_face()
    for side in ('L','R'):
        box=geo['brows'][side]['box'];dy=-15 if joy else 0
        put_projected(im,rgba(old,'brow_'+side),(box[0],box[1]+dy,box[2],box[3]+dy))
        box=json.loads((root/('入力/87_eyeL/curves.json' if side=='L' else '入力/84_eye/eye84_curves.json')).read_text())['box']
        put_projected(im,rgba(out,'smileeye_'+side),box)
    if joy:
        skin=Image.open(root/'90_assets/mouth_clean_rgb.png').convert('RGBA')
        skin.putalpha(Image.open(root/'90_assets/mouth_erase_mask.png'))
        put_projected(im,skin,(424,676,600,750))
        put_projected(im,rgba(out,'smile'),geo['mouths']['にっこり']['box'])
    return im
def evidence():
    n=Image.open(s90/'顔全体_正面_中立.png').convert('RGB')
    s=Image.open(s89/'顔全体_正面_笑い目.png').convert('RGB')
    stats={}
    for label,box in [('L',(310,448,406,461)),('R',(600,448,696,461))]:
        b=screen(box)
        stats[label]={'元絵座標':box,'撮影RGB絶対差平均':ImageStat.Stat(ImageChops.difference(n.crop(b),s.crop(b))).mean}
        zone=stats[label]
        for directory,version in ((old,89),(out,91)):
            layer=Image.open(directory/f'face{version}_clean.png')
            zone[f'本体alpha平均_{version}']=round(ImageStat.Stat(layer.crop(box).getchannel('A')).mean[0],2)
            lid=Image.open(directory/f'{label}_lid_skin{version}.png')
            left=224 if label=='L' else 540
            # 帯のさらに下、上まぶたの面にも重なる頬側での残存被覆。
            region=((box[0]-left)*4,8*4,(box[2]-left)*4,21*4)
            zone[f'まぶたalpha平均_y470〜482_{version}']=round(ImageStat.Stat(lid.crop(region).getchannel('A')).mean[0],2)
    shift={}
    for name in ('あ','お'):
        shift[name]={}
        for view in ('正面','45度'):
            im=Image.open(s90/f'口寄り_{view}_{name}.png').convert('RGB')
            ne=Image.open(s90/f'口寄り_{view}_中立.png').convert('RGB')
            m=ImageChops.subtract(ne,im).getchannel('G').crop((120,220,620,460)).point(lambda g:255 if g>30 else 0)
            mid=[]
            for j in range(m.height):
                span=m.crop((0,j,m.width,j+1)).getbbox()
                if span:mid.append((span[0]+span[2]-1)/2)
            shift[name][view]=mid[int(.75*(len(mid)-1))]-mid[int(.3*(len(mid)-1))]
    assert ImageChops.difference(ImageOps.mirror(rgba(out,'smileeye_L').getchannel('A')),rgba(out,'smileeye_R').getchannel('A')).getbbox() is None
    f=Image.open(out/'face91_clean.png');b=Image.open(old/'face89_clean.png')
    assert f.crop((0,516,1024,1024)).tobytes()==b.crop((0,516,1024,1024)).tobytes()
    return {'眉と目の間_中立90対笑い目89':stats,'90口の30から75パーセント高_中心の横移動px':shift}
def sheet():
    page=Image.new('RGB',(1380,915),'#faf7f2');draw=ImageDraw.Draw(page)
    def label(x,y,s,size=20):
        font=ImageFont.truetype('/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc',size)
        draw.text((x,y),s,font=font,fill='#382b28')
    def paste(im,where,size):
        im=im.copy().convert('RGB');im.thumbnail(size,LZ);page.paste(im,where)
    label(24,12,'候補6　笑い目と喜の表情',31)
    images=[Image.open(s89/'顔全体_正面_笑い目.png'),expression(False),expression(True)]
    for i,(im,title) in enumerate(zip(images,('89　笑い目の撮影','91　笑い目のみ（PIL）','91　喜・口は案B（PIL）'))):
        x=20+460*i;label(x,72,title);paste(im.crop((65,15,699,550)),(x,110),(422,353))
    label(24,481,'まつ毛の山と毛先',21)
    for i,(directory,n) in enumerate([(old,'89'),(out,'91')]):
        x=22+i*247;im=rgba(directory,'smileeye_L').resize((520,288),LZ)
        bg=Image.new('RGB',im.size,(254,232,226));bg.paste(im,mask=im.getchannel('A'))
        label(x,520,n,17);paste(bg.crop((50,72,481,225)),(x,551),(235,94))
    label(546,481,'笑い口の線',21)
    label(546,520,'90　45度の撮影',17);paste(Image.open(s90/'口寄り_45度_にっこり.png').crop((208,173,484,291)),(546,548),(250,102))
    for i,(directory,n) in enumerate([(root/'90_assets','90'),(out,'91')]):
        x=813+i*270
        im=rgba(directory,'smile').resize((240,64),Image.Resampling.BILINEAR)
        bg=Image.new('RGB',im.size,(254,232,226));bg.paste(im,mask=im.getchannel('A'))
        label(x,520,n+'　同じ寸法の口絵',17);page.paste(bg,(x,565))
    label(24,681,'眉と目の間　本体の肌色（上）・貼り絵の透明度（下）',20)
    for i,(d,path,n) in enumerate([(old,'face89_clean.png','89'),(out,'face91_clean.png','91')]):
        x=24+i*475;label(x,726,n,18)
        box=(253,379,477,504)
        tex=Image.open(d/path);skin=flat(d,path).crop(box)
        # 同じ寸法、同じ倍率。下は同じ領域のalphaを示す。
        paste(skin,(x+38,727),(205,94))
        paste(tex.getchannel('A').crop(box),(x+38,824),(205,81))
    label(952,745,'白い所ほど貼り絵が濃い。',17)
    label(952,784,'91は二重の近くを丸く残した。',17)
    label(952,839,'91の斜めからの見え方は未確認。',16)
    page.save(root/'_viz91.png')
if __name__=='__main__':
    sheet()
    (out/'撮影との照合.json').write_text(json.dumps(evidence(),ensure_ascii=False,indent=2))

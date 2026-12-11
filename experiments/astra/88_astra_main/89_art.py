"""依頼89。口と眉の実画素から、RGB・被覆率・配置を生成する。Pillowのみ。"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps, ImageFilter, ImageChops
from statistics import median
import json
ROOT=Path(__file__).resolve().parent
A=ROOT/'89_assets'
I=ROOT/'入力'
LZ=Image.Resampling.LANCZOS
REF=Image.open(A/'依頼06_目標_正面.png').convert('RGB')
HEAD=Image.open(I/'head_front.png').convert('RGB')
# 正面の目の高さにおける左右頬境界、右目の目頭/目尻、両目中心Y、顎先Y。
# 正本2枚は閉口。同じ顔の06の表情コマを座標で読み、顔幅と眼幅の両方でスケールを決める。
LAND={'head_front':[239,790,569,741,546,858],
      'settei_kao':[358,815,651,795,653,911],
      'settei_3men':[432,526,492,522,178,232],
      '06_あ':[130,324,253,313,681,790]}
# x,yは元の06正面の座標。眼・顎は同じテンプレートに配置された各コマで読む。
MOUTHS=[
 ('あ','a',(203,723,255,776),0,0,'06 下段1 あ',1,1),
 ('い','i',(639,730,707,759),443,0,'06 下段2 い',1,1),
 ('う','u',(662,290,686,313),443,-443,'06 上段2 小さい丸口を横0.85・縦0.76倍にすぼめる',.85,.76),
 ('え','e',(1090,727,1148,771),887,0,'06 下段3 開いた笑顔を「え」に転用',1,1),
 ('お','o',(662,290,686,313),443,-443,'06 上段2 おどろきの丸口を拡大した「お」',1.38,1.5),
 ('にっこり','smile',(1541,290,1583,308),1330,-443,'06 上段4 閉じた笑顔',1,1)]
def smooth(x):
    t=max(0.,min(1.,x))
    return t*t*(3-2*t)

def cut(ref,region,closed):
    crop=ref.crop(region)
    bg=tuple(median([crop.getpixel((x,y))[k] for x in range(crop.width) for y in (0,crop.height-1) ]) for k in range(3))
    p=crop.load()
    # 線の外周と同じ行の左右境界を取り、白い歯の内側は埋める。
    mask=Image.new('L',crop.size)
    for y in range(crop.height):
        xs=[x for x in range(crop.width) if p[x,y][1]<bg[1]-17 and p[x,y][2]<bg[2]-10]
        if not xs:continue
        if closed:
            for x in xs: mask.putpixel((x,y),255)
        else: ImageDraw.Draw(mask).line((xs[0],y,xs[-1],y),fill=255)
    core=mask.getbbox()
    if not core:raise ValueError(region)
    # 1画素縁と歯の上部を含む。画材側の細いハイライトも残す。
    margin=(max(0,core[0]-2),max(0,core[1]-2),min(crop.width,core[2]+2),min(crop.height,core[3]+2))
    mask=mask.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(.48))
    absbox=[region[n%2]+v for n,v in enumerate(core)]
    return crop.crop(margin),mask.crop(margin),absbox,[region[n%2]+v for n,v in enumerate(margin)]

def mouth():
    target,ref=LAND['head_front'],LAND['06_あ']
    sx=((target[1]-target[0])/(ref[1]-ref[0])+(target[3]-target[2])/(ref[3]-ref[2]))/2
    sy=(target[5]-target[4])/(ref[5]-ref[4])
    data={}
    for label,stem,region,dx,dy,source,wx,wy in MOUTHS:
        rgb,mask,box,padded=cut(REF,region,label=='にっこり')
        # 顔の中心は06の鼻・口の共通中心列230、モデルの左右中心512。
        cx=512+((padded[0]+padded[2])/2-dx-230)*sx
        cy=target[4]+((padded[1]+padded[3])/2-dy-ref[4])*sy
        w=(padded[2]-padded[0])*sx*wx; h=(padded[3]-padded[1])*sy*wy
        rgb.save(A/f'{stem}_rgb.png')
        mask.save(A/f'{stem}_mask.png')
        data[label]={'id':stem,'source':source,'source_box':box,'padded_source':padded,
            'box':[cx-w/2,cy-h/2,cx+w/2,cy+h/2],
            'ink_width_px':round((box[2]-box[0])*sx*wx,2),'ink_height_px':round((box[3]-box[1])*sy*wy,2),
            'reference_ratios':[(box[2]-box[0])/(ref[1]-ref[0]),(box[2]-box[0])/(ref[3]-ref[2])],
            'center_target':[cx,cy]}
    # 中立肌は86の同じUV。元の弧に重なる部分だけを消す。
    old=Image.open(I/'86_mouth/mouth86.png').convert('RGB')
    clean=old.copy(); line=Image.new('L',old.size)
    for x in range(31*4,145*4):
        # 白縁も含めた左右両方の口角を覆う。列ごとの暗色閾値では白縁だけが残る。
        y0,y1=25*4,56*4
        ca,cb=old.getpixel((x,y0)),old.getpixel((x,y1))
        for y in range(y0,y1+1):
            t=(y-y0)/(y1-y0)
            clean.putpixel((x,y),tuple(round(i*(1-t)+j*t) for i,j in zip(ca,cb)))
            coverage=smooth(min((x/4-31)/7,(145-x/4)/7,(y/4-25)/6,(56-y/4)/6))
            line.putpixel((x,y),round(coverage*255))
    clean.save(A/'mouth_clean_rgb.png')
    line.save(A/'mouth_erase_mask.png')
    return data

def brows():
    data={}
    for side,box in [('R',(566,378,767,457)),('L',(254,378,454,457))]:
        crop=HEAD.crop(box)
        rgb=crop.resize((crop.width*4,crop.height*4),Image.Resampling.BICUBIC)
        g=rgb.getchannel('G')
        # 219は85の眉抽出値。元の狭いマスクの上端を引き継がず、肌に溶ける部分も採る。
        mask=g.point(lambda v:round(255*smooth((227-v)/11)))
        support=crop.getchannel('G').point(lambda v:255 if v<219 else 0).filter(ImageFilter.MaxFilter(5))
        mask=ImageChops.multiply(mask,support.resize(mask.size,Image.Resampling.BILINEAR))
        rgb.save(A/f'brow_{side}_rgb.png'); mask.save(A/f'brow_{side}_mask.png')
        bbox=mask.point(lambda a:255 if a>=32 else 0).getbbox()
        assert bbox[1]>=8*4 and bbox[3]<mask.height-4
        data[side]={'box':box,'ink_box_4x':bbox,'top_padding_px':bbox[1]/4}
    return data

def main():
    meta={'landmarks':LAND,'closed_reference_mouth_boxes':{'settei_kao':[550,793,629,806],'settei_3men':[471,208,489,211]},
          'mouths':mouth(),'brows':brows()}
    (A/'geometry.json').write_text(json.dumps(meta,indent=2,ensure_ascii=False))
    print([(k,v['source_box'],v['ink_width_px'],v['ink_height_px'],v['center_target']) for k,v in meta['mouths'].items()])
if __name__=='__main__':main()

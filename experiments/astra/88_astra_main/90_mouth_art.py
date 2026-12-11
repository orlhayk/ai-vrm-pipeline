"""89口絵のコピーを出発点に、変更する4口だけ元の06画像で輪郭を再抽出する。PIL。"""
from pathlib import Path
from shutil import copyfile
from statistics import median
import json
from PIL import Image,ImageChops,ImageDraw,ImageFilter

ROOT=Path(__file__).resolve().parent
OLD=ROOT/'89_assets'
OUT=ROOT/'90_assets'
OUT.mkdir(exist_ok=True)
LZ=Image.Resampling.LANCZOS
S=8
ref=Image.open(OLD/'依頼06_目標_正面.png').convert('RGB')
spec=json.loads((OLD/'geometry.json').read_text())['mouths']

def edges(m):
    w,h=m.size
    return max(m.crop(b).getextrema()[1] for b in [(0,0,w,1),(0,h-1,w,h),(0,0,1,h),(w-1,0,w,h)])

def extract(s):
    x0,y0,x1,y1=s['source_box']
    margin=6
    box=(x0-margin,y0-margin,x1+margin,y1+margin)
    crop=ref.crop(box)
    w,h=crop.size
    rgb=crop.resize((w*S,h*S),Image.Resampling.BICUBIC)
    pix=rgb.load()
    m=Image.new('L',rgb.size)
    draw=ImageDraw.Draw(m)
    # 虹彩と同様に、外縁のサブ画素位置を拡大元絵から追う。内部の白い歯は埋める。
    # 範囲を元の口＋1pxに限定して、顎の輪郭や近くの肌を拾わない。
    for y in range((margin-1)*S,(h-margin+1)*S):
        xs=[x for x in range((margin-1)*S,(w-margin+1)*S) if pix[x,y][1]<211 and pix[x,y][2]<216]
        if xs: draw.line((min(xs),y,max(xs),y),fill=255)
    # 輪郭の短い水平段を元絵の1画素弱で丸め、境界だけを細くアンチエイリアスする。
    field=m.filter(ImageFilter.GaussianBlur(.82*S))
    m=field.point(lambda v:round(max(0,min(1,(v-56)/140))*255))
    assert edges(m)==0
    return rgb,m

def save(stem,rgb,mask):
    rgb.save(OUT/(stem+'_rgb.png'))
    mask.save(OUT/(stem+'_mask.png'))
    bbox=mask.point(lambda v:255 if v>=128 else 0).getbbox()
    return [v/mask.size[i%2] for i,v in enumerate(bbox)]

def neutral():
    before=Image.open(ROOT/'入力/86_mouth/mouth86.png').convert('RGBA')
    skin=Image.open(OLD/'mouth_clean_rgb.png').convert('RGB')
    im=before.copy()
    changed=0; peak=0; after_peak=0
    for x in range(33*4,143*4):
        dark=[y for y in range(29*4,52*4) if before.getpixel((x,y))[1]<211]
        if not dark:continue
        # 暗い線の最下行の下だけ。GとBが周りの肌を超えた白い反射を肌へ戻す。
        for y in range(max(dark)+1,min(max(dark)+27,57*4)):
            c=before.getpixel((x,y));base=skin.getpixel((x,y))
            excess=min(c[1]-base[1],c[2]-base[2])
            if excess<=0:continue
            k=min(1,excess/3)
            new=tuple(round(v+(b-v)*k) for v,b in zip(c[:3],base))
            im.putpixel((x,y),(*new,c[3]));changed+=1
            peak=max(peak,excess);after_peak=max(after_peak,min(new[1]-base[1],new[2]-base[2]))
    assert im.getchannel('A').tobytes()==before.getchannel('A').tobytes()
    im.save(OUT/'mouth90_neutral.png')
    im.convert('RGB').save(OUT/'mouth90_stroke_rgb.png')
    return {'changed_pixels_4x':changed,'lower_rim_excess_before_after':[peak,after_peak]}

def main():
    data={}
    for name,s in spec.items():
        stem=s['id']
        if name in ('う','にっこり'):
            for suffix in ('rgb','mask'):
                f=stem+'_'+suffix+'.png';copyfile(OLD/f,OUT/f)
            data[name]={'id':stem,'box89':s['box']}
        else:
            rgb,mask=extract(s)
            data[name]={'id':stem,'ink_fraction':save(stem,rgb,mask)}
    # 開き始めの「あ」は設定画の小さい丸口。小さい値で大きい「あ」の歯を圧縮しない。
    # 89の「う」と同じ実画素を、完成「あ」と同じUVの輪郭寸法に登録する。
    early,em=extract(spec['う'])
    target=Image.open(OUT/'a_mask.png');dim=target.size
    def bbox(m):return m.point(lambda v:255 if v>=128 else 0).getbbox()
    old,new=bbox(em),bbox(target)
    scale=[(old[i+2]-old[i])/(new[i+2]-new[i]) for i in range(2)]
    warp=(scale[0],0,old[0]-new[0]*scale[0],0,scale[1],old[1]-new[1]*scale[1])
    rgb=early.transform(dim,Image.Transform.AFFINE,warp,Image.Resampling.BICUBIC)
    mask=em.transform(dim,Image.Transform.AFFINE,warp,Image.Resampling.BICUBIC)
    save('a_early',rgb,mask)
    for f in ('mouth_clean_rgb.png','mouth_erase_mask.png'):copyfile(OLD/f,OUT/f)
    report=neutral()
    (OUT/'mouths.json').write_text(json.dumps(data,ensure_ascii=False,indent=2))
    (OUT/'neutral_check.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print(report)
if __name__=='__main__':main()

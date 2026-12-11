"""本体の頬のalphaと、目〜眉間の肌補間を元絵で直す。目の線は補正マスク外。"""
from pathlib import Path
from PIL import Image,ImageChops,ImageFilter
import json
root=Path(__file__).resolve().parent
a=root/'89_assets';src=root/'入力'
head=Image.open(src/'head_front.png').convert('RGB')
face=Image.open(src/'face_paste_front_noeyeRL.png').convert('RGBA')
def smooth(t):
    t=min(1,max(0,t));return t*t*(3-2*t)
zone=Image.new('L',head.size)
old=face.load();h=head.load();z=zone.load()
for y in range(440,710):
    # 明るい四角の外側にある頬輪郭まで、なだらかに薄くする。
    expected=810-.29*(y-420)
    for sign in [-1,1]:
        scan=range(round(expected)-15,round(expected)+16)
        edges=[q for q in scan if h[q if sign==1 else 1023-q,y][1]<151]
        rim=min(edges) if edges else expected
        for q in range(545,round(rim)):
            x=q if sign==1 else 1023-q
            weight=smooth((q-545)/24)*smooth((rim-q-5)/33)
            # 実際のまゆ・まつ毛の画素をまたがない2帯。
            cheek=smooth((y-574)/23)*smooth((710-y)/42)
            between=smooth((y-442)/15)*smooth((488-y)/12)
            weight*=max(cheek,between)
            r,g,b=h[x,y]
            if not weight or r<240 or g<204 or r-g<8:continue
            donor=h[x,y];prior=old[x,y]
            alpha=round(prior[3]+(255-prior[3])*weight)
            color=tuple(round(o+(d-o)*weight) for o,d in zip(prior[:3],donor))
            old[x,y]=(*color,alpha)
            z[x,y]=round(weight*255)
face.save(a/'face89_clean.png')
for side in ['R','L']:
    folder=src/('84_eye' if side=='R' else '87_eyeL')
    curves=json.loads((folder/('eye84_curves.json' if side=='R' else 'curves.json')).read_text())
    for kind,file in ([('lid','eye84_lid'),('closed','eye85_closed')] if side=='R' else [('lid','eye87L_lid'),('closed','eye87L_closed')]):
        im=Image.open(folder/(file+'.png')).convert('RGBA')
        zone4=zone.crop(curves['box']).resize(im.size,Image.Resampling.BICUBIC)
        # 元の目の線やハイライトの近くは残す。肌だけを本体側へ任せる。
        ink=im.getchannel('G').point(lambda v:255 if v<202 else 0).filter(ImageFilter.MaxFilter(15))
        erase=ImageChops.subtract(zone4,ink)
        im.putalpha(ImageChops.multiply(im.getchannel('A'),ImageChops.invert(erase)))
        im.save(a/f'{side}_{kind}_skin89.png')

"""髪なしの同条件実写で上まぶた由来の塗りを分離し、元RGBの被覆だけを整理。"""
from pathlib import Path
import json, math
from statistics import median
from PIL import Image,ImageChops,ImageFilter
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'96_素材'
def smooth(v):
    v=min(1,max(0,v));return v*v*(3-2*v)
def make():
    OUT.mkdir(exist_ok=True)
    photos=[Image.open(ROOT/'94_shots'/('94_髪なし_正面_'+k+'.png')).convert('RGB') for k in ('じと目_000','笑い目_100','まばたき_100')]
    def proj(x,y):
        return (round(520+(x/1024-.49996)/3.0788*1040/.202),round(200-((1-y/1024+3.7467)/2.9124-1.448)*1040/.202))
    result={}
    for side,l in [('L',224),('R',540)]:
        box=json.loads((ROOT/'入力'/('87_eyeL/curves.json' if side=='L' else '84_eye/eye84_curves.json')).read_text())['box']
        l,y0,r,_=box
        pic=Image.open(ROOT/'92_ocular'/f'{side}_lid_skin92.png').convert('RGBA')
        S=pic.width/(r-l)
        # 保護するのは線・枝先・元の赤い陰。明るい肌の被覆のみ上端へ向けて抜く。
        G=pic.getchannel('G'); protect=G.point(lambda g:round(255*smooth((225-g)/19))).filter(ImageFilter.MaxFilter(11))
        mask=Image.new('L',(1,pic.height))
        for j in range(pic.height):
            y=y0+(j+.5)/S
            mask.putpixel((0,j),round(255*smooth((498-y)/12)))
        drop=ImageChops.multiply(mask.resize(pic.size),ImageChops.invert(protect))
        new=pic.copy()
        new.putalpha(ImageChops.multiply(pic.getchannel('A'),ImageChops.invert(drop)))
        new.save(OUT/f'96_{side}_上まぶた.png')
        rows=[]
        for u in range(310,417):
            x=u if side=='L' else 1023-u
            for y in range(480,487):
                q=proj(x,y);p=tuple(im.getpixel(q) for im in photos)
                uv=(int((x-l)*S),int((y-y0)*S))
                if G.getpixel(uv)<225 or protect.getpixel(uv)>30:continue
                rows.append((abs(p[0][1]-p[1][1]),abs(p[2][1]-p[1][1]),pic.getpixel(uv)[3],new.getpixel(uv)[3]))
        def stats(vals):return [round(sum(vals)/len(vals),2),max(vals)]
        result[side]={'領域':'左元絵x310..416・右鏡像、y480..486。線とその近傍を除外','画素数':len(rows),
                      **{name:stats(col) for name,col in zip(('94写真_中立と笑い目G差_平均最大','94写真_閉と笑い目G差_平均最大','旧の肌α_平均最大','新の肌α_平均最大'),zip(*rows))}}
    (OUT/'96_肌計測.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    print(result)
if __name__=='__main__':make()

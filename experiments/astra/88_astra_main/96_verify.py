"""94実写と96素材の比較、採用形と瞳孔の照合。Blender不要。"""
from pathlib import Path
from statistics import median
import json,runpy
from PIL import Image, ImageDraw, ImageFont, ImageOps
ROOT=Path(__file__).resolve().parent
DIR=ROOT/'96_素材'
A=runpy.run_path(str(ROOT/'94_swap_art.py'))
FONT=ImageFont.truetype('/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc',17)
def tile(im,i):
    x=3+526*(i%8);y=3+294*(i//8)
    return im.crop((x,y,x+520,y+288))
def at(version,name,v):
    if version==96:return round(v*60)
    return round(63*min(1,v+.04*max(0,(v-.7)/.26) if name.startswith('まばたき') else 3*v))
def inspect():
    skin=A['old']['skin']()
    pose_values=[0,.05,.1,.15,.2,.25,.3,.4,.5,.75,1]
    blink_values=[.5,.6,.65,.7,.75,.8,.85,.9,.95,1]
    result={'測定':'開口の指標は元絵x307..333の白目域。α>180・全RGB>190・RGB幅<40の列画素数の中央値を元絵pxに換算。暗い虹彩域は含めない。線心は元絵x310..333のG<100の主線の断面中央値。旧は94の段素材、新は96の段素材。'}
    page=Image.new('RGB',(1410,716),'#fffaf5');draw=ImageDraw.Draw(page)
    draw.text((12,8),'左目の途中　採用素材を同じ肌に合成したPIL比較',font=FONT,fill='#352822')
    peye=A['old']['source']('iris')
    points=[(x,y) for x in range(316,350) for y in range(134,176) if peye.getpixel((x,y))[1]<=52 and peye.getpixel((x,y))[3]==255]
    for row,name in enumerate(('笑い目','じと目','まばたきL')):
        for j,vn in enumerate((94,96)):
            sheet=Image.open(ROOT/f'{vn}_素材/{vn}_{name}.png')
            vals=blink_values if row==2 else pose_values
            data={}
            for v in vals:
                frame=tile(sheet,at(vn,name,v))
                heights=[];centers=[]
                for u in range(307,334):
                    ix=2*(u-224)
                    heights.append(sum(1 for y in range(70,235) if (lambda p:p[3]>180 and min(p[:3])>190 and max(p[:3])-min(p[:3])<40)(frame.getpixel((ix,y))))/2)
                    if 310<=u:
                        pts=[y for y in range(74,243) if (lambda p:p[3]>200 and p[1]<100)(frame.getpixel((ix,y)))]
                        runs=[]
                        for y in pts:
                            if not runs or y!=runs[-1][-1]+1:runs.append([])
                            runs[-1].append(y)
                        if runs:centers.append(median(max(runs,key=len))/2+462)
                data[str(v)]={'白目高px':median(heights),'まつ毛線心y':median(centers) if centers else None}
                if name=='笑い目' and v==.2:
                    data[str(v)]['瞳孔元RGBA完全一致_画素と全数']=[sum(frame.getpixel(p)==peye.getpixel(p) for p in points),len(points)]
            result[f'{vn}_{name}']=data
            y=44+(2*row+j)*111
            draw.text((9,y+19),f'{vn} {name.rstrip("L")}',font=FONT,fill='#352822')
            for col,v in enumerate(vals):
                fr=tile(sheet,at(vn,name,v))
                crop=Image.alpha_composite(skin,fr).convert('RGB').resize((116,67),Image.Resampling.LANCZOS)
                x=121+col*117;page.paste(crop,(x,y))
                draw.text((x+37,y+69),f'{v*100:.0f}%',font=FONT,fill='#352822')
    end={'笑い目':A['pair'](ROOT/'91_assets','smileeye_L'),'じと目':A['pair'](ROOT/'93_素材','93_じと目_C_L')}
    for s in 'LR':
        im=Image.open(ROOT/'92_ocular'/f'{s}_closed_skin92.png').convert('RGBA').resize((520,288),A['LZ'])
        end['まばたき'+s]=im if s=='L' else ImageOps.mirror(im)
    for n,im in end.items():
        assert tile(Image.open(DIR/f'96_{n}.png'),60).tobytes()==im.tobytes(),n
    result['終端RGBA一致']=list(end)
    (DIR/'96_途中計測.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))
    page.save(ROOT/'96_途中比較.png')

def hair_comparison():
    name='94_髪あり_45度_笑い目_100.png'
    a=Image.open(ROOT/'94_shots'/name).convert('RGB')
    b=Image.open(ROOT/'94_shots'/name.replace('髪あり','髪なし')).convert('RGB')
    crop=(698,114,850,203)
    orig=a.crop(crop); ref=b.crop(crop); pred=orig.copy()
    # 正本で実際に隠れる近眼の部分だけへ、線を14%重ねた見本。線形光で混ぜる。
    def linear(i):
        v=i/255
        return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
    def encode(v):return round(255*(12.92*v if v<=.0031308 else 1.055*v**(1/2.4)-.055))
    for x in range(orig.width):
        for y in range(orig.height):
            c=orig.getpixel((x,y)); e=ref.getpixel((x,y))
            if e[1]<80 and c[1]-e[1]>65:
                pred.putpixel((x,y),tuple(encode(.86*linear(v)+.14*linear(w)) for v,w in zip(c,e)))
    page=Image.new('RGB',(990,288),'#fffaf5');d=ImageDraw.Draw(page)
    d.text((9,7),'45度・笑い目　中央の細い毛束と手前のまつ毛',font=FONT,fill='#352822')
    for j,(im,name) in enumerate([(ref,'94実写　髪なし'),(orig,'94実写　髪あり'),(pred,'Yの濃さ見本　PIL合成')]):
        page.paste(im.resize((318,186),Image.Resampling.LANCZOS),(8+328*j,45))
        d.text((9+328*j,239),name,font=FONT,fill='#352822')
    page.save(ROOT/'96_前髪の交点.png')

if __name__=='__main__':inspect();hair_comparison()

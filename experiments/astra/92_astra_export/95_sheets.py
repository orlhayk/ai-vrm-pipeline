"""5段の写真と、同条件で撮った94/95の顔領域の差を集計する。"""
from pathlib import Path
import json,sys,math
from PIL import Image,ImageDraw,ImageFont,ImageChops,ImageStat
from importlib import import_module
C=import_module('95_common')
ROOT=C.ROOT
font=ImageFont.truetype('/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc',17)
def stats(im,ref,box):
    difference=ImageChops.difference(im.convert('RGB').crop(box),ref.convert('RGB').crop(box))
    return round(sum(ImageStat.Stat(difference).mean)/3,3)
def frame(folder,name,angle,pct):
    return Image.open(folder/f'{name}_{angle}_{pct:03}.png').convert('RGB')
def sheet(mode):
    vrm=ROOT/'95_shots'
    out=vrm if mode in ('vrm','sheets') else ROOT/'95_shots_blender'
    rows=[('VRM・CPU',vrm)] if mode in ('vrm','sheets') else [('94・Blender',out/'94'),('95・Blender',out/'95'),('VRM・CPU',vrm)]
    rows=[r for r in rows if r[1].is_dir()]
    metrics={}
    for name in C.EXPRS:
        page=Image.new('RGB',(5*206,2*len(rows)*239),'#fffaf5')
        draw=ImageDraw.Draw(page)
        for ai,angle in enumerate((0,45)):
            # 共通正射影。顔の中央／片側を含め、髪・首・背景を除く。
            box=(75,140,366,262) if name!='aa' else (142,275,297,360)
            if angle==45:box=(36,140,310,263) if name!='aa' else (83,275,244,360)
            for ri,(label,folder) in enumerate(rows):
                y=(ai*len(rows)+ri)*239
                for i,pct in enumerate((0,25,50,75,100)):
                    im=frame(folder,name,angle,pct)
                    draw.text((206*i+4,y+2),f'{label}  {angle}°  {pct}%',font=font,fill='#332d29')
                    page.paste(im.resize((206,206),Image.Resampling.LANCZOS),(206*i,y+29))
                    if mode=='blender' and label=='95・Blender':
                        metrics[f'{name}/{angle}/{pct}']=dict(roi=box,mean_rgb_difference=stats(im,frame(out/'94',name,angle,pct),box))
        page.save(out/('横一覧_'+name+'.jpg'),quality=92)
    if mode=='sheets':return
    if mode=='blender':
        (out/'94と95の画素差.json').write_text(json.dumps(metrics,indent=2))
    else:
        # 94の保存座標を数式で再現した口との比較。照明・GPU差を持ち込まない。
        mouth_errors={}
        page=Image.new('RGB',(4*152,6*91),'#fffaf5');draw=ImageDraw.Draw(page)
        for i,pct in enumerate((25,50,75)):
            for j,angle in enumerate((0,45)):
                trial=frame(vrm,'aa',angle,pct)
                ref=Image.open(vrm/f'94口再計算_{angle}_{pct:03}.png')
                # 440正方の正射影。口の中心をワールド座標から投影。
                cx=round(220+440/.30*(.0*math.cos(math.radians(angle))-(.086-.03)*math.sin(math.radians(angle))))
                cy=round(220-440/.30*(1.385-1.461))
                box=(cx-42,cy-28,cx+42,cy+28)
                mouth_errors[f'{angle}/{pct}']=dict(roi=box,mean_rgb_difference=stats(trial,ref,box))
                for k,(label,im) in enumerate([('94再計算',ref),('95 VRM',trial)]):
                    x=(j*2+k)*152;y=i*180
                    draw.text((x+4,y+4),f'{label} {angle}°',font=font,fill='#302a24')
                    draw.text((x+4,y+26),f'{pct}%',font=font,fill='#302a24')
                    page.paste(im.crop(box).resize((150,100),Image.Resampling.NEAREST),(x,y+54))
        page.save(vrm/'口_94途中との比較.png')
        (vrm/'口の途中_画素差.json').write_text(json.dumps(mouth_errors,indent=2))
        # 以前94で撮った75%の実写真は両角度がある。撮影設定を合わせたVRM写真と比較。
        archive=ROOT.parent/'88_astra_main/94_shots'
        for a,view in [(0,'正面'),(45,'45度')]:
            ref=archive/f'94_髪なし_{view}_まばたき_075.png'
            if ref.is_file():
                im=Image.open(vrm/f'照合94_blink_{a}_075.png')
                orig=Image.open(ref)
                if im.size!=orig.size:raise ValueError((im.size,orig.size))
                # 横長の眼域全体。素肌の明度差も入る。
                box=(130,65,910,320)
                metrics[view]=dict(roi=box,mean_rgb_difference=stats(im,orig,box),ref=str(ref))
                compare=Image.new('RGB',(1040,850),'white')
                for y,label,pic in [(0,'94 Blender 実写',orig),(425,'95 VRM CPU',im)]:
                    ImageDraw.Draw(compare).text((10,y),label,font=font,fill='black');compare.paste(pic,(0,y+24))
                compare.save(vrm/f'94照合_75_{view}.jpg',quality=93)
        (vrm/'94実写75_差.json').write_text(json.dumps(metrics,ensure_ascii=False,indent=2))
if __name__=='__main__':sheet(sys.argv[1])

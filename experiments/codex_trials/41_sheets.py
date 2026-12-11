import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

import sys
root=Path(__file__).resolve().parents[1]
out=root/'out/41_髪_候補1_前髪を束で作る'
old=next(out.parent.glob('40*'))/'frames'
views=['正面','左','右','左斜め','右斜め','見上げ','後ろ','真上']
font=ImageFont.truetype('/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc',28)
names=[]
def save(sheet,name):
    sheet.save(out/name,quality=92)
    names.append(name)
def pair(folder,views,name,trial=False):
    sources = [('依頼40',old/'after'/folder),('1束',out/'frames/one')] if trial else [
        ('依頼39',old/'before'/folder),('依頼40',old/'after'/folder),('依頼41',out/'frames/after'/folder)]
    sheet=Image.new('RGB',(1000*len(sources),len(views)*1044),'#e8e8e8')
    draw=ImageDraw.Draw(sheet)
    for i,view in enumerate(views):
        for j,(label,path) in enumerate(sources):
            im=Image.open(path/(view+'.png')).convert('RGBA')
            assert im.size==(1000,1000),im.size
            x,y=j*1000,i*1044
            sheet.paste(im,(x,y+44),im)
            draw.text((x+18,y+4),f'{label}　{view}',font=font,fill='#222')
    save(sheet,name)

if '--one' in sys.argv:
    pair('close',[views[i] for i in (0,3,2,5)],'途中確認/1束の試し.jpg',True)
    sys.exit()

pair('chest',views,'01_39と40と今_胸から上.jpg')
pair('close',views[:6],'02_顔の寄り.jpg')
pair('hair',views,'03_髪だけ.jpg')

sheet=Image.new('RGB',(3000,2088),'#fafafa')
draw=ImageDraw.Draw(sheet)
ref=out.parent/'32_候補1の素体の絵/tripo_入力'
for i,view in enumerate(('正面','右')):
    im=Image.open(ref/f'頭_髪あり_{view}.png').convert('RGB')
    masks=[ImageChops.difference(im,Image.new('RGB',im.size,'white')).convert('L').point(lambda p:255 if p>28 else 0),
           Image.open(out/'frames/outline'/f'{view}.png').getchannel('A').point(lambda p:255 if p>128 else 0)]
    y=i*1044
    for col, (label, source) in enumerate([('手本',im),('今回',Image.open(out/'frames/outline'/f'{view}.png'))]):
        source=source.convert('RGBA')
        source.thumbnail((1000,1000))
        sheet.paste(source,(col*1000+(1000-source.width)//2,y+44),source)
        draw.text((col*1000+24,y+8),f'{view}　{label}',font=font,fill='#222')
    draw.text((2024,y+8),f'{view}　赤 手本 ／ 青 今　高さ合わせ',font=font,fill='#222')
    for mask,color in zip(masks,('#ac2637','#2259a8')):
        mask=mask.crop(mask.getbbox())
        w=round(mask.width*860/mask.height)
        mask=mask.resize((w,860),Image.Resampling.NEAREST)
        edge=ImageChops.subtract(mask.filter(ImageFilter.MaxFilter(5)),mask.filter(ImageFilter.MinFilter(5)))
        sheet.paste(color,(2000+(1000-w)//2,y+66),edge)
save(sheet,'04_手本の絵と並べ.jpg')
pair('wire',['正面','右','後ろ','真上'],'05_面の線.jpg')
pair('whole',['正面','真横'],'06_全身.jpg')
data=json.loads((out/'計測.json').read_text())
added=list(data['追加束'].values())
rows=[
    ('髪の頂点',f"{data['髪頂点_前']} → {data['髪頂点_今']}"),
    ('髪の面',f"{data['髪面_前']} → {data['髪面_今']}"),
    ('新しい束の頂点 / 面',f'{sum(x[0] for x in added)} / {sum(x[1] for x in added)}'),
    ('前髪　手本 / 粘土 / 今','約8 / 約7 / 9'),
    ('除去面',str(data['除去面'])),
    ('切り口の辺',f"{data['境界辺_前']} → {data['境界辺_今']}"),
    ('新しい束のすき間　最小 / 中央値', ' / '.join(f'{v:.2f} mm' for v in data['追加束全頂点のすき間_mm_最小中央値'])),
    ('髪全体の最大めり込み（頂点）',f"{data['頂点でのめり込み最大_mm']:.2f} mm"),
    ('素体頂点の最大移動',f"{data['素体最大ずれ_mm']:.2f} mm"),
    ('保護範囲の元の面 / 消えた面',f"{data['保護領域の元面']} / {data['保護領域の消失面']}"),
    ('前髪と目の重なり　手本 / 今','約6% / 約50%（正面画像の目視概算）'),
]
sheet=Image.new('RGB',(1550,len(rows)*58),'white')
draw=ImageDraw.Draw(sheet)
for i,(label,value) in enumerate(rows):
    if i%2==0:
        draw.rectangle((0,i*58,1550,i*58+58),fill='#ededed')
    draw.text((20,i*58+10),label,font=font,fill='#222')
    draw.text((770,i*58+10),value,font=font,fill='#222')
save(sheet,'07_数字の表.jpg')

sections = ['01_39と40と今_胸から上.jpg','04_手本の絵と並べ.jpg',
            '途中確認/1束の試し.jpg', *[n for n in names if not n.startswith(('01','04'))]]
html = """<!doctype html><html lang="ja"><meta charset="utf-8"><title>候補1の髪</title>
<style>body{font:17px system-ui,sans-serif;max-width:1250px;margin:30px auto;padding:0 16px}img{width:100%}summary{cursor:pointer;padding:10px}</style>
<h1>前と今</h1><p>左から依頼39、40、41です。前髪を9束、顔の横を左右3束ずつ作りました。毛先は細くなりましたが、前髪の途中に段があり、頬や首の横に角ばった面が残っています。</p>
<nav><a href="#before">前と今</a>　<a href="#reference">手本の絵と並べ</a></nav>
"""
for i, name in enumerate(sections):
    label = ['前と今','手本の絵と並べ'][i] if i<2 else Path(name).stem
    html += f'<details id="{["before","reference"][i] if i<2 else "plate"+str(i)}" {"open" if i<2 else ""}><summary>{label}</summary><a href="{name}"><img loading="lazy" src="{name}" alt="{label}"></a></details>'
(out/'結果.html').write_text(html,encoding='utf-8')

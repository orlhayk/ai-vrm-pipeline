"""Blenderが出力した絵から比較表と8秒GIFを組む。"""
from collections import deque
from html import escape
import json
from pathlib import Path
from statistics import median
from PIL import Image, ImageDraw, ImageFont

out = Path('out/25_色と不具合の直し')
frames = out/'撮影'
font_path = '/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc'
font = ImageFont.truetype(font_path,24)
ref = Path('素材/旧候補6から')
shirt_ref = ref/'03_全身の描き直し/全身_正面.png'
hood_ref = ref/'04_パーカーの案/パーカー着用_三面.png'

def picture(name):
    return Image.open(frames/(name+'.png')).convert('RGB')

def sheet(name, items, cols, cell):
    width,height = cell
    canvas = Image.new('RGB',(cols*width,((len(items)+cols-1)//cols)*(height+40)),'#f2eee9')
    draw = ImageDraw.Draw(canvas)
    for i,(tag,im) in enumerate(items):
        x,y = i%cols*width,i//cols*(height+40)
        im.thumbnail(cell,Image.Resampling.LANCZOS)
        canvas.paste(im,(x+(width-im.width)//2,y+40+(height-im.height)//2))
        draw.text((x+12,y+5),tag,font=font,fill='#242020')
    with (out/(name+'.jpg')).open('xb') as f:
        canvas.save(f,quality=93)

def still(name, tags, cols, cell):
    sheet(name,[(tag,picture(source)) for tag,source in tags],cols,cell)

def table(name, lines):
    im = Image.new('RGB',(1540,65+39*len(lines)),'#f2eee9')
    draw = ImageDraw.Draw(im)
    for i,line in enumerate(lines):
        draw.text((25,19+i*39),line,font=font,fill='#242020')
    with (out/(name+'.jpg')).open('xb') as f:
        im.save(f,quality=94)

motion = json.loads((out/'01_口の部品が飛ぶ_原因と前後.json').read_text())
metrics = json.loads((out/'計測.json').read_text())
mouth = {k:[round(max(f[k]['max'] for f in motion[s]),2) for s in ('前','後')] for k in motion['前'][0] if k.startswith('A・')}
head = max(v for condition in metrics['頭の回転_距離差mm'].values() for v in condition.values())
still('01_口の部品が飛ぶ_原因と前後',[('5.625秒｜開口キー加算','口_前'),('5.625秒｜開口キーの合計を1以下','口_後')],2,(680,680))

def samples(im,size,points):
    values=[]
    for x,y in points:
        px,py = round(x*im.width/size[0]),round(y*im.height/size[1])
        pixels = list(im.crop((px-2,py-2,px+3,py+3)).getdata())
        values.append(tuple(round(median(v)) for v in zip(*pixels)))
    return values

flat = Image.open(shirt_ref).convert('RGB')
hooded = Image.open(hood_ref).convert('RGB')
references = {
    'シャツ': samples(flat,(320,480),[(140,142),(179,144)]),
    'スカート': samples(flat,(320,480),[(140,210),(169,239)]),
    'パーカー': [(206,169,166),samples(hooded,(480,320),[(87,124)])[0]],
    '靴下': samples(flat,(320,480),[(145,433),(171,434)]),
    '靴': samples(flat,(320,480),[(143,456),(173,460)]),
}
points={'シャツ':[(242,142),(252,153)],'スカート':[(236,211),(264,218)],
        'パーカー':[(207,123),(272,129)],'靴下':[(229,421),(254,422)],'靴':[(225,445),(266,443)]}
color_lines = ['色の差｜各2点の5×5画素中央値（明部・影の候補）。RGBは8bit sRGB。端や別素材の混入は未確認。']
color_data={}
for tag, ref_rgb in references.items():
    before,after=[samples(picture(p),(480,480),points[tag]) for p in ('元_正面','全身_正面')]
    diff=[tuple(q-r for q,r in zip(a,b)) for a,b in zip(after,ref_rgb)]
    color_data[tag]={'手本':ref_rgb,'前':before,'後':after,'後差':diff,'撮影基準480px':points[tag]}
    color_lines.append(f'{tag}　手本 {ref_rgb}　前 {before}　後 {after}')
    color_lines.append(f'　今回 − 手本 {diff}')
color_lines.append('ボタン・ひも・ファスナー・リブの個別色は未解決。単色材質を共用。')
table('02_色_手本との差の表',color_lines)

def shadow(im):
    # パーカー左右の胸と、中央のシャツ前面の固定窓で急変の長さを数える。
    im=im.resize((400,400)).convert('L')
    results=[]
    for box in ((122,120,167,173),(230,120,275,173),(184,119,216,171)):
        cut=im.crop(box)
        w,h=cut.size
        p=list(cut.getdata())
        threshold=median(p)-9
        dark={i for i,v in enumerate(p) if v<threshold}
        edges=sum((i in dark)!=((i+step) in dark) for i in range(len(p))
                  for step in ((1,) if i%w<w-1 else ())+((w,) if i//w<h-1 else ()))
        count=0
        while dark:
            q=deque([dark.pop()])
            area=0
            while q:
                i=q.popleft()
                area+=1
                for j in (i-w,i+w,i-1 if i%w else -1,i+1 if i%w<w-1 else -1):
                    if j in dark:
                        dark.remove(j)
                        q.append(j)
            count += 1 <= area <= 20
        results.append([edges,count])
    return results

shadow_data={}
items=[]
for k in ('元','a','b','c','全部'):
    im=picture('影_'+k)
    counts=shadow(im)
    shadow_data[k]=counts
    items.append((f'{k}｜境界 {sum(a for a,b in counts)} / 小島 {sum(b for a,b in counts)}',im))
sheet('03_影のまだら_aとbとcと全部',items,3,(510,510))
still('04_靴下と靴',[('前','靴_元'),('今回','靴_後')],2,(680,680))
still('05_えりと肩と胸',[('前','えり_元'),('今回｜形状は未解決','えり_後')],2,(680,680))
still('06_指',[(f'{stage} {angle}',f'指_{stage}_{angle}') for stage in ('元','後') for angle in ('正面','背面')],2,(640,640))
still('07_髪と服',[(v,f'髪_{v}') for v in ('背面','斜め後ろ','横')],3,(560,560))
for shot in [f'全身_{v}' for v in ('正面','斜め','横','背面')]+[f'パーカーなし_{v}' for v in ('正面','斜め')]:
    with (out/('08_見せる物_'+shot.removeprefix('全身_')+'.jpg')).open('xb') as f:
        picture(shot).save(f,quality=94)
still('08_上半身と顔',[(f'{tag} {v}',f'顔_{tag}_{v}') for tag in ('ふだん','笑み','閉じ目の笑み','開口笑顔') for v in ('正面','斜め')],2,(1200,1200))
refs=[('手本 全身正面',flat.crop((280,0,710,1510))),('手本 パーカー正面',hooded.crop((205,13,515,997)))]
sheet('08_手本と並べ',refs+[('今回 正面',picture('全身_正面').crop((425,0,1175,1600)))],3,(720,1000))
still('08_前と今回',[(f'{tag} {v}',f'{src}_{v}') for tag,src in [('前','元'),('今回','全身')] for v in ('正面','斜め')],2,(900,900))
gifs = {}
for crop in ('全身','胸から上'):
    for v in ('正面','斜め'):
        name = f'09_通しの動き_{crop}'+('_45度' if v=='斜め' else '')+'.gif'
        images = [picture(f'動き_{crop}_{v}_{i:02}').quantize(colors=96) for i in range(64)]
        with (out/name).open('xb') as f:
            images[0].save(f,save_all=True,append_images=images[1:],duration=[120,130]*32,loop=0,optimize=True)
        with Image.open(out/name) as im:
            duration=0
            for i in range(im.n_frames):
                im.seek(i)
                duration+=im.info['duration']
            assert duration==8000 and (out/name).stat().st_size<=15_000_000
            gifs[name]={'再生時間ms':duration,'ファイルバイト':(out/name).stat().st_size,'コマ数':im.n_frames}
still('09_8コマ',[(f'{i/8:.3f}秒',f'動き_胸から上_正面_{i:02}') for i in (0,4,10,18,24,32,45,60)],4,(520,520))
contacts = json.loads((out/'交差計測.json').read_text())
notes=[
    '8秒・8fps・64時点 × 18顔部品。明部・影候補は同じ位置の点採取。',
    f'頭骨を左右・上下30度／傾き20度。通常・表情19・複合2条件。距離統計の最大差 {head:.5f} mm。',
    *[f'{k}｜顔面から最も遠い頂点、64時点の最大値 {a:.2f} → {b:.2f} mm' for k,(a,b) in mouth.items()],
    '口内の基準位置から展開するキーを加算すると外挿が起きる。合計を1以下にした。',
    '閉じ目の貼り面2枚に、人型骨の頭の重み1.0を追加。',
    '未解決｜えり・肩・胸、髪と服の交差、靴の立体的なすき間・突き抜け、衣装小物の個別色。',
    '未確認｜別アプリでの描画。Blendで手動編集する時の表情合成は撮影スクリプトと同じ制約が必要。',
    '影の比較は同じ照明・同じ3窓。全部案は境界長が最短、小島は元より増加。',
    f"片足荷重の交差｜髪×パーカー {contacts['髪×パーカー']}、髪×シャツ {contacts['髪×シャツ']}。",
    '靴下は足首の面への白材質で表現。斜め寄りで足首の白と靴の茶色を確認。',
    '背面と斜め後ろではパーカーの肩に明るい斑が残る。交差面の見た目への寄与は未分離。',
    '費用 0円。'
]
table('10_数字の表',notes)
with (out/'画素とGIFの計測.json').open('x') as f:
    json.dump({'色':color_data,'影_胸2窓とシャツ1窓':shadow_data,'GIF':gifs,'口内の最大距離mm':mouth},f,ensure_ascii=False,indent=2)
with (out/'結果.html').open('x') as f:
    f.write('<!doctype html><html lang="ja"><meta charset="utf-8"><title>依頼25の比較</title><style>body{background:#fbf8f2;color:#292523;font:17px system-ui;margin:40px auto;max-width:1150px;padding:0 18px}img{display:block;max-width:100%;height:auto}section{margin:2rem 0}h2{font-size:1.1rem}</style><h1>候補6 v2　依頼25の比較</h1>')
    f.write('<ul>'+''.join(f'<li>{escape(t)}</li>' for t in notes)+'</ul>')
    for p in sorted((*out.glob('*.jpg'),*out.glob('*.gif'))):
        name=escape(p.name,quote=True)
        f.write(f'<section><h2>{name}</h2><a href="{name}"><img src="{name}" loading="lazy" alt="{name}"></a></section>')
    for p in sorted((*out.glob('*.json'),*out.glob('*.blend'))):
        name=escape(p.name,quote=True)
        f.write(f'<p><a href="{name}">{name}</a></p>')
    f.write('</html>')

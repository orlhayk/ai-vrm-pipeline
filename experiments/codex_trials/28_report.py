import html
import json
import math
import statistics
import struct
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

root=Path(__file__).resolve().parents[1]
out=root/'out/28_VRoid見本の中身'
names=('A','Twist','候補6')
models={n:json.loads((out/f'{n}_実測.json').read_text()) for n in names}
# Select the Japanese family explicitly when several W4 fonts exist.
font_path=next(p for p in Path('/System/Library/Fonts').glob('* W4.ttc') if '角' in p.name)
def font(size):
    return ImageFont.truetype(str(font_path),size)

files=[]
def save(image,name):
    path=out/f'{name}.jpg'
    with path.open('wb') as stream:
        image.save(stream,format='JPEG',quality=90,optimize=True)
    files.append(path)

def montage(name,stages):
    size=300
    board=Image.new('RGB',(3*size+40,56+len(stages)*4*(size+36)),'#edf2f6')
    draw=ImageDraw.Draw(board)
    draw.text((12,11),name[3:].replace('_',' '),fill='#162a40',font=font(25))
    for section,stage in enumerate(stages):
        for view,angle in enumerate(('正面','真横','斜め45°','見上げ')):
            y=56+(section*4+view)*(size+36)
            for col,person in enumerate(names):
                x=12+col*(size+8)
                suffix='' if stage.endswith('線') else '_平光'
                with Image.open(out/f'{person}_{stage}_{view}{suffix}.jpg') as pic:
                    board.paste(pic.resize((size,size),Image.Resampling.LANCZOS),(x,y+29))
                draw.text((x,y),f'{person}  {stage}・{angle}',fill='#162a40',font=font(17))
    save(board,name)

def table(name,rows):
    board=Image.new('RGB',(1360,120+len(rows)*68),'#edf2f6')
    draw=ImageDraw.Draw(board)
    draw.text((24,20),name[3:].replace('_',' '),fill='#162a40',font=font(32))
    xs=(24,430,735,1040)
    for x,word in zip(xs,('項目',*names)):
        draw.text((x,77),word,fill='#1c5264',font=font(22))
    for idx,(label,*values) in enumerate(rows):
        y=112+idx*68
        draw.rectangle((12,y,1348,y+65),fill='#ffffff' if idx%2==0 else '#e1eaf1')
        for x,value in zip(xs,[label,*values]):
            draw.multiline_text((x,y+7),str(value),fill='#162a40',font=font(17),spacing=4)
    return board

def value(v):
    return '未確認' if v is None else f'{v:.3f}'

def row(label,fn):
    return [label,*[fn(models[n],n) for n in names]]

def vjson(path):
    with open(path,'rb') as handle:
        size=struct.unpack('<4s4I',handle.read(20))[3]
        return json.loads(handle.read(size))

for n,d in models.items():
    if n=='候補6':
        aliases={k:k for k in ('blink','aa','ih','ou','ee','oh','happy')}
    else:
        raw=vjson(d['入力'])
        ext=raw['extensions']
        if n=='A':
            binds=ext['VRM']['blendShapeMaster']['blendShapeGroups']
            d['VRM表情設定']=binds
            convert=dict(zip(('a','i','u','e','o','joy'),('aa','ih','ou','ee','oh','happy')))
            aliases={convert.get(g['presetName'],g['presetName']):f"target_{g['binds'][0]['index']}"
                for g in binds if len(g['binds'])==1 and g['binds'][0]['weight']==100}
            d['髪の描画プリミティブ数']=len(raw['meshes'][2]['primitives'])
        else:
            preset=ext['VRMC_vrm']['expressions']['preset']
            d['VRM表情設定']=preset
            aliases={}
            for k,g in preset.items():
                binds=g.get('morphTargetBinds',[])
                if len(binds)==1 and binds[0]['weight']==1:
                    node=raw['nodes'][binds[0]['node']]
                    targets=raw['meshes'][node['mesh']]['extras']['targetNames']
                    aliases[k]=targets[binds[0]['index']]
            d['髪の描画プリミティブ数']=len(next(m for m in raw['meshes'] if m['name']=='Hair')['primitives'])
        d['VRMノード制約']={node.get('name',str(i)):node['extensions']['VRMC_node_constraint']
            for i,node in enumerate(raw['nodes']) if 'VRMC_node_constraint' in node.get('extensions',{})}
    d['表情代表の最大変位']={k:max(d['表情形状'][name],key=lambda x:x['最大mm'])
        for k in ('blink','aa','ih','ou','ee','oh','happy')
        if (name:=aliases.get(k)) in d['表情形状']}
    seam=d['首境界']
    if seam and seam['高さmm・距離mm・頂点法線差度']:
        rows=seam['高さmm・距離mm・頂点法線差度']
        chin=d['首計測高さmm'][0]+.12*d['頭高mm']
        # Exclude head/scalp coincidences outside the lower jaw neighborhood.
        rows=[r for r in rows if chin-.01*d['頭高mm']<=r[0]<=chin+.25*d['頭高mm']]
        seam['あご近傍の0.1mm未満の対応数']=len(rows)
        seam['あご近傍の対応の座標記録']=rows
        seam['一致高さ範囲mm']=[min(x[0] for x in rows),max(x[0] for x in rows)]
        seam['法線差中央値度']=statistics.median(x[2] for x in rows)

neck=[row('頭高（髪を除く・mm）',lambda d,n:f"{d['頭高mm']:.1f}")]
neck += [row(k,lambda d,n:value(d['首の比'][k])) for k in models['A']['首の比']]
neck += [row('主断面の床からの高さ（mm）',lambda d,n:d['首計測高さmm'][0])]
seam_rows=[]
for n,d in models.items():
    s=d['首境界']
    seam_rows.append(f"{s['あご近傍の0.1mm未満の対応数']}頂点・法線差中央値{s['法線差中央値度']:.1f}°" if s else '顔と体が同じメッシュ\n首の筒は専用材質')
def spring(d,n):
    r=d['揺れ'].get('設定',{})
    if n=='A':
        return f"{len(r['boneGroups'])}群・球{sum(len(g['colliders']) for g in r['colliderGroups'])}個\n設定値は計測JSON"
    if n=='Twist':
        return f"{len(r['springs'])}鎖・球{sum('sphere' in c['shape'] for c in r['colliders'])}個\n1鎖{min(len(s['joints']) for s in r['springs'])}〜{max(len(s['joints']) for s in r['springs'])}点"
    return '土台に骨なし'

make=[
    ['首のつなぎ目（顔→体の近接）',*seam_rows],
    row('顔肌の頂点／面／四角面率',lambda d,n:f"{d['顔肌']['頂点']:,} / {d['顔肌']['面']:,} / {d['顔肌']['四角面率']:.0%}"),
    ['目・口まわりの部品','Face内の別材質\n白目・虹彩・眉・まつ毛・口内','Face内の別材質\n白目・虹彩・眉・アイライン・口内','眼球・まぶた・まつ毛・眉\n口の袋・歯・舌は別オブジェクト'],
    row('表情の形（名前の種類数）',lambda d,n:len(d['表情形状'])),
]
for k,label in zip(('blink','aa','ih','ou','ee','oh','happy'),('まばたき','あ','い','う','え','お','笑顔')):
    make.append(row(f'{label}の最大変位（mm）',lambda d,n: f"{d['表情代表の最大変位'][k]['最大mm']:.2f}" if k in d['表情代表の最大変位'] else '未確認'))
make += [
    row('髪オブジェクト数／描画単位数',lambda d,n:f"{len(d['髪部品'])} / {d.get('髪の描画プリミティブ数','対象外')}"),
    row('服の面（衣装の材質の合計）',lambda d,n:f"{sum(c['面数'] for c in d['服']):,}" if d['服'] else '土台に服なし'),
    row('上着の肌面距離 最小／中央値 mm',lambda d,n:next((' / '.join(f'{v:.2f}' for v in c['肌面までの符号なし最近接距離mm']) for c in d['服'] if 'Tops' in c['材質']),'土台に服なし')),
    row('上着の裏60mm以内に肌がある面',lambda d,n:next((f"{c['裏向き60mm以内で肌面に当たった面数']:,} / {c['面数']:,}" for c in d['服'] if 'Tops' in c['材質']),'土台に服なし')),
    row('骨の本数（Blenderで読んだ数）',lambda d,n:len(d['骨'])),
    row('揺れと当たり判定',spring),
    row('頭身（髪を除く頭頂〜最下点）',lambda d,n:f"{d['頭身']:.2f}"),
    row('全頂点／全ポリゴン',lambda d,n:f"{d['全頂点']:,} / {d['全面']:,}"),
    row('材質数／参照画像数',lambda d,n:f"{d['材質数']} / {len(d['画像'])}"),
    row('MToon設定のある材質数',lambda d,n:sum(bool(v) and v.get('shader','VRM/MToon')=='VRM/MToon' for v in d['MToon'].values())),
]
def weight_chart():
    im=Image.new('RGB',(1360,400),'#edf2f6')
    draw=ImageDraw.Draw(im)
    draw.text((24,10),'首の高さで変わる骨の重み（5mm刻みの平均）',font=font(26),fill='#162a40')
    colors=('#137183','#aa4f32')
    for j,n in enumerate(names):
        x=28+j*440
        draw.text((x,58),n,font=font(20),fill='#162a40')
        weights=models[n]['重み5mm区間（首・頭・頂点数）']
        if not weights or not models[n]['骨']:
            draw.text((x,116),'計測できる骨なし',font=font(18),fill='#162a40')
            continue
        heights=list(map(int,weights))
        span=max(1,max(heights)-min(heights))
        draw.rectangle((x,100,x+376,310),outline='#97a9b6')
        for k,color in enumerate(colors):
            pts=[(x+(int(z)-min(heights))*376/span,310-v[k]*210) for z,v in weights.items()]
            if len(pts)>1:
                draw.line(pts,fill=color,width=3)
            for px,py in pts:
                draw.ellipse((px-3,py-3,px+3,py+3),fill=color)
            draw.text((x+k*96,355),('首','頭')[k],font=font(18),fill=color)
        draw.text((x,320),f'{min(heights)} → {max(heights)} mm（床から）',font=font(17),fill='#162a40')
    return im

montage('01_三体並べ_全身と胸から上',['全身','胸上'])
montage('02_首まわり_寄りとワイヤー',['首','首線'])
montage('03_顔のワイヤー',['顔線'])
save(table('04_首の比の表',neck),'04_首の比の表')
construction=table('05_作りの表',make)
chart=weight_chart()
canvas=Image.new('RGB',(construction.width,construction.height+chart.height))
canvas.paste(construction,(0,0))
canvas.paste(chart,(0,construction.height))
save(canvas,'05_作りの表')
diff=[]
for key in ('首幅÷頭高','首奥行き÷頭奥行き','首前の後退÷頭高'):
    a,t,c=[models[n]['首の比'][key] for n in names]
    score=max(abs(a-c),abs(t-c))
    diff.append((score,[key,f'候補6 − A = {c-a:+.3f}',f'候補6 − Twist = {c-t:+.3f}',f'{c:.3f}']))
diff.sort(reverse=True)
save(table('06_候補6との差_大きい順',[r for _,r in diff]),'06_候補6との差_大きい順')
limits=[
'首の幅・奥行きは水平断面で測った。主断面は見本であごから頭高の12%下、候補6で依頼26の床上1445mm。切る位置は厳密には一致しない。頭の奥行きは顔肌輪郭の前後幅で代用したため、依頼26の画像分母とは異なる。',
'見える首の長さ、見本の肩先とあご裏角は共通のランドマークを確定できず未確認。見本の小さな首角度は水平断面の中心の変化で、骨とは別の値。',
'顔肌の数は肌材質の面を集計。候補6はあご以上に限定し、VRMはFaceの肌材質全体。VRM書き出し後の三角面から制作時の四角面率や輪の数は復元していない。ワイヤーは肌の上に表示し、非表示面や透明素材を一部含む。',
'首境界の法線はBlender取込後の頂点法線。表の近接数はあごのほぼ同じ高さから頭高の25%上までにあるFaceの頂点数で、UVや材質境界の重複を含みうる。首の輪の頂点数・縦段数・肌テクスチャの色合わせは未確認。',
'表情の変位は形状キーを単独で100%にしたときの頂点の最大値（シーンのメートルをmm換算）。候補6の母音に約212mmの変位が出るのは、折りたたまれた口の内部パーツも含むため。唇だけの変位や実行時の重ね掛け、見本の目の凹みと歯・舌の分離は未確認。',
'服の距離は服の頂点から最も近い肌面までの距離。交差の符号は取っていない。裏向きの線が肌に当たる場所で肌の残存を確認した。肌が消された範囲・縁の厚みは未確認。',
'髪のオブジェクト数や描画単位数は束数と一致しない。束数・断面・板か筒かは未確認。見本の地肌に貼る毛の面の一部は髪を隠した画像にも残る。',
'候補6は依頼26と同じ依頼12ファイルを使用。服・骨・揺れは後工程のため土台に未収録。見本の骨名、位置、補助骨候補、VRM揺れ設定と球のローカル位置、画像サイズ、輪郭線と影の設定は計測JSONに記録した。配信中の揺れや見た目は未確認。',
'撮影は背景と照明条件をそろえた平光。色材質は取り込み後の色で表示し、MToonの見え方は再現していない。候補6はAポーズ、見本はTポーズのまま。',
]
data={'モデル':models,'計測の範囲と注意':limits}
with (out/'計測.json').open('w') as handle:
    json.dump(data,handle,ensure_ascii=False,indent=2)
intro=[
'候補6の首幅は頭高の約21%。見本Aは約31%、Twistは約33%だった。候補6は正面の幅だけでなく、横から見た厚みの比も小さい。',
'見本2体の顔と胴は別メッシュ。Faceの肌とBodyの肌が0.1mm未満まで近づくあご近くの頂点はAが13、Twistが37。候補6は顔と胴が同じメッシュで、平光でも首の筒に色の帯が見える。',
'服の裏側へ線を飛ばすと、見本2体とも上着の一部で肌に当たった。服の下に肌が残っている場所がある。',
]
captions=[
'同じ角度で3体を比較。ポーズは各ファイルのまま。',
'髪の大部分を隠して、横からあごと首の線を確認。',
'面の線を表示。目と口のまわりの面の細かさを比較。',
'頭の大きさを基準に首を比較。',
'首の境界、顔、服、骨と揺れの計測。最下段に首と頭の骨の重み。',
'角度とは単位が異なるため、共通で測れた無次元の比3項目を最大差で並べた。',
]
doc='<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>VRoid見本と候補6の中身</title><style>body{margin:0;background:#edf2f6;color:#162a40;font:17px/1.7 system-ui,sans-serif}main{max-width:980px;padding:28px;margin:auto}figure{margin:32px 0}img{display:block;width:100%;height:auto}figcaption{margin:8px 0}a{color:#145769}</style><main><h1>VRoid見本と候補6の中身</h1>'
doc+=''.join(f'<p>{html.escape(s)}</p>' for s in intro)
for path,caption in zip(files,captions):
    doc+=f'<figure><figcaption>{html.escape(caption)}</figcaption><a href="{path.name}"><img src="{path.name}" alt="{path.stem}"></a></figure>'
doc+='<h2>測り方と未確認の項目</h2><ul>'+''.join(f'<li>{html.escape(s)}</li>' for s in limits)+'</ul><p><a href="計測.json">計測の全データ</a></p></main></html>'
with (out/'結果.html').open('w') as handle:
    handle.write(doc)

"""比較点、画像、数値の出所をまとめる。"""
import json, math
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from statistics import mean
from html import escape
o = Path('out/26_首まわりの切り分け')
refpath = Path('../vtuber-kouho6/out/03_全身の描き直し/全身_三面.png')
ref = Image.open(refpath).convert('RGBA')
fontpath = '/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc'
if not Path(fontpath).exists():
    fontpath = '/System/Library/Fonts/Supplemental/Arial Unicode.ttf'
font = ImageFont.truetype(fontpath,30)
bg = '#e9e8ea'
def load(stem):
    return Image.open(o/(stem+'.png')).convert('RGBA')
def board(name, cells, cols):
    height = 1072
    output = Image.new('RGB',(1024*cols,height*math.ceil(len(cells)/cols)),bg)
    draw = ImageDraw.Draw(output)
    for i,(label,im) in enumerate(cells):
        x,y=i%cols*1024,i//cols*height
        draw.text((x+20,y+6),label,font=font,fill='#202437')
        output.paste(im,(x,y+48),im if im.mode=='RGBA' else None)
    with (o/(name+'.jpg')).open('wb') as file:
        output.save(file,quality=91)
def report_image(name, lines):
    im = Image.new('RGB',(1500,70+55*len(lines)),'#faf8f5')
    draw = ImageDraw.Draw(im)
    for i,line in enumerate(lines):
        draw.text((35,28+55*i),line,font=font,fill='#202437')
    with (o/(name+'.jpg')).open('wb') as file:
        im.save(file,quality=94)

# 目視採点。頭高はアホ毛を除いた頭頂からあご。手本の頭頂には髪を含む。
anchors = {'正面':((328,190,47),(511,577,91),(212,48,432,270)),
           '真横':((716,189,48),(323,601,91),(681,48,857,270))}
ref_lines = {'正面':[[(310,187),(312,194),(308,201),(304,206),(304,217)],
                     [(347,183),(344,190),(344,197),(349,203),(352,207),(352,217)],
                     [(305,217),(320,218),(326,223)],[(333,221),(343,217),(351,217)]],
             '真横':[[(714,188),(721,189),(736,185),(742,193),(743,208)],
                     [(797,190),(800,199),(811,208)]]}
lines = {}
cells = []
for view,(a,b,crop) in anchors.items():
    x,y,top=a
    nx,ny,ntop=b
    factor=(ny-ntop)/(y-top)
    def convert(u,v):
        return (round(nx+(u-x)*factor),round(ny+(v-y)*factor))
    tile=ref.crop(crop)
    tile=tile.resize(tuple(round(n*factor) for n in tile.size),Image.Resampling.LANCZOS)
    target=Image.new('RGBA',(1024,1024),bg)
    target.paste(tile,convert(*crop[:2]))
    current=load('E2_髪なし_'+view)
    mixed=target.copy()
    layer=current.copy()
    layer.putalpha(layer.getchannel('A').point(lambda v:v//2))
    mixed.alpha_composite(layer)
    contour=Image.new('RGB',(1024,1024),bg)
    alpha=current.getchannel('A').point(lambda v:255 if v>=128 else 0)
    edge=alpha.filter(ImageFilter.MaxFilter(5))
    edge.paste(0,mask=alpha.filter(ImageFilter.MinFilter(3)))
    contour.paste('#185ad4',mask=edge)
    draw=ImageDraw.Draw(contour)
    for line in ref_lines[view]:
        draw.line([convert(*p) for p in line],fill='#ca3545',width=4)
    lines[view]=[(f'{view} 手本｜頭高合わせ',target),(f'{view} 半透明｜髪なし',mixed),
                 (f'{view} 輪郭｜赤 手本の見える線・青 現状',contour)]
views=('正面','真横','斜め45度','見上げ')
for mode in ('E2','影なし'):
    for view in views:
        refcell=lines[view][0] if view in lines else (f'{view} 手本なし',Image.new('RGB',(1024,1024),bg))
        cells.extend([refcell,*[(f'{view} {mode} {hair}',load(f'{mode}_{hair}_{view}')) for hair in ('髪あり','髪なし')]])
board('01_胸から上_手本と並べ',cells,3)
board('02_輪郭の重ね_正面と真横',[c for pair in lines.values() for c in pair[1:]],2)
close=('正面','真横','斜め後ろ','見上げ')
board('04_つなぎ目の寄り',[(f'{v} {m} 髪なし',load(f'寄り_{m}_{v}')) for m in ('E2','影なし') for v in close],4)
board('05_面の向きの色分け',[(f'{v} 法線 RGB＝XYZ',load('法線_'+v)) for v in close],2)

section=json.loads((o/'断面素材.json').read_text())
def limits(z):
    return section[str(z)]
def span(z,axis):
    a,b=limits(z)
    return b[axis]-a[axis]
def center(z):
    a,b=limits(z)
    return (a[1]+b[1])/2
def angle(dx,dz):
    return math.degrees(math.atan2(dx,dz))
source = json.loads(next(Path('out').glob('12*/計測.json')).read_text())
chin = source['保存後実測点mm']['あご']
head = (source['保存後実測点mm']['頭頂'][2]-chin[2])/1000
chin_y = chin[1]/1000
shoulders = source['肩先代理点mm']
shoulder_width = (shoulders[1][0]-shoulders[0][0])/1000
side=load('E2_髪なし_真横')
front=load('E2_髪なし_正面')
def width(im,y):
    return im.getchannel('A').crop((0,y,1024,y+1)).getbbox()
def widest(im,a,b):
    return max(width(im,y)[2]-width(im,y)[0] for y in range(a,b))
front_width=widest(front,91,510)*.56/1024
side_width=widest(side,91,550)*.56/1024
now_neck=limits(1445)[0][1]
metrics={
'首幅÷頭幅（耳含む）':(span(1445,0)/front_width,None),
'首奥行き÷頭奥行き':(span(1445,1)/side_width,None),
'あご先から付け根までの縦距離÷頭高':((chin[2]/1000-1.427)/head,None),
'あご先から首前までの後退÷頭高':((now_neck-chin_y)/head,(742-716)/(189-48)),
'首の傾き（鉛直から・側面断面中心・度）':(angle(center(1454)-center(1441),.013),None),
'首付け根幅÷肩幅（肩候補点）':(span(1427,0)/shoulder_width,None),
'あご裏の輪郭角（水平から・度）':(angle(601-594,423-323),angle(189-185,736-716)),
'首幅÷頭高（参考・正面）':(span(1445,0)/head,(349-308)/(190-47)),
}
def window(im,x,y,r=4):
    pixels=[p for p in im.crop((x-r,y-r,x+r+1,y+r+1)).getdata() if p[3]==255]
    return [mean(p[i] for p in pixels) for i in range(3)]
def linear(v):
    v=v/255
    return v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4
def normal(rgb):
    return [2*linear(v)-1 for v in rgb]
def fold(a,b):
    return math.degrees(math.acos(max(-1,min(1,sum(x*y for x,y in zip(a,b))/(math.hypot(*a)*math.hypot(*b))))))
seams={}
for z in (1457.309,1438):
    p=round(512+(1.413-z/1000)*1024/.255)
    seams[str(z)]={}
    for v in close[:3]:
        color=load('寄り_E2_'+v)
        normals=load('法線_'+v)
        a,b=[window(color,512,p+d) for d in (-10,10)]
        na,nb=[normal(window(normals,512,p+d)) for d in (-10,10)]
        seams[str(z)][v]={'上下RGB':[a,b],'RGB距離':math.dist(a,b),'幾何法線差度':fold(na,nb),'中心XY':[512,p]}
ranking=sorted([(k,100*(a/b-1)) for k,(a,b) in metrics.items() if b is not None and '度' not in k],key=lambda kv:-abs(kv[1]))
def fmt(v):
    return '未確認' if v is None else f'{v:.3f}'
report_image('03_線の比の表',['現状 ／ 手本　　角度以外は比']+
             [f'{k}　{fmt(a)} ／ {fmt(b)}' for k,(a,b) in metrics.items()]+
             ['髪・襟で隠れる手本の輪郭は未確認。頭高には手本側の髪の厚みを含む。'])
report_image('06_ずれの大きい順',['手本との差（読めた比のみ、頭高で正規化）']+
             [f'{k}　{v:+.1f}%' for k,v in ranking]+
             [f'横のあご裏の輪郭角　{metrics["あご裏の輪郭角（水平から・度）"][0]:.1f}° ／ {metrics["あご裏の輪郭角（水平から・度）"][1]:.1f}°',
              '候補　あご裏から首前への曲線、首の帯の材質境界、首の根元の面と鎖骨'])
seam_side = [band['真横'] for band in seams.values()]
notes=[
f'横の境界では上下RGB差が {seam_side[0]["RGB距離"]:.1f}／{seam_side[1]["RGB距離"]:.1f}、代表面の角度差が {seam_side[0]["幾何法線差度"]:.1f}°／{seam_side[1]["幾何法線差度"]:.1f}°（頭側／胴側）。',
'依頼12でF06を結合した服なし原形をメモリ上に複製。全形状キー0。Blenderバックグラウンドのみ、0円。',
'頭高で拡大し正面・横をあごで位置合わせ。手本はアホ毛を除く髪の頂点、現状は頭皮の頂点。手本の髪と襟の裏は未確認。赤線は露出部分の目視トレースで、横の後端の赤線は髪の縁。',
'首中央に上下が水平な色の帯が残る。斜め後ろでも帯が読める。横の法線色ではあご裏から首前が内側へ巻き込み、根元で外側へ広がる。',
'画像で境界を横切る明瞭な穴は確認できなかった。全周の内部・鎖骨位置と手本の裸のうなじは未確認。',
'首の傾きは断面中心間の角度。あご裏は画面上の2点間の角度。面の折れは個々の面の最大角度ではなく、上下9×9px窓の代表法線差。'
]
data={'資料':str(refpath.resolve()),'採点_手本と現状_頭頂あご':anchors,'手本の観測線':ref_lines,
      '現状と手本':metrics,'手本との差%':ranking,'境界の窓計測':seams,'説明':notes}
with (o/'計測.json').open('w') as file:
    json.dump(data,file,ensure_ascii=False,indent=2)
with (o/'結果.html').open('w') as file:
    file.write('<!doctype html><html lang="ja"><meta charset="utf-8"><title>首まわりの切り分け</title>'
               '<style>body{max-width:1200px;margin:40px auto;padding:0 20px;font:18px/1.65 system-ui;background:#faf8f5;color:#202437}img{width:100%;height:auto}figure{margin:32px 0}</style><h1>首まわりの切り分け</h1>'+
               ''.join(f'<p>{escape(n)}</p>' for n in notes)+
               '<p><a href="計測.json">計測値と採点座標</a></p>'+
               ''.join(f'<figure><figcaption>{escape(p.stem)}</figcaption><a href="{p.name}"><img src="{p.name}" alt="{p.stem}"></a></figure>' for p in sorted(o.glob('0*.jpg'))))

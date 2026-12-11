"""Compose the full-resolution inspection sheets and the review page."""
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

root=Path(__file__).resolve().parents[1]
out=next(root.glob("out/44_*"))
source=out/"試行3"
font_path="/System/Library/Fonts/Supplemental/Arial Unicode.ttf"
font=ImageFont.truetype(font_path,35)
paths={}
def load(name):
    with Image.open(source/"素材"/f"{name}.png") as tile:
        return tile.convert("RGB")
def sheet(name,rows):
    canvas=Image.new("RGB",(1000*max(map(len,rows)),1056*len(rows)),"#eee")
    draw=ImageDraw.Draw(canvas)
    for y,row in enumerate(rows):
        for x,(label,im) in enumerate(row):
            draw.text((1000*x+20,1056*y+7),label,font=font,fill="#222")
            canvas.paste(im,(1000*x,1056*y+56))
    path=out/f"{name}.jpg"
    canvas.save(path,quality=86)
    paths[name[:2]]=path
def row(prefix,names):
    return [(label,load(f"{prefix}{i}")) for i,label in enumerate(names)]

views=["正面","後ろ","左","右","左斜め","右斜め","見上げ","真上"]
lights=["標準光","別スタジオ光"]
sheet("01_口の寄り_前とアと今",[
    [(f"{lights[l]}　{view}　{label}",load(f"mouth{l}{j}_{i}")) for j,label in enumerate(["前","ア","今回"])]
    for l in range(2) for i,view in enumerate([views[i] for i in (0,4,5,6)])])
sheet("02_髪_42と43と今",[
    [(f"{lights[l]}　{view}　{label}",load(f"hair{l}{j}_{i}")) for j,label in enumerate(["42","43","今回"])]
    for l in range(2) for i,view in enumerate(views)])
sheet("03_奥の板_外した場所",[
    row("removed",["正面　赤は見えなかった面","後ろ　除外0面","見上げ　赤は見えなかった面"]),
    [(label+"　帽子なし",load(f"close{i}")) for i,label in zip((0,1,3),("正面","斜め","見上げ"))],
    row("cap",["正面　帽子あり","斜め　帽子あり","見上げ　帽子あり"])])
sheet("04_胸から上",[
    row("chest",views)[:4],row("chest",views)[4:]])
sheet("05_顔の寄り",[row("close",["正面","斜め"]),[(label,load(f"close{i}")) for i,label in [(2,"真横"),(3,"見上げ")]]])
sheet("06_髪だけ",[row("only",["正面","後ろ"]),[(label,load(f"only{i}")) for i,label in [(2,"真横"),(3,"見上げ")]]])
reference=Image.open(next(root.glob("out/32*/03_頭*.png"))).convert("RGB")
sheet("07_手本の絵と並べ",[
    [(f"手本　{label}",ImageOps.pad(reference.crop((485*i,0,485*(i+1),565)),(1000,1000),color="white")),
     (f"今回　{label}",load(name))]
    for i,label,name in [(0,"正面","close0"),(2,"真横","close2"),(1,"後ろ","refback0")]])
sheet("08_全身",[row("full",["正面","真横"])])

data=json.loads((source/"計測.json").read_text())
data["後頭の暗い筋_500px後ろ画像の視線_画素xy_奥行mm_法線Y_境界付き面"]=json.loads((source/"後頭の視線.json").read_text())
data["前髪の目への重なり_正面目視"]={
    "手本":"瞳の高さでは左右とも瞳にかからない。内側上端は髪と接する。",
    "今回":"目のくぼみの内側上端に髪がかかる。瞳が無いため、手本と共通の瞳面積比は測れない。"
}
(out/"計測.json").write_text(json.dumps(data,ensure_ascii=False,indent=2))
table=Image.new("RGB",(1800,1000),"#f4f4f4")
draw=ImageDraw.Draw(table)
lines=[
    "口と髪の計測",
    "口の左右差　中央値 / 最大（mm）",
    "前 0.353 / 3.537　　ア 0.133 / 2.227　　今回 0.133 / 2.460",
    "口角　709頂点を調整　最大0.295 mm",
    "元の面との向きの差が90度を超えた面　3 → 1",
    "髪　倍率1.03　前へ2 mm　変形の半径40 mm",
    "最大めり込み　12.086 → 9.360 → 2.724 mm",
    "3 mm超の頂点　34 → 5 → 0",
    "隣り合う頂点の変位差が2 mm超の辺　依頼43の47 → 今回55",
    "隣り合う頂点の変位差の最大　10.086 → 5.264 mm",
    "髪　10,988頂点　21,349面　境界842辺",
    "128方向・各面4点で未検出1,738面　除外0面",
    "高さ1,335 mm以下の素体　座標差0 mm",
]
for i,line in enumerate(lines):
    draw.text((40,32+i*67),line,font=font,fill="#222")
table.save(out/"09_数字の表.jpg",quality=94)
paths["09"]=out/"09_数字の表.jpg"
notes={
    "04":"依頼42の髪を3%大きくして前へ2 mm移動し、頭に入った部分の周りも一緒に動かしました。",
    "07":"手本は元の色つき画像です。正面では両方とも前髪が目の内側近くに来ます。試作には瞳がなく、同じ割合での比較は未測定です。",
    "01":"口の中央の山と下唇のふくらみは見えます。画面左の口角には小さな暗い段が残ります。",
    "02":"一番大きな頂点間の変位差は半分近くまで下がりました。2 mmを超える辺は47から55に増えました。",
    "03":"赤は128方向で見つからなかった面です。毛束を保てる条件で板と判断できた面は0です。帽子は比較用で、Blendでは非表示です。",
    "06":"見上げでは髪の奥に平らな面が残ります。後ろの暗い筋では、調べた視線はすべて髪の面に当たりました。深い段やみぞが候補です。",
}
sections=[]
for key in ["04","07","01","02","03","05","06","08","09"]:
    path=paths[key]
    title=path.stem[3:].replace("_"," ")
    sections.append(f'<section><h2>{title}</h2><p>{notes.get(key,"")}</p><a href="{path.name}"><img src="{path.name}" alt="{title}" loading="lazy"></a></section>')
(out/"結果.html").write_text('<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>候補6　口角と髪の比較</title><style>body{font-family:system-ui,sans-serif;max-width:1400px;margin:auto;padding:24px;color:#222;background:#fafafa}img{width:100%;height:auto}section{margin-bottom:40px}</style><h1>候補6　口角と髪の比較</h1>'+"".join(sections)+"</html>")

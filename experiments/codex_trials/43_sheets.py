"""Compose the inspection contact sheets without resampling the Blender tiles."""
import html
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps

root=Path(__file__).resolve().parents[1]
out=root/"out/43_顔の左右と髪候補1"
font_path="/System/Library/Fonts/Supplemental/Arial Unicode.ttf"
font=ImageFont.truetype(font_path,35)
labels="前アイウエ"

def load(name):
    return Image.open(out/"素材"/f"{name}.png").convert("RGB")

def sheet(filename,rows):
    canvas=Image.new("RGB",(1000*max(map(len,rows)),1056*len(rows)), "#eee")
    draw=ImageDraw.Draw(canvas)
    for y,row in enumerate(rows):
        for x,(label,img) in enumerate(row):
            draw.text((x*1000+20,y*1056+7),label,fill="#222",font=font)
            canvas.paste(img,(x*1000,y*1056+56))
    canvas.save(out/filename,quality=88)

def row(prefix, names):
    return [(label,load(f"{prefix}{i}")) for i,label in enumerate(names)]

sheet("01_顔の左右のずれ_前.jpg",[[("赤が濃いほど差が大きい（丸めて1mm刻み）",load("heat"))]])
sheet("02_顔_前とアイウエ.jpg",[
    [(f"{label}  {view}",load(f"face{label}{i}")) for label in labels]
    for i,view in enumerate(("正面","見上げ","見下ろし","左斜め","右斜め"))]+[
    [(f"{label}  胸上{view}",load(f"chest{label}{i}")) for label in labels]
    for i,view in enumerate(("正面","真横"))])
sheet("03_口の寄り.jpg", [[(l,load("mouth"+l)) for l in labels]])
def overlay(img):
    gray=ImageOps.grayscale(img)
    return Image.merge("RGB",(gray,ImageOps.mirror(gray),ImageOps.mirror(gray)))
sheet("04_左右反転の重ね.jpg", [[(l,overlay(load(f"face{l}0"))) for l in labels]])
sheet("05_髪候補1_胸から上.jpg",[
    row("wig",("正面","後ろ","左","右")),
    [(l,load(f"wig{i}")) for i,l in enumerate(("左斜め","右斜め","見上げ","真上"),4)]])
sheet("06_髪候補1_顔の寄り.jpg",[
    row("wigclose",("正面","斜め","真横","見上げ")),
    row("wigonly",("髪だけ 正面","髪だけ 後ろ","髪だけ 真横","髪だけ 見上げ"))])
reference=Image.open(next(root.glob("out/32*/03_頭*.png"))).convert("RGB")
def sample(i):
    tile=reference.crop((485*i,0,485*(i+1),565))
    return ImageOps.pad(tile,(1000,1000),color="white")
sheet("07_手本の絵と並べ.jpg",[
    [(f"手本 {view}",sample(i)),(f"試作 {view}",load(f"wigclose{j}") if j!=4 else load("wig1"))]
    for i,j,view in [(0,0,"正面"),(2,2,"真横"),(1,4,"後ろ")]])
sheet("08_全身.jpg",[row("full",("正面","真横"))])
data=json.loads((out/"計測.json").read_text())
face=data["顔"]
hair=data["髪"]
# Manually picked points in the 300 px inspection tiles, left to right
# on screen. The central upper-lip peak is the middle cusp of the line.
landmarks={
    "前": ((96,153),(211,155),(153,150),(150,149)),
    "ア": ((102,154),(208,156),(153,151),(150,150)),
    "イ": ((94,151),(208,151),(151,151),(151,151)),
    "ウ": ((97,155),(209,157),(153,150),(150,149)),
    "エ": ((103,154),(208,155),(153,151),(150,150)),
}
mm_per_px=103/300
data["口の目視点_概算"]={
    "方法":"300pxに縮めた正面画像の手動点。左右は画面基準。原点はコマ中心、上を正。数pxの読取誤差あり。",
    "比較":{label:{
        "口角高さ差_絶対mm":round(abs(left[1]-right[1])*mm_per_px,1),
        "口角の中点x_mm":round(((left[0]+right[0])/2-150)*mm_per_px,1),
        "上唇の中央の山xz_mm":[round((peak[0]-150)*mm_per_px,1),round((150-peak[1])*mm_per_px,1)],
    } for label,(left,right,_,peak) in landmarks.items()},
}
(out/"計測.json").write_text(json.dumps(data,ensure_ascii=False,indent=2))

table=Image.new("RGB",(1880,1510),"white")
draw=ImageDraw.Draw(table)
lines=["顔の左右差  中央値 / 最大（mm）","部位        前                     ア                     イ                     ウ                     エ"]
for region in face["前"]["面距離_標本数_中央値mm_最大mm"]:
    lines.append(f"{region:8} "+"      ".join(f"{face[l]['面距離_標本数_中央値mm_最大mm'][region][1]:.3f} / {face[l]['面距離_標本数_中央値mm_最大mm'][region][2]:.3f}" for l in labels))
lines+=["","口角と山（画像からの概算）",
        "前／ア／イ／ウ／エの順  "+str([v["口角高さ差_絶対mm"] for v in data["口の目視点_概算"]["比較"].values()])+" mm",
        "","髪候補1", *[f"{key}  {value}" for key,value in hair.items()]]
small=ImageFont.truetype(font_path,29)
for i,line in enumerate(lines): draw.text((35,24+51*i),line,font=small,fill="#222")
table.save(out/"09_数字の表.jpg",quality=92)
order=["03","05","06","07","08","02","04","01","09"]
notes={
    "03":"前・ア（平均）・イ（キャラの右を基準）・ウ（左を基準）・エ（口だけ平均）。口の線と鼻の中央を見比べられます。",
    "05":"髪候補1をアの顔に載せました。髪が頭の中に入った所を外へ動かしています。奥の板は面を特定できず保留です。",
    "04":"赤と水色は元の絵と左右反転した絵の重なりの差です。光の当たり方でも色が出ます。",
    "09":"体・首の確認は高さ1,335 mm以下の頂点です。口角と唇の山は正面画像で概算しました。目への重なり、暗い所の原因、頭皮の帽子は未確認または未実施です。",
}
body=[]
for prefix in order:
    path=next(out.glob(f"{prefix}_*.jpg"))
    title={"03":"口の寄り 前とアイウエ","05":"髪を載せた絵"}.get(prefix,path.stem[3:].replace("_"," "))
    body.append(f'<section><h2>{title}</h2><p>{notes.get(prefix,"")}</p><a href="{path.name}"><img src="{path.name}" alt="{html.escape(title)}"></a></section>')
(out/"結果.html").write_text('<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>顔と髪の比較</title><style>body{font-family:system-ui,sans-serif;margin:auto;max-width:1400px;padding:24px;background:#faf9f6;color:#222}img{width:100%;height:auto}section{margin-bottom:40px}</style>'+"".join(body)+"</html>",encoding="utf-8")

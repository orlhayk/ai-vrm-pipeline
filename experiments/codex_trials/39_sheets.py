"""Compose review sheets from the 1000 px Blender frames."""
import json
from html import escape
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageChops

root = Path(__file__).resolve().parents[1]
out = root / "out/39_髪を素体に載せる"
font_path = "/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc"
font = ImageFont.truetype(font_path, 31)
views = ("正面","後ろ","左","右","斜め45度","見上げ","真上")
names = []
def save(img, name):
    img.save(out/name, quality=92)
    names.append(name)

def grid(name, modes, views):
    sheet = Image.new("RGB", (2000,1045*len(modes)*len(views)), "#e8e8e8")
    draw = ImageDraw.Draw(sheet)
    for row,(mode,view) in enumerate((m,v) for v in views for m in modes):
        for col,i in enumerate((1,4)):
            img = Image.open(out/"frames"/str(i)/mode/f"{view}.png").convert("RGBA")
            x,y = col*1000,row*1045
            sheet.paste(img,(x,y+45),img)
            draw.text((x+18,y+4),f"候補{i}　{view}　{mode}",font=font,fill="#222")
    save(sheet,name)

grid("01_候補1と4_胸から上7方向_帽子なし.jpg", ["なし"], views)
grid("02_候補1と4_胸から上7方向_帽子あり.jpg", ["あり"], views)
grid("03_全身.jpg", ["全身"], ("正面","真横"))

def crop_mask(mask):
    return mask.crop(mask.getbbox())

def outline(mask):
    return ImageChops.subtract(mask.filter(ImageFilter.MaxFilter(5)),mask.filter(ImageFilter.MinFilter(5)))

reference = root/"out/32_候補1の素体の絵/tripo_入力"
sheet = Image.new("RGB",(2000,2280),"#fafafa")
draw = ImageDraw.Draw(sheet)
draw.text((20,8),"赤＝手本　青＝今回の頭と髪　頭頂をそろえた輪郭比較",font=font,fill="#222")
for row,view in enumerate(("正面","右","後ろ")):
    ref = Image.open(reference/f"頭_髪あり_{view}.png").convert("RGB")
    ref = crop_mask(ImageChops.difference(ref,Image.new("RGB",ref.size,"white")).convert("L").point(lambda p:255 if p>20 else 0))
    for col,i in enumerate((1,4)):
        img = Image.open(out/"frames"/str(i)/"頭と髪"/f"{view}.png")
        mask = crop_mask(img.getchannel("A").point(lambda p:255 if p>128 else 0))
        x,y = col*1000,row*740+50
        draw.text((x+24,y),f"候補{i}　{view}",font=font,fill="#222")
        for part,color in ((ref,"#bf3443"),(mask,"#255fc5")):
            height = min(640,*(850*m.height//m.width for m in (ref,mask)))
            width = round(part.width*height/part.height)
            resized = part.resize((width,height),Image.Resampling.NEAREST)
            edges = outline(resized)
            sheet.paste(color,(x+(1000-width)//2,y+60),edges)
save(sheet,"04_手本の絵との重ね.jpg")
grid("05_髪だけ7方向.jpg", ["髪だけ"], views)
grid("06_生えぎわとえり足の寄り.jpg", ["寄りなし","寄りあり"], ("生えぎわ","もみあげ","耳","えり足","分け目"))
grid("07_面の線.jpg", ["線"], ("正面","右","後ろ"))

data = json.loads((out/"計測.json").read_text())
rows = [
    ("頂点","頂点"),("面","面"),("島","島"),("肌として外した面の候補","肌候補として除いた面"),
    ("裏面として外した面","裏面として除いた面"),("切り口の辺","境界辺"),
    ("めり込み 前 → 後（mm）","めり込み_mm_前後"),("浮き最大（mm）","浮き最大_mm"),
    ("移動 最大 / 中央値（mm）","頂点移動_mm_最大中央値"),("髪幅 ÷ 頭幅","横幅比"),
    ("えり足（あご基準から下へ mm）","えり足_mm"),("前髪と目の重なり比","前髪の目への重なり比"),
    ("アホ毛の印と他の髪の間（mm）","アホ毛グループ最近傍_mm"),("素体の最大ずれ（mm）","素体最大ずれ_mm"),
]
def display(value):
    if value is None:
        return "未確認"
    if isinstance(value,list):
        return " / ".join(map(display,value))
    return f"{value:.2f}" if isinstance(value,float) else str(value)

sheet = Image.new("RGB",(1450,80+len(rows)*57),"white")
draw = ImageDraw.Draw(sheet)
draw.text((730,16),"候補1",font=font,fill="#222")
draw.text((1060,16),"候補4",font=font,fill="#222")
for j,(label,key) in enumerate(rows):
    y=66+j*57
    if j%2==0:
        draw.rectangle((0,y,1450,y+56),fill="#efefef")
    for x,value in ((25,label),(730,display(data["1"][key])),(1060,display(data["4"][key]))):
        draw.text((x,y+8),value,font=font,fill="#222")
save(sheet,"08_数字の表.jpg")

html = """<!doctype html><html lang="ja"><meta charset="utf-8">
<title>候補1と候補4の並べ</title><style>
body{font:17px system-ui,sans-serif;max-width:1080px;margin:40px auto;padding:0 20px;color:#222}
img{width:100%;height:auto} details{margin:18px 0} summary{cursor:pointer}
</style><h1>候補1と候補4の並べ</h1>
<p>左が候補1、右が候補4です。素体に髪を載せ、頭のすき間をおおう薄い帽子を付けた場合と比べます。</p>
<p>髪の切り口は試作です。目元や首の周りは髪だけの絵でも確認できます。</p>"""
for j,name in enumerate(names):
    html += f'<details{" open" if j==0 else ""}><summary>{escape(name[:-4])}</summary><a href="{escape(name)}"><img loading="lazy" src="{escape(name)}" alt="{escape(name[:-4])}"></a></details>'
(out/"結果.html").write_text(html)

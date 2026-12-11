"""Build the review sheets and HTML from completed local renders."""
import html
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

out = Path("out/42_髪を作り直す道_CとB")
views = ("正面", "後ろ", "左", "右", "斜め45度", "見上げ", "真上")
close = ("正面", "斜め45度", "左", "見上げ")
font = ImageFont.truetype("/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc", 23)
small = ImageFont.truetype("/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc", 18)


def sheet(title, columns, rows, filename, width=270):
    height = width + 31
    canvas = Image.new("RGB", (len(columns)*width, 74 + height*len(rows)), "#f3f4f5")
    draw = ImageDraw.Draw(canvas)
    draw.text((16,10), title, font=font, fill="#1d2731")
    for x, label in enumerate(columns):
        draw.text((x*width+12,46), label, font=small, fill="#1d2731")
    for y, (label, files) in enumerate(rows):
        top = 74 + height*y
        draw.text((12,top+3), str(label), font=small, fill="#1d2731")
        for x, file in enumerate(files):
            picture = Image.open(file).convert("RGBA")
            picture.thumbnail((width,width), Image.Resampling.LANCZOS)
            canvas.paste(picture, (x*width,top+29), picture)
    with (out / filename).open("xb") as stream:
        canvas.save(stream,"JPEG",quality=92)

def rows(kind, keys, angles):
    return [(key, [out/kind/str(key)/f"{angle}.png" for angle in angles]) for key in keys]

metrics = json.loads((out/"形状計測.json").read_text())
names = [int(key) for key in metrics]
outputs = [
    ("素体に載せた髪", "03_C_素体に載せた絵.jpg", views, rows("装着",names,views)),
    ("髪だけの形", "02_C_4候補_灰色7方向.jpg", views, rows("灰色",names,views)),
    ("今の髪と顔のまわりを比較", "04_C_顔の寄り_今の髪と並べ.jpg", close, rows("顔",["今の髪",*names],close)),
    ("赤は素体の内側と判定した面", "07_C_めり込み.jpg", close, rows("めり込み",names,close)),
]
trimmed = [n for n in names if (out/"内側面除外"/str(n)).is_dir()]
if trimmed:
    outputs.append(("素体の内側と判定した面を外した版", "08_C_内側面除外.jpg", close, rows("内側面除外",trimmed,close)))
for title, filename, columns, entries in outputs:
    sheet(title, columns, entries, filename)

table_keys = ("頂点","面","四角面","連結部品","境界辺","内側判定の面","最大めり込み概算_mm")
columns = ("候補","頂点","面","四角面","連結部品","境界辺","内側面","内側の最大 mm")
canvas = Image.new("RGB", (1120,256), "#f3f4f5")
draw = ImageDraw.Draw(canvas)
for row, values in enumerate([columns,*[(n,*[metrics[str(n)][k] for k in table_keys]) for n in names]]):
    for col, value in enumerate(values):
        draw.text((14+col*140, 18+row*45),str(value),font=small,fill="#1d2731")
with (out/"06_数字の表.jpg").open("xb") as stream:
    canvas.save(stream,"JPEG",quality=95)

observations = out/"目視.txt"
notes = observations.read_text().strip() if observations.exists() else "前髪の裏側・空洞・板や箱の目視判定は未確認。"
data = dict(C=metrics, B={"見積もり":40,"消費":0,"停止":"分割後も非公開のままか確認できなかった"}, 残高={"前":21875,"後":21775,"消費":100,"新しい枠の累計":100,"枠":3000}, 目視=notes)
with (out/"計測.json").open("x") as stream:
    json.dump(data,stream,indent=2,ensure_ascii=False)
sections = [(o[0],o[1]) for o in outputs]+[("四方向の入力絵","01_髪だけの絵_4方向.jpg"),("数字の表","06_数字の表.jpg")]
body = "".join(f'<section><h2>{title}</h2><a href="{file}"><img src="{file}" alt="{title}"></a></section>' for title,file in sections)
with (out/"結果.html").open("x") as stream:
    stream.write(f"""<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>髪を作り直す試作</title>
<style>body{{font:17px/1.65 system-ui,sans-serif;max-width:1200px;margin:24px auto;padding:0 16px;color:#182330}}img{{width:100%;height:auto}}h2{{margin:1.1em 0 .4em}}</style>
<h1>髪を作り直す試作</h1>
<p>髪だけの絵から4候補を作り、同じ素体に載せました。今の髪と見比べられます。</p>
<p>残高 21,875 → 21,775。消費100、新しい枠の累計100／3,000。パーツ分割は見積もり40で、分割後も非公開か確認できず、実行を止めました。</p>
{body}<h2>見えたこと</h2><p>{html.escape(notes).replace(chr(10),"<br>")}</p>
<p>赤は素体の表面より内側と推定した髪の面です。最も近い面の向きで計算した概算です。</p>
<p><a href="tripo/C_確定直前.png">非公開の設定と生成前残高</a>　<a href="tripo/C_生成後残高.png">生成後残高</a>　<a href="tripo/B_分割画面.png">分割の見積もり</a></p></html>""")

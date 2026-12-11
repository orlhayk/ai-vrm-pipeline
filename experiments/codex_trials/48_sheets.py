from pathlib import Path
import json
from PIL import Image, ImageDraw, ImageFont, ImageOps

out = Path("out/48_スカート_粘土4候補")
font_path = "/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc"
font = ImageFont.truetype(font_path, 23)
views = ["正面", "後ろ", "左", "右", "斜め45度", "見上げ"]

def tile(image, label, size):
    result = Image.new("RGB", (size, size + 37), "#eeeeee")
    image = ImageOps.contain(image.convert("RGBA"), (size, size), Image.Resampling.LANCZOS)
    result.paste(image, ((size-image.width)//2, 37+(size-image.height)//2), image)
    ImageDraw.Draw(result).text((12, 4), label, font=font, fill="#202020")
    return result

def sheet(rows, name, size=1000):
    canvas = Image.new("RGB", (size * len(rows[0]), (size + 37) * len(rows)), "white")
    for y, row in enumerate(rows):
        for x, (image, label) in enumerate(row):
            canvas.paste(tile(image, label, size), (x * size, y * (size + 37)))
    canvas.save(out / name, quality=91)

def render(group, i, view):
    return Image.open(out / "レンダー" / group / str(i) / f"{view}.png")

def row(group, view):
    return [(render(group, i, view), f"候補{i}  {view}") for i in range(1, 5)]

sheet([row("灰色", v) for v in views + ["真上"]], "02_4候補_灰色7方向.jpg")
sheet([row("装着", v) for v in views] + [row("寄り", v) for v in ("正面", "斜め45度")] + [row("全身", v) for v in ("正面", "左")],
      "03_素体に載せた絵_4候補.jpg")
sheet([row("干渉", v) for v in views], "04_突きぬけと浮き.jpg")
ref = Image.open(next(Path("out").glob("31*/候補1_三面図.png")))
rows = []
for view, x0, x1 in [("正面", 0, .41), ("後ろ", .585, 1)]:
    crop = ref.crop((round(x0 * ref.width), 0, round(x1 * ref.width), ref.height))
    rows.append([(crop, "設定画 " + view)] + row("全身", view))
sheet(rows, "05_設定画と並べ.jpg")
data = json.loads((out / "計測.json").read_text())
pleats = [(6, 6), (7, 8), (6, 6), (7, 7)]
for i, (front, back) in enumerate(pleats, 1):
    data[str(i)].update({"ひだ 正面／後ろ（目視）": f"{front}／{back}",
                         "設定画のひだ 正面／後ろ（下端目視）": "約7／約7",
                         "内側の中央隔壁（下・上から目視）": "あり"})
(out / "計測.json").write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n")
keys = [k for k, v in data["1"].items() if not isinstance(v, list)]
table = Image.new("RGB", (1120, 55 + 42 * len(keys)), "#f6f6f6")
draw = ImageDraw.Draw(table)
for col, i in enumerate(data):
    draw.text((508 + 145 * col, 10), f"候補{i}", font=font, fill="#202020")
for row_index, key in enumerate(keys):
    y = 52 + row_index * 42
    draw.text((15, y), key, font=font, fill="#202020")
    for col, i in enumerate(data):
        value = data[i][key]
        draw.text((508 + 145 * col, y), f"{value:.3f}" if isinstance(value, float) else str(value),
                  font=font, fill="#202020")
table.save(out / "06_数字の表.jpg", quality=94)

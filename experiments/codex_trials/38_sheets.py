"""Compose 1000 px cells and aligned silhouette overlays."""
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps

root = Path(__file__).resolve().parents[1]
out = root / "out/38_粘土_髪"
source = root / "out/32_候補1の素体の絵/tripo_入力"
views = ("正面", "後ろ", "左", "右", "斜め45度", "見上げ", "真上")
font = ImageFont.truetype("/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc", 32)

def save(img, name):
    with (out / name).open("xb") as stream:
        img.save(stream, "JPEG", quality=88)

def grid(folder, names, title):
    sheet = Image.new("RGB", (1000 * len(names), 4160), "#eeeeee")
    draw = ImageDraw.Draw(sheet)
    for row in range(4):
        for col, view in enumerate(names):
            x, y = col * 1000, row * 1040
            img = Image.open(out / folder / str(row + 1) / f"{view}.png").convert("RGBA")
            sheet.paste(img, (x, y + 40), img)
            draw.text((x + 10, y + 4), f"候補{row + 1}　{view}", font=font, fill="black")
    save(sheet, title)

def silhouette(img, source_image):
    if source_image:
        rgb = img.convert("RGB")
        mask = ImageOps.grayscale(ImageChops.difference(rgb, Image.new("RGB", rgb.size, "white")))
        mask = mask.point(lambda p: 255 if p > 12 else 0)
    else:
        mask = img.convert("RGBA").getchannel("A")
    return mask.crop(mask.getbbox())

def overlays():
    sheet = Image.new("RGB", (2800, 1860), "white")
    draw = ImageDraw.Draw(sheet)
    draw.text((20, 5), "橙＝入力　青＝モデル。高さと中心をそろえた輪郭比較", font=font, fill="black")
    for row, view in enumerate(("正面", "右", "後ろ")):
        original = silhouette(Image.open(source / f"頭_髪あり_{view}.png"), True)
        for col in range(4):
            index = col + 1
            model = silhouette(Image.open(out / "灰色" / str(index) / f"{view}.png"), False)
            height = min(535, *(580 * m.height // m.width for m in (original, model)))
            x, y = col * 700, row * 600 + 50
            draw.text((x + 20, y), f"候補{index}　{view}", font=font, fill="black")
            for mask, color in ((original, "#ed8b38"), (model, "#326aba")):
                width = round(mask.width * height / mask.height)
                mask = mask.resize((width, height)).point(lambda p: round(.55 * p))
                sheet.paste(color, (x + (700 - width) // 2, y + 38), mask)
    save(sheet, "02_入力の絵との重ね.jpg")

if __name__ == "__main__":
    grid("灰色", views, "01_髪4候補_灰色7方向.jpg")
    overlays()
    grid("装着", views + ("全身正面","全身真横"), "03_素体に載せた絵_4候補.jpg")
    grid("距離", ("正面","右","後ろ"), "04_めり込みと浮き.jpg")
    grid("境界", ("正面","右","後ろ"), "05_髪だけの絵と穴の場所.jpg")

    import json
    rows = json.loads((out/"計測.json").read_text())
    numbers=Image.new("RGB",(1750,560),"white")
    draw=ImageDraw.Draw(numbers)
    cols=(20,140,330,520,730,1000,1230,1480)
    titles=("候補","頂点／面","四角面率","部品／境界辺","顔ずれ 中央／最大","めり込み最大","浮き最大","頭幅比")
    for x,label in zip(cols,titles):
        draw.text((x,25),label,font=font,fill="#20324a")
    for i,d in rows.items():
        values=(i,f'{d["頂点"]}／{d["面"]}',f'{d["四角面割合"]:.0%}', f'{d["連結部品"]}／{d["境界辺"]}',
                "／".join(map(str,d["顔の最近傍距離_mm_中央値最大"] or [])),
                d["めり込み_mm_中央値最大"][-1] if d["めり込み_mm_中央値最大"] else "—",
                d["浮き_mm_中央値最大"][-1] if d["浮き_mm_中央値最大"] else "—",
                f'{d["横幅を頭幅で割った値"]:.2f}')
        y=43+int(i)*86
        draw.line((20,y+65,1730,y+65),fill="#ccd3da")
        for x,val in zip(cols,values):
            draw.text((x,y),str(val),font=font,fill="#20324a")
    draw.text((20,485),"距離の単位は mm。面数と四角面率は Blender に読み込んだ GLB の値。",font=font,fill="#20324a")
    save(numbers,"06_数字の表.jpg")

"""Assemble the gray render grids and normalized silhouette comparisons."""
import json
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out/33_粘土_体と頭"
SOURCE = ROOT / "out/32_候補1の素体の絵/tripo_入力"
VIEWS = ("正面", "後ろ", "左", "右", "斜め45度", "見上げ")
FONT = ImageFont.truetype("/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc", 30)


def save(image, filename):
    with (OUT / filename).open("xb") as stream:
        image.save(stream, "JPEG", quality=89)


def silhouette(image, background=False):
    if background:
        rgb = image.convert("RGB")
        delta = ImageChops.difference(rgb, Image.new("RGB", rgb.size, "white"))
        mask = ImageOps.grayscale(delta).point(lambda p: 255 if p > 12 else 0)
    else:
        mask = image.convert("RGBA").getchannel("A")
    return mask.crop(mask.getbbox())


def normalized(mask, target):
    width = round(mask.width * target / mask.height)
    return mask.resize((width, target), Image.Resampling.LANCZOS)


metrics = {}
overlay = Image.new("RGB", (2800, 2380), "white")
od = ImageDraw.Draw(overlay)
od.text((28, 12), "入力＝橙　灰色モデル＝青　高さと中心をそろえて比較", font=FONT, fill="black")
for group_index, group in enumerate(("体", "頭")):
    grid = Image.new("RGB", (6000, 4200), "#eeeeee")
    draw = ImageDraw.Draw(grid)
    for col, view in enumerate(VIEWS):
        draw.text((col * 1000 + 395, 8), view, font=FONT, fill="black")
    for row in range(4):
        name = f"{group}_{row + 1}"
        folder = OUT / "レンダー" / name
        if not (folder / "形状.json").exists():
            continue
        metrics[name] = json.loads((folder / "形状.json").read_text())
        for col, view in enumerate(VIEWS):
            path = folder / f"{view}.png"
            if not path.exists():
                continue
            img = Image.open(path).convert("RGBA")
            grid.paste(img, (col * 1000, 45 + row * 1030), img)
            draw.text((col * 1000 + 20, 52 + row * 1030), name, font=FONT, fill="black")
        for view_index, view in enumerate(("正面", "右")):
            path = folder / f"{view}.png"
            if not path.exists():
                continue
            x, y = row * 700, 58 + (group_index * 2 + view_index) * 580
            od.text((x + 15, y), f"{name} {view}", font=FONT, fill="black")
            masks = [
                silhouette(Image.open(SOURCE / f"{group}_{view}.png"), True),
                silhouette(Image.open(path)),
            ]
            h = min(510, *(round(660 * m.height / m.width) for m in masks))
            for mask, color in zip(masks, ("#ef9850", "#407dc5")):
                mask = normalized(mask, h).point(lambda p: round(p * 0.56))
                overlay.paste(color, (x + (700 - mask.width) // 2, y + 45), mask)
    save(grid, f"{group_index + 1:02d}_{group}4候補_灰色6方向.jpg")
save(overlay, "03_入力の絵との重ね.jpg")
with (OUT / "計測.json").open("x") as stream:
    json.dump(metrics, stream, ensure_ascii=False, indent=2)

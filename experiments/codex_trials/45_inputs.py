from pathlib import Path
from PIL import Image, ImageChops, ImageOps

output = Path("out/45_ブラウス_粘土4候補")
source = Image.open(output / "絵/生成元.png").convert("RGB")
views = []
for box in [(3, 3, 624, 624), (630, 3, 1251, 624), (3, 630, 624, 1251)]:
    tile = source.crop(box)
    red, green, blue = tile.split()
    minimum = ImageChops.darker(ImageChops.darker(red, green), blue)
    spread = ImageChops.subtract(ImageChops.lighter(red, green), minimum)
    mask = ImageChops.multiply(minimum.point(lambda x: 255 if x >= 237 else 0),
                               spread.point(lambda x: 255 if x <= 8 else 0))
    tile.paste("white", mask=mask)
    views.append(tile.crop(ImageChops.difference(tile, Image.new("RGB", tile.size, "white")).getbbox()))
views.append(ImageOps.mirror(views[-1]))
sheet = Image.new("RGB", (2048, 512), "white")
for i, (label, tile) in enumerate(zip(("前", "背面", "左", "右"), views)):
    scale = min(896 / tile.width, 360 / tile.height)
    tile = tile.resize(tuple(round(size * scale) for size in tile.size), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (1024, 1024), "white")
    canvas.paste(tile, ((1024 - tile.width) // 2, (1024 - tile.height) // 2))
    with (output / "絵" / f"{label}.png").open("xb") as file:
        canvas.save(file, "PNG")
    sheet.paste(canvas.resize((512, 512)), (i * 512, 0))
with (output / "01_ブラウスだけの絵_4方向.jpg").open("xb") as file:
    sheet.save(file, "JPEG", quality=94)

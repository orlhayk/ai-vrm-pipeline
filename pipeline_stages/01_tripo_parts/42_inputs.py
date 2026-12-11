"""Extract ortho views at a common scale and mirror the strict profile."""
from pathlib import Path
import sys
from PIL import Image, ImageChops, ImageOps

output = Path("out/42_髪を作り直す道_CとB")
source = Image.open(sys.argv[1]).convert("RGB")
tiles = []
for index in range(3):
    tile = source.crop((source.width * index // 3, 0, source.width * (index + 1) // 3, source.height))
    minimum = ImageChops.darker(ImageChops.darker(tile.getchannel("R"), tile.getchannel("G")), tile.getchannel("B"))
    maximum = ImageChops.lighter(ImageChops.lighter(tile.getchannel("R"), tile.getchannel("G")), tile.getchannel("B"))
    mask = ImageChops.multiply(minimum.point(lambda x: 255 if x >= 230 else 0),
                               ImageChops.subtract(maximum, minimum).point(lambda x: 255 if x <= 5 else 0))
    tile.paste("white", mask=mask)
    white = Image.new("RGB", tile.size, "white")
    tiles.append(tile.crop(ImageChops.difference(tile, white).getbbox()))
scale = 896 / max(max(tile.size) for tile in tiles)
tiles.append(ImageOps.mirror(tiles[2]))
sheet = Image.new("RGB", (2048, 512), "white")
for index, (label, tile) in enumerate(zip(("前", "背面", "左", "右"), tiles)):
    tile = tile.resize(tuple(round(n * scale) for n in tile.size), Image.Resampling.LANCZOS)
    frame = Image.new("RGB", (1024, 1024), "white")
    frame.paste(tile, ((1024 - tile.width) // 2, 64))
    with (output / "絵" / f"{label}.png").open("xb") as stream:
        frame.save(stream, "PNG")
    sheet.paste(frame.resize((512, 512), Image.Resampling.LANCZOS), (512 * index, 0))
with (output / "01_髪だけの絵_4方向.jpg").open("xb") as stream:
    sheet.save(stream, "JPEG", quality=94)

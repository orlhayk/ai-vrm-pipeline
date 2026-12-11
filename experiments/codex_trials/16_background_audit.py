"""Audit the white margin and alpha of the four Tripo inputs."""
from collections import Counter
import json
from pathlib import Path
from PIL import Image

root = Path("out/16_服の作り直し")
report = {}
for path in sorted((root / "入力の絵").glob("シャツ試着_*.png")):
    with Image.open(path) as source:
        width, height = source.size
        rgb = source.convert("RGB")
        pixels = rgb.load()
        white = (255, 255, 255)
        perimeter = Counter(pixels[x, y] for y in range(height) for x in range(width)
                            if x in (0, width-1) or y in (0, height-1))
        nonwhite = [(x,y) for y in range(height) for x in range(width) if pixels[x,y] != white]
        near_gray = sum(max(pixels[x,y]) - min(pixels[x,y]) <= 4 for x,y in nonwhite)
        report[path.name] = {
            "size": [width, height], "mode": source.mode,
            "nonopaque_pixels": sum(source.convert("RGBA").getchannel("A").histogram()[:255]),
            "corners": [pixels[x,y] for x,y in ((0,0),(width-1,0),(0,height-1),(width-1,height-1))],
            "perimeter_nonwhite": sum(perimeter.values()) - perimeter[white],
            "nonwhite_pixels": len(nonwhite), "near_gray_nonwhite_pixels": near_gray,
            "nonwhite_bbox": [min(x for x,y in nonwhite), min(y for x,y in nonwhite),
                              max(x for x,y in nonwhite), max(y for x,y in nonwhite)],
            "patch_common_colors": Counter(pixels[x,y] for x,y in nonwhite).most_common(5),
        }
with (root / "18_入力の背景計測.json").open("x") as stream:
    json.dump(report, stream, ensure_ascii=False, indent=2)

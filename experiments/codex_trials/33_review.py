"""Measure orthographic silhouettes and align detached heads in two projections."""
import json
import math
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFont, ImageOps

OUT = Path(__file__).resolve().parents[1] / "out/33_粘土_体と頭"
FONT_FILE = "/System/Library/Fonts/ヒラギノ角ゴシック W4.ttc"
FONT = ImageFont.truetype(FONT_FILE, 29)
SMALL = ImageFont.truetype(FONT_FILE, 23)
# Chin points read from the front orthographic views, in image pixels.
BODY_CHINS = (199, 202, 198, 201)
HEAD_CHINS = (843, 847, 842, 840)


def render(kind, index, direction):
    return Image.open(OUT / "レンダー" / f"{kind}_{index}" / f"{direction}.png").convert("RGBA")


def limits(mask, y):
    bounds = mask.crop((0, y, mask.width, y + 1)).getbbox()
    if bounds:
        return bounds[0], bounds[2]


def difference(mask):
    center = mask.width / 2
    box = mask.getbbox()
    radius = math.ceil(max(center - box[0], box[2] - center))
    cropped = mask.crop((int(center) - radius, box[1], int(center) + radius, box[3]))
    diff = ImageChops.difference(cropped, ImageOps.mirror(cropped))
    return round(100 * sum(diff.getdata()) / sum(cropped.getdata()), 2)


def arm_angle(mask, side):
    x1, x2 = (173, 392) if side == "left" else (608, 827)
    def center(x):
        b = mask.crop((x, 175, x + 1, 320)).getbbox()
        return (b[1] + b[3]) / 2
    angle = math.degrees(math.atan2(center(x2) - center(x1), x2 - x1))
    return round(angle if side == "right" else -angle, 1)


def save(image, name):
    with (OUT / name).open("xb") as stream:
        image.save(stream, "JPEG", quality=90)


table = Image.new("RGB", (1900, 790), "#f5f5f5")
draw = ImageDraw.Draw(table)
draw.text((35, 22), "候補1　Tripo形状の計測", font=FONT, fill="#222222")
draw.text((35, 77), "体　頂点／GLB三角面｜頭身｜首幅÷頭高｜首の傾き｜腕の下がり角（画面左／右）｜左右差｜胸の出幅", font=SMALL, fill="#222222")
metrics = {}
for kind, chins in (("体", BODY_CHINS), ("頭", HEAD_CHINS)):
    if kind == "頭":
        draw.text((35, 390), "頭　頂点／GLB三角面｜切り口の幅÷頭高｜正面輪郭の左右差｜見えた形", font=SMALL, fill="#222222")
    for i, chin in enumerate(chins, 1):
        label = f"{kind}_{i}"
        row = json.loads((OUT / "レンダー" / label / "形状.json").read_text())
        mask = render(kind, i, "正面").getchannel("A")
        _, top, _, bottom = mask.getbbox()
        height = bottom - top
        head = chin - top
        row["正面輪郭の左右差_pct"] = difference(mask)
        base = f"{label}　{row['頂点数']:,}／{row['面数']:,}"
        if kind == "体":
            neck_top = limits(mask, chin + 6)
            neck_base = limits(mask, chin + 20)
            neck_width = neck_top[1] - neck_top[0]
            shift = (sum(neck_top) - sum(neck_base)) / 2
            side = render(kind, i, "右").getchannel("A")
            # Front edge in right profile. Reference is a line from upper to lower chest.
            upper_y, lower_y = (round(top + height * f) for f in (.228, .324))
            upper_x, lower_x = [limits(side, y)[1] for y in (upper_y, lower_y)]
            bulge = max(limits(side, y)[1] - (upper_x + (lower_x-upper_x)*(y-upper_y)/(lower_y-upper_y))
                        for y in range(upper_y, lower_y + 1))
            row.update({
                "頭身": round(height / head, 2),
                "首幅_頭高比": round(neck_width / head, 3),
                "首の正面傾き_度": round(math.degrees(math.atan2(shift, 14)), 1),
                "腕下がり角_画面左_右_度": [arm_angle(mask, "left"), arm_angle(mask, "right")],
                "胸側面輪郭出幅_1600mm換算": round(bulge * 1600 / height, 1),
                "指": "見上げでは分かれ目あり。左右それぞれ5本の全分離は未確認",
                "足指": "正面で分かれ目が見える",
                "板箱": "6方向で大きな板や箱は見えない",
            })
            arms = "/".join(map(str, row["腕下がり角_画面左_右_度"]))
            line = f"{base}　{row['頭身']}｜{row['首幅_頭高比']}｜{row['首の正面傾き_度']}°｜{arms}°｜{row['正面輪郭の左右差_pct']}%｜{row['胸側面輪郭出幅_1600mm換算']} mm"
            y = 120 + (i - 1) * 54
        else:
            cut = limits(mask, bottom - 5)
            observations = (
                "耳の縁と眼球が見える。首の断面は丸みのある横長。",
                "耳の内側に溝。後頭部に小さな四角い点。横から口元の凸が見える。",
                "横から目の開口に抜け。口元とあご先の段差が明瞭。",
                "眼球の位置が開口。あご裏から首前へくびれ、後頭部は丸い。",
            )
            row.update({"首切り口幅_頭高比": round((cut[1] - cut[0]) / head, 3),
                        "外観": observations[i-1]})
            line = f"{base}　{row['首切り口幅_頭高比']}｜{row['正面輪郭の左右差_pct']}%｜{row['外観']}"
            y = 429 + (i - 1) * 55
        draw.text((38, y), line, font=FONT, fill="#222222")
        metrics[label] = row
draw.text((35, 706), "胸のmmは身長1,600 mmと仮定した換算。指定の実寸は未確認。左右差は正面のアルファマスクの反転差。", font=SMALL, fill="#444444")
save(table, "05_数字の表.jpg")

mock = Image.new("RGB", (2100, 1300), "#eeeeee")
md = ImageDraw.Draw(mock)
for col, (body_index, head_index) in enumerate(((1, 1), (2, 2), (4, 1))):
    md.text((col * 700 + 28, 10), f"体{body_index} ＋ 頭{head_index}", font=FONT, fill="#222222")
    for row_index, view in enumerate(("正面", "右")):
        body = render("体", body_index, view)
        head_image = render("頭", head_index, view)
        bm, hm = body.getchannel("A"), head_image.getchannel("A")
        hbox = hm.getbbox()
        by = BODY_CHINS[body_index - 1] + 17
        hy = hbox[3] - 5
        bx1, bx2 = limits(bm, by)
        hx1, hx2 = limits(hm, hy)
        scale = (bx2 - bx1) / (hx2 - hx1)
        head = head_image.crop(hbox)
        head = head.resize(tuple(round(d * scale) for d in head.size), Image.Resampling.LANCZOS)
        hx = (hx1 + hx2) / 2 - hbox[0]
        combined = Image.new("RGBA", body.size)
        combined.alpha_composite(body)
        head.putalpha(head.getchannel("A").point(lambda p: round(p * .72)))
        combined.alpha_composite(head, (round((bx1 + bx2) / 2 - hx * scale), round(by - head.height)))
        crop = combined.crop((330, 15, 670, 305)).resize((680, 580), Image.Resampling.LANCZOS)
        oy = 60 + row_index * 610
        mock.paste(crop, (col * 700 + 10, oy), crop)
        md.text((col * 700 + 24, oy), view, font=SMALL, fill="#222222")
save(mock, "04_仮の重ね_体と頭.jpg")
with (OUT / "計測.json").open("x") as stream:
    json.dump(metrics, stream, ensure_ascii=False, indent=2)

#!/usr/bin/env python3
# 撮った絵を、名前の札つきで1枚に並べる（Blender の外で動かす。PIL が要る）。
# 使い方: python3 sheet.py <出す.jpg> <列の数> <絵1> <絵2> ...   札は、ファイル名（拡張子なし）
#         --h 500 で1コマの高さ、--title "見出し" で上に見出し
import sys, os
from PIL import Image, ImageDraw, ImageFont


def font(size):
    for p in ('/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc', '/System/Library/Fonts/Hiragino Sans GB.ttc'):
        if os.path.exists(p): return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def main():
    a = sys.argv[1:]; H = 520; title = None
    if '--h' in a: i = a.index('--h'); H = int(a[i + 1]); del a[i:i + 2]
    if '--title' in a: i = a.index('--title'); title = a[i + 1]; del a[i:i + 2]
    out, cols, files = a[0], int(a[1]), a[2:]
    ims = []
    for f in files:
        im = Image.open(f).convert('RGB'); im = im.resize((round(im.width * H / im.height), H), Image.LANCZOS); ims.append(im)
    W = max(i.width for i in ims); rows = -(-len(ims) // cols); top = 46 if title else 0
    S = Image.new('RGB', (W * cols, (H + 30) * rows + top), (245, 245, 245)); d = ImageDraw.Draw(S); f = font(20)
    if title: d.text((10, 8), title, fill=(20, 20, 20), font=font(26))
    for k, (im, fp) in enumerate(zip(ims, files)):
        x = (k % cols) * W; y = top + (k // cols) * (H + 30)
        S.paste(im, (x + (W - im.width) // 2, y + 30))
        d.text((x + 8, y + 3), os.path.splitext(os.path.basename(fp))[0], fill=(20, 20, 20), font=f)
    S.save(out, quality=88); print(out, S.size)


if __name__ == '__main__':
    main()

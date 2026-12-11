# 絵を横に並べた1枚を作る: python3 sheet.py 出力.jpg "題" 絵1 絵2 ... [--h 高さ]
import sys
from PIL import Image, ImageDraw, ImageFont
args = sys.argv[1:]
H = 1000
if '--h' in args:
    i = args.index('--h'); H = int(args[i + 1]); del args[i:i + 2]
out, title, files = args[0], args[1], args[2:]
font = ImageFont.truetype('/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc', 30)
small = ImageFont.truetype('/System/Library/Fonts/ヒラギノ角ゴシック W6.ttc', 22)
ims = []
for f in files:
    im = Image.open(f).convert('RGB'); im = im.resize((round(im.width * H / im.height), H), Image.LANCZOS); ims.append(im)
W = sum(i.width for i in ims)
sheet = Image.new('RGB', (W, H + 50), 'white'); d = ImageDraw.Draw(sheet)
d.text((12, 8), title, fill=(20, 20, 20), font=font)
x = 0
for f, im in zip(files, ims):
    sheet.paste(im, (x, 50))
    lab = f.split('/')[-1].rsplit('.', 1)[0]
    d.text((x + 8, 56), lab, fill=(60, 60, 60), font=small)
    x += im.width
sheet.save(out, quality=90)
print(out, sheet.size)

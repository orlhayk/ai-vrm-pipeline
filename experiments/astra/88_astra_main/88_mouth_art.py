"""口88の「あ」用の展開画像。色は同じ候補6の依頼06「目標_正面」下段左。"""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter
ROOT = Path(__file__).resolve().parent
S = 4
base = Image.open(ROOT/'入力/86_mouth/mouth86.png').convert('RGBA')
# 参照は元PNGの [204,720,256,779) を無変換で切り出したもの。
ref = Image.open(ROOT/'mouth88_設定画部分.png').convert('RGB')
mask = Image.new('L',ref.size)
for y in range(4,56):
    xs = [x for x in range(4,49) if ref.getpixel((x,y))[1]<211]
    if xs:
        ImageDraw.Draw(mask).line((min(xs),y,max(xs),y),fill=255)
ref.putalpha(mask.filter(ImageFilter.GaussianBlur(.42)))
art = base.convert('RGB')
# 既存の左右の弧だけ、同じ口86のすぐ上と下にある肌色で埋め戻す。
for y in range(27*S,53*S):
    t = (y-27*S)/(26*S)
    for x in range(34*S,142*S):
        a,b = base.getpixel((x,27*S)),base.getpixel((x,53*S))
        color = tuple(round(a[k]*(1-t)+b[k]*t) for k in range(3))
        old = base.getpixel((x,y))
        w = max(0,min(1,(x/S-34)/4,(142-x/S)/4,(y/S-27)/5,(53-y/S)/4))
        art.putpixel((x,y),tuple(round(c*w+old[k]*(1-w)) for k,c in enumerate(color)))
# 注文の1形「あ」。元の開口部の縦横比を保ち、中心を口86へ合わせる。
ref=ref.resize((round(ref.width*.88*S),round(ref.height*.88*S)),Image.Resampling.LANCZOS)
art.paste(ref,(round((88-26*.88)*S),round((38-30*.88)*S)),ref.getchannel('A'))
art.putalpha(base.getchannel('A'))
art.save(ROOT/'mouth88_A.png')

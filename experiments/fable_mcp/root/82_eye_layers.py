# 依頼82 段3 順2: 片目(絵の右の目 = 3Dの +x 側)の絵を、層に分ける。元は head_front.png(依頼32の髪なしの頭の正面)。0円。
# 出力(元の絵の4倍): eye82_sclera.png(白目) eye82_iris.png(黒目) eye82_lid.png(まぶたと肌とまつ毛。目の開きは透明) face_paste_front_noeyeR.png(目を肌で消した顔)
# と eye82_curves.json(列ごとの 上のふち・下のふち、箱の位置)
import json, sys
from PIL import Image, ImageFilter
X0, Y0, X1, Y1 = 540, 462, 800, 606
S = 4
src = Image.open('head_front.png').convert('RGB'); px = src.load()
W, H = X1 - X0, Y1 - Y0
def lum(c): return 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2]
def white(c): return (c[0] - c[2]) < 22 and lum(c) > 125          # 白目(影の灰色も)
def iris(c): return (c[0] - c[2]) > 52 and lum(c) < 222 and c[0] < 240   # 茶色
def dark(c): return lum(c) < 118
top = {}; bot = {}
for x in range(X0, X1):
    col = [px[x, y] for y in range(Y0, Y1)]
    # 上から: 最初の「暗い所が4px以上続く」帯 = 上まつ毛。その下の端が上のふち
    y = 0; t = None
    while y < H:
        if dark(col[y]):
            y2 = y
            while y2 < H and (dark(col[y2]) or lum(col[y2]) < 150): y2 += 1
            if y2 - y >= 4: t = y2; break
            y = y2
        y += 1
    if t is None: continue
    # ふちの下: 白目か黒目(か黒目の暗い線)が続く所
    b = t; gap = 0; y = t
    while y < H:
        c = col[y]
        if white(c) or iris(c) or dark(c): b = y + 1; gap = 0
        else:
            gap += 1
            if gap > 2: break
        y += 1
    if b - t >= 3: top[x] = t + Y0; bot[x] = b + Y0
xs = sorted(top)
# 目の開きは、一番長く続く列の並びだけ
runs = []; cur = [xs[0]]
for a in xs[1:]:
    if a == cur[-1] + 1: cur.append(a)
    else: runs.append(cur); cur = [a]
runs.append(cur); run = max(runs, key=len)
top = {x: top[x] for x in run}; bot = {x: bot[x] for x in run}
print('開きの列', run[0], run[-1], '高さ最大', max(bot[x] - top[x] for x in run))
json.dump(dict(box=[X0, Y0, X1, Y1], scale=S, top=top, bot=bot), open('eye82_curves.json', 'w'))
if '--viz' in sys.argv:
    v = src.crop((X0, Y0, X1, Y1)).convert('RGB'); vp = v.load()
    for x in run:
        vp[x - X0, top[x] - Y0] = (0, 255, 0); vp[x - X0, min(H - 1, bot[x] - Y0)] = (255, 0, 255)
    v.resize((W * 4, H * 4), Image.NEAREST).save('_eye82_viz.png')

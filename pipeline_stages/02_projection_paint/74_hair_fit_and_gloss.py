# 依頼74: 髪の貼りを (1) 向きごとに輪郭のずれを測って合わせ直し (2) 光の影を消し (3) つやの帯を重ねた。
# 先に scripts/74_paste_lib.py を exec。絵は out/74_…/貼った絵/ (hair_paste_*.png = 髪だけの絵, hair_gloss_*.png = 髪ありの絵から切り出したつや)。
import bpy, os
W = os.path.expanduser('./work/mcp_workspace/')
for k in ('paste', 'gloss'):
    for n in ('front', 'left', 'back', 'right'):
        nm = 'hair_%s_%s.png' % (k, n); im = bpy.data.images.get(nm) or bpy.data.images.load(W + nm); im.pack()
xmin, ymin, zmin = -0.1761, -0.1194, 1.2942; xmax, ymax, zmax = 0.1733, 0.2126, 1.6662
# 髪だけの絵の、髪の範囲(左,右,上,下 px)。3Dの輪郭と絵の輪郭を高さ8pxごとに比べ、ずれの中央値を引いた値
bb = {"front": [96, 925, 64, 959], "back": [95, 934, 64, 950], "left": [113.5, 887.5, 64, 959], "right": [135.5, 909.5, 64, 959]}
def layer(view):
    l, r, t, b = bb[view]
    u = {'front': fit_uv(xmin, xmax, l, r), 'back': fit_uv(-xmax, -xmin, l, r), 'left': fit_uv(ymin, ymax, l, r), 'right': fit_uv(-ymax, -ymin, l, r)}[view]
    return dict(image='hair_paste_%s.png' % view, view=view, u=u, v=fit_uv(zmin, zmax, t, b, flip=True))
gb = {'front': (105, 915), 'back': (153, 870), 'left': (132, 891), 'right': (132, 891)}   # 髪ありの絵の、髪の左右の端。上の端は 69
def glayer(view):
    l, r = gb[view]
    lo, hi = {'front': (xmin, xmax), 'back': (-xmax, -xmin), 'left': (ymin, ymax), 'right': (-ymax, -ymin)}[view]
    u = fit_uv(lo, hi, l, r); a = u[0]
    return dict(image='hair_gloss_%s.png' % view, view=view, u=u, v=(a, 1.0 - 69 / 1024.0 - a * zmax))
m = build_paste_material('色_髪_貼り', '色_髪', [layer(v) for v in ('front', 'back', 'left', 'right')], power=6.0, shade=False)
add_overlay('色_髪_貼り', [glayer(v) for v in ('front', 'back', 'left', 'right')], strength=0.9, power=4.0)
o = bpy.data.objects['C候補1 髪']; o.data.materials.clear(); o.data.materials.append(m)

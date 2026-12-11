# 依頼73: 髪に、髪だけの4方向の絵(依頼42の 絵/前・左・背面・右.png)を、4つの向きから貼る。
# 先に scripts/73_paste_lib.py を exec しておく。絵は、白い背景を透明にし、色を正本(239/203/195)へ合わせた hair_paste_*.png。
# 位置合わせ: 髪の3Dの箱(横・奥行き・高さ)と、絵の中の髪の箱を、向きごとに重ねる。
import bpy, os, json
W = os.path.expanduser('./work/mcp_workspace/')
bb = {"front": [100, 922, 64, 959], "left": [117, 905, 64, 959], "back": [98, 925, 64, 950], "right": [117, 905, 64, 959]}  # 絵の中の髪の範囲(左,右,上,下 px)
for n in bb:
    nm = 'hair_paste_%s.png' % n
    im = bpy.data.images.get(nm) or bpy.data.images.load(W + nm); im.pack()
xmin, ymin, zmin = -0.1761, -0.1194, 1.2942; xmax, ymax, zmax = 0.1733, 0.2126, 1.6662   # 髪の3Dの箱(m)
def layer(view):
    l, r, t, b = bb[view]
    u = {'front': fit_uv(xmin, xmax, l, r), 'back': fit_uv(-xmax, -xmin, l, r), 'left': fit_uv(ymin, ymax, l, r), 'right': fit_uv(-ymax, -ymin, l, r)}[view]
    return dict(image='hair_paste_%s.png' % view, view=view, u=u, v=fit_uv(zmin, zmax, t, b, flip=True))
m = build_paste_material('色_髪_貼り', '色_髪', [layer(v) for v in ('front', 'back', 'left', 'right')], power=2.0)
o = bpy.data.objects['C候補1 髪']; o.data.materials.clear(); o.data.materials.append(m)

# 依頼70 (1): ブラウスのそで口が、パーカーのそで口から外へ出て、やぶれた輪に見えていた。
# 設定画では、パーカーのそで口から手が直接出ている(ブラウスのそで口は見えない)。
# → ブラウスのそでの先(|x|>0.44)を、パーカーのそでの中へ縮め、うでに沿わせる。面は消さない。
# MCPのBlenderで流す: exec(open(このファイル).read())
import bpy, bmesh, math
from mathutils import Vector
from mathutils.bvhtree import BVHTree

X0, XEND = 0.44, 0.488          # ここから先を縮める / 縮めた後の先の位置(パーカーのそで口は 0.504)
AY, AZ = 0.034, 1.253           # うでの軸(世界座標)
bl = bpy.data.objects['ブラウス候補3']
body = bpy.data.objects['候補6 v3 段1 仕上げ直し']
bb = bmesh.new(); bb.from_mesh(body.data); bb.transform(body.matrix_world)
tb = BVHTree.FromBMesh(bb)
M = bl.matrix_world; Mi = M.inverted()
me = bl.data

def sm(t):
    t = max(0.0, min(1.0, t)); return t * t * (3 - 2 * t)

xs = [abs((M @ v.co).x) for v in me.vertices]
xmax = max(xs)
k = (XEND - X0) / (xmax - X0)
sel = [v for v in me.vertices if abs((M @ v.co).x) > X0]
rs = [math.hypot((M @ v.co).y - AY, (M @ v.co).z - AZ) for v in sel]
rmin, rmax = min(rs), max(rs)
moved = 0; mx = 0.0
for v, r in zip(sel, rs):
    w = M @ v.co
    s = 1.0 if w.x > 0 else -1.0
    ax = abs(w.x)
    nx = X0 + (ax - X0) * k
    d = Vector((0, w.y - AY, w.z - AZ))
    if d.length < 1e-6:
        continue
    d.normalize()
    h = tb.ray_cast(Vector((s * nx, AY, AZ)), d, 0.1)
    if not h[0]:
        continue
    ra = h[3]
    r_new = ra + 0.0010 + 0.0015 * (r - rmin) / (rmax - rmin)   # うでの外 1.0〜2.5mm(重なりの順は残す)
    wt = sm((ax - X0) / 0.025)
    r_fin = r + (min(r, r_new) - r) * wt
    p = Vector((s * nx, AY + d.y * r_fin, AZ + d.z * r_fin))
    mx = max(mx, (p - w).length)
    v.co = Mi @ p; moved += 1
me.update(); bb.free()
print('ブラウスのそでの先: 動いた頂点', moved, '最大mm', round(mx * 1000, 1), '先の位置', round(xmax, 4), '→', XEND)

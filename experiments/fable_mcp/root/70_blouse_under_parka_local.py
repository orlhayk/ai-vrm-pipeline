# 依頼70 (4): パーカーをならした後、ブラウスがパーカーの外に見える所だけ、ブラウスをパーカーの下 2mm へ入れる。
# 前の開き(えり・前立て)は触らない。MCPのBlenderで流す: exec(open(このファイル).read())
import bpy, bmesh, math
from mathutils import Vector
from mathutils.bvhtree import BVHTree

def blouse_under_parka(gap=0.002, reach=0.012):
    # 注意: 全部の向きから探すと、えり・前立て(見えてよい所)まで押しこんで壊した。肩と背中(|x|>0.10・y>0)だけを見る。
    pk = bpy.data.objects['パーカー候補3']; bl = bpy.data.objects['ブラウス候補3']
    bp = bmesh.new(); bp.from_mesh(pk.data); bp.transform(pk.matrix_world); bp.faces.ensure_lookup_table()
    tp = BVHTree.FromBMesh(bp)
    bb = bmesh.new(); bb.from_mesh(bl.data); bb.transform(bl.matrix_world)
    tb = BVHTree.FromBMesh(bb)
    # 後ろ半分・上・横から見て、ブラウスがパーカーより手前に有る点を集める
    dirs = [Vector((math.sin(math.radians(a)) * math.cos(math.radians(e)), math.cos(math.radians(a)) * math.cos(math.radians(e)), math.sin(math.radians(e))))
            for a in range(-60, 61, 30) for e in (-25, 0, 25)]
    pts = []
    for d in dirs:
        up = Vector((0, 0, 1)); r = d.cross(up).normalized(); u = r.cross(d).normalized()
        for i in range(-110, 111, 1):
            for j in range(-30, 45, 1):
                org = Vector((0, 0, 1.15)) + r * (i * 0.005) + u * (j * 0.005) + d * 1.0
                hb = tb.ray_cast(org, -d, 2.0)
                if not hb[0]:
                    continue
                hp = tp.ray_cast(org, -d, 2.0)
                if hp[0] and hb[3] < hp[3] - 1e-4 and hp[3] - hb[3] < 0.02:
                    p = hb[0]
                    if p.y < 0.0 or abs(p.x) < 0.10 or abs(p.x) > 0.46:   # えり・前の開き・そで口は対象外
                        continue
                    pts.append(p.copy())
    M = bl.matrix_world; Mi = M.inverted()
    moved = 0; mx = 0.0
    if pts:
        from mathutils import kdtree
        kd = kdtree.KDTree(len(pts))
        for i, p in enumerate(pts): kd.insert(p, i)
        kd.balance()
        for v in bl.data.vertices:
            w = M @ v.co
            if not kd.find_range(w, reach):
                continue
            loc, nor, idx, dist = tp.find_nearest(w)
            if loc is None or dist > 0.02:
                continue
            fn = bp.faces[idx].normal
            side = (w - loc).dot(fn)          # +: パーカーの外
            if side > -gap:
                nw = w - fn * (side + gap)
                mx = max(mx, (nw - w).length); v.co = Mi @ nw; moved += 1
        bl.data.update()
    bp.free(); bb.free()
    print('ブラウスが外に見えた点', len(pts), '入れた頂点', moved, '最大mm', round(mx * 1000, 1))
    return len(pts)

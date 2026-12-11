# 依頼70 (2)(3): パーカーの、急に折れた面の集まり(破れ・とげ・階段)だけをならす。
# 使い方(MCP): REGIONS を決めてから exec。折れた辺(角度>TH)の頂点と、そのまわり2輪だけが動く。
# 縮まないならし(行きと戻りを交互)。大きいしわ・ふくらみは残る。
import bpy, bmesh, math
from mathutils import Vector

def sharp_smooth(obj_name, regions, th=50.0, iters=12, lam=0.5, mu=-0.53, rings=(1.0, 0.7, 0.35)):
    o = bpy.data.objects[obj_name]; me = o.data
    M = o.matrix_world; Mi = M.inverted()
    bm = bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
    def inreg(w):
        return any((w - Vector(c)).length < r for c, r in regions)
    seeds = set()
    for e in bm.edges:
        if len(e.link_faces) != 2:
            continue
        m = M @ ((e.verts[0].co + e.verts[1].co) / 2)
        if inreg(m) and math.degrees(e.calc_face_angle()) > th:
            seeds.update(v.index for v in e.verts)
    W = {i: rings[0] for i in seeds}
    front = set(seeds)
    for wt in rings[1:]:
        nxt = set()
        for i in front:
            for e in bm.verts[i].link_edges:
                j = e.other_vert(bm.verts[i]).index
                if j not in W:
                    W[j] = wt; nxt.add(j)
        front = nxt
    pos = {i: bm.verts[i].co.copy() for i in W}
    org = {i: p.copy() for i, p in pos.items()}
    for step in range(iters * 2):
        fac = lam if step % 2 == 0 else mu
        new = {}
        for i, wt in W.items():
            v = bm.verts[i]
            nb = [e.other_vert(v) for e in v.link_edges]
            avg = Vector((0, 0, 0))
            for b in nb:
                avg += pos.get(b.index, b.co)
            avg /= len(nb)
            new[i] = pos[i] + (avg - pos[i]) * (fac * wt)
        pos = new
    mx = 0.0
    for i, p in pos.items():
        mx = max(mx, (p - org[i]).length); bm.verts[i].co = p
    bm.to_mesh(me); me.update()
    # 後の数
    left = 0
    for e in bm.edges:
        if len(e.link_faces) == 2:
            m = M @ ((e.verts[0].co + e.verts[1].co) / 2)
            if inreg(m) and math.degrees(e.calc_face_angle()) > th:
                left += 1
    bm.free()
    print(obj_name, '折れた辺の頂点', len(seeds), '動いた頂点', len(W), '最大mm', round(mx * 1000, 2), '残った折れた辺', left)

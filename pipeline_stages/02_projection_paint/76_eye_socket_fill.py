# 依頼76: 目のくぼみ(深さ約22mmの穴)を、顔の丸みにそった なめらかな面で埋める。
# 理由: 目の絵を正面からまっすぐ映しているので、穴の壁に絵が流れて、横・斜めから見ると目がくずれていた。
# やり方: 目のまわりの箱の中で「なめらかな面」を計算し、それより1.5mm以上へこんでいる頂点(+3輪)だけを、
#         まわりを固定した biharmonic(曲がり方までつながる面)で置き直す。0円。
# その後: 髪の横・前・後ろの絵から、こげ茶の「面」(線ではない所)を透明にする(横顔の前に黒いかたまりが出ていた)。
# MCPのBlenderで流す: exec(open(このファイル).read())
import bpy, numpy as np

o = bpy.data.objects['候補6 v3 段1 仕上げ直し']
me = o.data; zoff = o.matrix_world.translation.z
co = np.array([v.co[:] for v in me.vertices]); co[:, 2] += zoff
n = len(co)
nb = [set() for _ in range(n)]
for e in me.edges:
    a, b = e.vertices; nb[a].add(b); nb[b].add(a)

def biharm(I, co):
    """頂点の集まり I を、外側2輪を固定して、なめらかな面へ置き直した座標を返す"""
    I = sorted(I); idx = {v: i for i, v in enumerate(I)}
    ring1 = set(I)
    for v in I: ring1 |= nb[v]
    ring2 = set(ring1)
    for v in ring1: ring2 |= nb[v]
    allv = sorted(ring2); g = {v: i for i, v in enumerate(allv)}; m = len(allv)
    r1 = sorted(ring1); r1idx = {v: i for i, v in enumerate(r1)}
    L1 = np.zeros((len(r1), m))
    for v in r1:
        L1[r1idx[v], g[v]] = 1.0
        for u in nb[v]: L1[r1idx[v], g[u]] = -1.0 / len(nb[v])
    Li = np.zeros((len(I), len(r1)))
    for v in I:
        Li[idx[v], r1idx[v]] = 1.0
        for u in nb[v]: Li[idx[v], r1idx[u]] = -1.0 / len(nb[v])
    B = Li @ L1
    icol = [g[v] for v in I]; bcol = [j for j in range(m) if allv[j] not in idx]
    return I, np.linalg.solve(B[:, icol], -B[:, bcol] @ co[[allv[j] for j in bcol]])

for sg in (1, -1):
    box = [i for i in range(n) if 0.015 < sg * co[i, 0] < 0.092 and 1.425 < co[i, 2] < 1.468 and co[i, 1] < 0.0]
    I, sol = biharm(box, co)
    d = co[I, 1] - sol[:, 1]                       # + = 元が奥(くぼみ)
    sock = {I[k] for k in range(len(I)) if d[k] > 0.0015}
    for _ in range(3):
        sock |= {u for v in sock for u in nb[v]}
    I2, sol2 = biharm(sock, co)
    for k, i in enumerate(I2):
        me.vertices[i].co = (sol2[k, 0], sol2[k, 1], sol2[k, 2] - zoff)
    print('目', sg, '埋めた頂点', len(I2), '動き最大mm', round(float(np.linalg.norm(sol2 - co[I2], axis=1).max()) * 1000, 1))
me.update()

def nodark(name):
    """髪の絵の、こげ茶の面(9x9の中で6割以上が暗い所)を透明にした写しを作る。細い線は残す。"""
    src = bpy.data.images[name]; w, h = src.size
    a = np.array(src.pixels[:], dtype=np.float32).reshape(h, w, 4)
    dark = ((a[:, :, 3] > 0.3) & (a[:, :, :3].mean(axis=2) < 0.62)).astype(np.float32)
    k = 9; pad = np.pad(dark, k // 2); S = np.zeros_like(dark)
    for dy in range(k):
        for dx in range(k): S += pad[dy:dy + h, dx:dx + w]
    fill = (S / (k * k) > 0.6)
    pad2 = np.pad(fill.astype(np.float32), 5); G = np.zeros_like(dark)
    for dy in range(11):
        for dx in range(11): G = np.maximum(G, pad2[dy:dy + h, dx:dx + w])
    cut = ((G > 0) & (dark > 0)) | fill
    a[:, :, 3] = np.where(cut, 0.0, a[:, :, 3])
    nn = name.replace('.png', '_nodark.png')
    d = bpy.data.images.get(nn) or bpy.data.images.new(nn, w, h, alpha=True)
    d.pixels = a.ravel(); d.pack(); d.alpha_mode = src.alpha_mode
    d.colorspace_settings.name = src.colorspace_settings.name
    return d

m = bpy.data.materials['色_髪_貼り']
for nd in m.node_tree.nodes:
    if nd.type == 'TEX_IMAGE' and nd.image.name.startswith('hair_paste_') and 'nodark' not in nd.image.name:
        nd.image = nodark(nd.image.name)

# 依頼78: パーカーのフードのふち(首の後ろ)が、後ろ上へとんがって立っていたのを、丸く寝かせる。0円。
# 測った事実: 真横から見た輪郭は、えり y0.07 で z1.34 → y0.11 で z1.318 → 一番後ろ y0.17 で z1.329 と、先が上がっていた。
# やり方: 後ろ(y>0.10)・上(z>1.235)・中央寄り(|x|<0.15) のふちを、最大 36mm 下げ・10mm 前へ寄せ、
#         動かした所だけ ふつうの平均ならしを12回(とがりが丸く縮む)。フード以外は動かさない。
# 元の形は ./work/mcp_workspace/parka_co_77.npy (頂点の座標)。
# MCPのBlenderで流す: exec(open(このファイル).read())   ※依頼77の .blend(A案)の上で
import bpy, numpy as np

o = bpy.data.objects['パーカー候補3']; me = o.data; zoff = o.matrix_world.translation.z
co = np.array([v.co[:] for v in me.vertices]); co[:, 2] += zoff

def ss(t):
    t = np.clip(t, 0, 1); return t * t * (3 - 2 * t)

w = ss((co[:, 1] - 0.100) / 0.070) * ss((co[:, 2] - 1.235) / 0.05) * (1 - ss((np.abs(co[:, 0]) - 0.11) / 0.04))
new = co.copy(); new[:, 2] -= 0.036 * w; new[:, 1] -= 0.010 * w
nb = [[] for _ in range(len(co))]
for e in me.edges:
    a, b = e.vertices; nb[a].append(b); nb[b].append(a)
idx = np.nonzero(w > 0.05)[0]
for it in range(12):
    avg = np.array([new[nb[i]].mean(axis=0) for i in idx])
    k = (0.5 * np.clip(w[idx] * 1.5, 0, 1))[:, None]
    new[idx] = new[idx] * (1 - k) + avg * k
mv = np.linalg.norm(new - co, axis=1)
print('動かした頂点', int((mv > 1e-4).sum()), '最大mm', round(float(mv.max()) * 1000, 1))
new[:, 2] -= zoff
for i in np.nonzero(mv > 1e-6)[0]:
    me.vertices[i].co = new[i]
me.update()

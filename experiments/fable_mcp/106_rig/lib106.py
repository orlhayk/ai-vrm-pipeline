# 106 骨入れの道具（Blenderの中で exec して使う）
import bpy, json, numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

WORK = './work/mcp_workspace/106_rig/'
ARM = '候補6_骨_106'
BODY = '候補6 v3 段1 仕上げ直し'
HANDS = ['手_左_83', '手_右_83']
CLOTHES = ['ブラウス候補3', 'パーカー候補3', 'スカート候補4', '靴下ア', '靴 1 左', '靴 1 右']
HEAD_SKIN = ['C候補1 髪', '比較用 頭皮の帽子']
FACE = ['目84_まぶた', '目84_二重', '目84_白目', '目85_閉じ目', '目84_黒目', '目89_R_表情', '口86_絵',
        '目87L_まぶた', '目87L_二重', '目87L_白目', '目87L_閉じ目', '目87L_黒目', '目89_L_表情', 'まゆ87_R', 'まゆ87_L']


def wco(o):
    n = len(o.data.vertices); a = np.empty(n * 3, 'f'); o.data.vertices.foreach_get('co', a)
    a = a.reshape(-1, 3).astype('d'); M = np.array(o.matrix_world)
    return a @ M[:3, :3].T + M[:3, 3]


def deform_bones():
    return [b.name for b in bpy.data.objects[ARM].data.bones if b.use_deform]


def read_weights(o, names):
    idx = {g.index: names.index(g.name) for g in o.vertex_groups if g.name in names}
    W = np.zeros((len(o.data.vertices), len(names)))
    for v in o.data.vertices:
        for ge in v.groups:
            j = idx.get(ge.group)
            if j is not None: W[v.index, j] = ge.weight
    return W


def limit4(W):
    W = W.copy()
    if W.shape[1] > 4:
        order = np.argsort(-W, axis=1)[:, 4:]
        np.put_along_axis(W, order, 0.0, axis=1)
    W[W < 0.004] = 0
    s = W.sum(1, keepdims=True)
    bad = (s[:, 0] <= 1e-9)
    s[bad] = 1
    return W / s, bad


def write_weights(o, W, names):
    for n in names:
        g = o.vertex_groups.get(n)
        if g: o.vertex_groups.remove(g)
    used = np.where(W.max(0) > 0)[0]
    for j in used:
        g = o.vertex_groups.new(name=names[j])
        nz = np.where(W[:, j] > 0)[0]
        for i in nz:
            g.add([int(i)], float(W[i, j]), 'REPLACE')


def tris_of(o):
    o.data.calc_loop_triangles()
    n = len(o.data.loop_triangles); t = np.empty(n * 3, 'i')
    o.data.loop_triangles.foreach_get('vertices', t)
    return t.reshape(-1, 3)


def transfer(src_co, src_tris, src_W, dst_co, maxd=None):
    """表面のいちばん近い点で重みを補間して移す"""
    bvh = BVHTree.FromPolygons([Vector(v) for v in src_co], [tuple(int(x) for x in t) for t in src_tris])
    out = np.zeros((len(dst_co), src_W.shape[1])); dist = np.zeros(len(dst_co))
    for i, p in enumerate(dst_co):
        loc, nor, fi, d = bvh.find_nearest(Vector(p))
        a, b, c = src_tris[fi]
        A, B, C = src_co[a], src_co[b], src_co[c]
        v0 = B - A; v1 = C - A; v2 = np.array(loc) - A
        d00 = v0 @ v0; d01 = v0 @ v1; d11 = v1 @ v1; d20 = v2 @ v0; d21 = v2 @ v1
        den = d00 * d11 - d01 * d01
        if abs(den) < 1e-20:
            u = v = 0.0
        else:
            v = (d11 * d20 - d01 * d21) / den; u = (d00 * d21 - d01 * d20) / den
        w0 = 1 - v - u
        out[i] = w0 * src_W[a] + v * src_W[b] + u * src_W[c]
        dist[i] = d
    return out, dist


def smooth(o, W, it=2, lam=0.5, mask=None):
    """辺でつながった隣どうしで重みをならす（頂点は動かさない）"""
    n = len(o.data.vertices); ne = len(o.data.edges)
    e = np.empty(ne * 2, 'i'); o.data.edges.foreach_get('vertices', e); e = e.reshape(-1, 2)
    deg = np.zeros(n); np.add.at(deg, e[:, 0], 1); np.add.at(deg, e[:, 1], 1); deg[deg == 0] = 1
    for _ in range(it):
        acc = np.zeros_like(W)
        np.add.at(acc, e[:, 0], W[e[:, 1]]); np.add.at(acc, e[:, 1], W[e[:, 0]])
        Wn = (1 - lam) * W + lam * acc / deg[:, None]
        if mask is not None: Wn[~mask] = W[~mask]
        W = Wn
    return W


def ensure_arm_mod(o, first=True):
    m = next((m for m in o.modifiers if m.type == 'ARMATURE'), None)
    if m is None:
        m = o.modifiers.new('骨_106', 'ARMATURE')
    m.object = bpy.data.objects[ARM]
    m.use_vertex_groups = True; m.use_bone_envelopes = False
    idx = list(o.modifiers).index(m)
    if idx != 0:
        o.modifiers.move(idx, 0)
    return m


def old_fitted():
    """旧い体を、旧い骨→今の骨の合わせで変形した座標・三角・重み"""
    fit = json.load(open(WORK + 'fit.json'))
    oldm = bpy.data.objects['旧H1・F06 ＋ B-A_2']
    names = deform_bones()
    co = wco(oldm); W = read_weights(oldm, names)
    s = W.sum(1, keepdims=True); s[s == 0] = 1; Wn = W / s
    h = np.c_[co, np.ones(len(co))]
    out = np.zeros((len(co), 3))
    for j, nme in enumerate(names):
        f = fit[nme]
        M = np.array(f['P']) @ np.diag([1, f['ratio'], 1, 1]) @ np.linalg.inv(np.array(f['B']))
        out += Wn[:, [j]] * (h @ M.T)[:, :3]
    return out, tris_of(oldm), Wn, names


# ---------- 重みを組み立てて書きこむ ----------
from mathutils import kdtree as _kd


def _swap_cols(names):
    return [names.index(n[:-2] + ('.R' if n.endswith('.L') else '.L')) if n.endswith(('.L', '.R')) else i
            for i, n in enumerate(names)]


def _mirror_idx(co, co_from=None):
    src = co if co_from is None else co_from
    kd = _kd.KDTree(len(src))
    for i, p in enumerate(src): kd.insert(p, i)
    kd.balance()
    idx = np.empty(len(co), 'i'); dist = np.empty(len(co))
    for i, p in enumerate(co):
        _, j, d = kd.find((-p[0], p[1], p[2])); idx[i] = j; dist[i] = d
    return idx, dist


def _fold(W, names, src_pred, dst):
    W = W.copy(); j = names.index(dst)
    for i, n in enumerate(names):
        if i != j and src_pred(n):
            W[:, j] += W[:, i]; W[:, i] = 0
    return W


FINGER = ('thumb', 'index', 'middle', 'ring', 'little')
SKIRT_BACK_CUT = 0.5


def _ramp(v):
    a = np.clip(v, 0, 1); return a * a * (3 - 2 * a)


def in_shoe(W, names, co):
    """靴の中は足の骨だけ（靴は足に固定なので、かかとから靴下が出ないように）"""
    f = 1 - _ramp((co[:, 2] - 0.068) / 0.03)
    for s, sgn in (('.L', 1), ('.R', -1)):
        m = f * (co[:, 0] * sgn > 0)
        F = np.zeros_like(W); F[:, names.index('foot' + s)] = 1
        W = (1 - m[:, None]) * W + m[:, None] * F
    return W


def body_weights(variant, names, opts=None):
    """variant: 'A'=旧い体(合わせ版)から表面の近さで移す / 'B'=Blenderの自動計算(ボクセルの代理)"""
    opts = opts or {}
    body = bpy.data.objects[BODY]; co = wco(body)
    if variant == 'A':
        oc, ot, oW, _ = old_fitted()
        W, _d = transfer(oc, ot, oW, co)
    else:
        W = AUTO[BODY].copy()
    for s in ('.L', '.R'):
        W = _fold(W, names, lambda n, s=s: n.endswith(s) and n.startswith(FINGER), 'hand' + s)
    # 左右をそろえる
    mi, md = _mirror_idx(co)
    ok = md < 0.0015
    Wm = W[mi][:, _swap_cols(names)]
    W[ok] = 0.5 * (W[ok] + Wm[ok])
    # 顔は頭の骨だけ（顔の部品が顔の肌からはなれないように）
    f = _ramp((co[:, 2] - opts.get('head_z0', 1.358)) / (opts.get('head_z1', 1.378) - opts.get('head_z0', 1.358)))
    f = np.maximum(f, _ramp((co[:, 2] - 1.345) / 0.012) * _ramp((-0.020 - co[:, 1]) / 0.015))  # あご先
    H = np.zeros_like(W); H[:, names.index('head')] = 1
    W = (1 - f[:, None]) * W + f[:, None] * H
    W = in_shoe(W, names, co)
    W, bad = limit4(W)
    return W, int(bad.sum())


def hand_weights(variant, names):
    out = {}
    hl = bpy.data.objects[HANDS[0]]; hr = bpy.data.objects[HANDS[1]]
    cl = wco(hl); cr = wco(hr)
    if variant == 'A':
        oc, ot, oW, _ = old_fitted()
        Wl, dl = transfer(oc, ot, oW, cl)
        out['dist'] = (float(dl.mean()), float(dl.max()))
    else:
        Wl = AUTO[HANDS[0]].copy()
    # 手の物には左の腕と手の骨だけ
    keep = [i for i, n in enumerate(names) if n.endswith('.L') and (n.startswith(FINGER) or n.startswith(('hand', 'lower_arm')))]
    Z = np.zeros_like(Wl); Z[:, keep] = Wl[:, keep]
    s = Z.sum(1); Z[s < 1e-6, names.index('hand.L')] = 1
    Wl, _ = limit4(Z)
    mi, md = _mirror_idx(cr, cl)
    Wr = Wl[mi][:, _swap_cols(names)]
    out[HANDS[0]] = Wl; out[HANDS[1]] = Wr; out['mirror_max'] = float(md.max())
    return out


def cloth_weights(name, names, bco, btris, bW):
    o = bpy.data.objects[name]; co = wco(o)
    W, d = transfer(bco, btris, bW, co)
    for s in ('.L', '.R'):
        W = _fold(W, names, lambda n, s=s: n.endswith(s) and n.startswith(FINGER), 'hand' + s)
    if name in ('ブラウス候補3', 'パーカー候補3'):
        for s in ('.L', '.R'):
            W = _fold(W, names, lambda n, s=s: n == 'hand' + s, 'lower_arm' + s)   # そで口は前腕に
        W = _fold(W, names, lambda n: n in ('head', 'neck'), 'upperChest')       # えり・フードは頭に付けない
        # すそ: 前はももに少しついて行く。後ろは腰だけ（ひざ上げで後ろのすそが引きちぎれたため）
        g = 1 - _ramp((co[:, 1] + 0.01) / 0.05)
        if name == 'ブラウス候補3':
            g = g * 0.0   # ブラウスのすそはスカートの中。ももには付けない（しゃがむで腹に肌色の帯が出たため）
        jh = names.index('hips')
        for s in ('.L', '.R'):
            j = names.index('upper_leg' + s)
            W[:, jh] += W[:, j] * (1 - g); W[:, j] *= g
        W = smooth(o, W, it=3)
    elif name == 'スカート候補4':
        # 上は胴（移した重み）、下へ行くほど左右のもも。後ろ側はももを半分に
        jh = names.index('hips'); jl = names.index('upper_leg.L'); jr = names.index('upper_leg.R')
        T = W.copy(); T[:, jh] += T[:, jl] + T[:, jr]; T[:, jl] = 0; T[:, jr] = 0
        a = _ramp((co[:, 2].max() - 0.04 - co[:, 2]) / 0.12)   # 上の4cmは胴だけ（ひざ上げで腰の帯が浮いたため）
        a = a * (1 - SKIRT_BACK_CUT * _ramp((co[:, 1] + 0.01) / 0.06))
        sL = _ramp((co[:, 0] + 0.05) / 0.10)
        W = T * (1 - a)[:, None]
        W[:, jl] += a * sL; W[:, jr] += a * (1 - sL)
        W = smooth(o, W, it=2)
    elif name.startswith('靴 1'):
        s = '.L' if name.endswith('左') else '.R'
        Z = np.zeros_like(W)
        Z[:, names.index('foot' + s)] = 1
        W = Z
    else:
        W = smooth(o, W, it=2)
        W = in_shoe(W, names, co)
    W, bad = limit4(W)
    return W, float(d.mean()), float(d.max())


def build(variant, opts=None):
    names = deform_bones(); log = {}
    body = bpy.data.objects[BODY]
    WB, bad = body_weights(variant, names, opts); log['body_zero'] = bad
    write_weights(body, WB, names); ensure_arm_mod(body)
    hw = hand_weights(variant, names); log['hand'] = {k: v for k, v in hw.items() if not isinstance(v, np.ndarray)}
    for h in HANDS:
        write_weights(bpy.data.objects[h], hw[h], names); ensure_arm_mod(bpy.data.objects[h])
    bco = wco(body); bt = tris_of(body)
    for c in CLOTHES:
        W, dm, dx = cloth_weights(c, names, bco, bt, WB)
        write_weights(bpy.data.objects[c], W, names); ensure_arm_mod(bpy.data.objects[c]); log[c] = (round(dm, 4), round(dx, 4))
    np.savez_compressed(WORK + 'weights_%s.npz' % variant, body=WB, hl=hw[HANDS[0]], hr=hw[HANDS[1]])
    return log


def head_only():
    """髪と頭皮の帽子: 頭の骨だけに100%（頂点グループ＋Armature）。顔の部品: 頭の骨へ骨ペアレント"""
    arm = bpy.data.objects[ARM]
    for n in HEAD_SKIN:
        o = bpy.data.objects[n]
        g = o.vertex_groups.get('head') or o.vertex_groups.new(name='head')
        g.add(list(range(len(o.data.vertices))), 1.0, 'REPLACE')
        ensure_arm_mod(o)
    for n in FACE:
        o = bpy.data.objects[n]
        mw = o.matrix_world.copy()
        o.parent = arm; o.parent_type = 'BONE'; o.parent_bone = 'head'
        bone = arm.data.bones['head']
        pm = arm.matrix_world @ bone.matrix_local @ Matrix.Translation((0, bone.length, 0))
        o.matrix_parent_inverse = pm.inverted()
        o.matrix_basis = mw   # 元の位置・回転・拡大のまま（matrix_parent_inverse で打ち消す）

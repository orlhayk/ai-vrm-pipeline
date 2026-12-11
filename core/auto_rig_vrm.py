import bpy, os, sys, json, math, struct, logging, io, contextlib, addon_utils
import numpy as np
from mathutils import Vector, Matrix, Quaternion, kdtree as _kd
from mathutils.bvhtree import BVHTree

KIT_DIR = os.environ.get('VRM_PIPELINE_DIR', os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'pipeline_stages')))
KIT_LIB = os.environ.get('VRM_RYOUSAN_LIB', os.path.join(os.path.dirname(__file__), 'ryousan_lib.py'))
WORK = os.environ.get('VRM_WORK_DIR', './work/character_run')
exec(open(KIT_LIB).read())

for m in addon_utils.modules():
    if 'vrm' in m.__name__.lower():
        addon_utils.enable(m.__name__, default_set=True, persistent=False)
        break

EXPORT_MESHES = ['素体', '髪', '上の服', '下の服', '靴下', '靴_左', '靴_右', '顔の部品']
for o in bpy.data.objects:
    if o.type == 'MESH':
        vis = o.name in EXPORT_MESHES
        o.hide_set(not vis)
        o.hide_render = not vis

# ---------- 1. メッシュ実測から55本の人型骨を自動生成 ----------
def build_auto_armature(body_full, ref_bones_json, vrm_map_json, arm_name='人型骨_VRM'):
    ref = json.load(open(ref_bones_json))
    vmap = json.load(open(vrm_map_json))
    co = wco(bpy.data.objects[body_full])
    H = float(co[:, 2].max())
    hm = head_measure(body_full)
    wx = wrist_x(body_full)
    hx_max = float(co[:, 0].max())

    # 股の高さ測定
    legs = co[co[:, 2] < 0.60 * H]
    crotch_z = 0.48 * H
    for z in np.arange(0.35 * H, 0.58 * H, 0.003):
        sl = legs[np.abs(legs[:, 2] - z) < 0.004]
        if len(sl) and np.abs(sl[:, 0]).min() < 0.006:
            crotch_z = float(z); break

    def torso_cy(z):
        m = (np.abs(co[:, 2] - z) < 0.018) & (np.abs(co[:, 0]) < 0.10 * H)
        if m.sum() < 4: return 0.005
        p = co[m]
        return float((np.percentile(p[:, 1], 10) + np.percentile(p[:, 1], 90)) / 2.0)

    def leg_center(z):
        m = (np.abs(co[:, 2] - z) < 0.018) & (co[:, 0] > 0.008)
        if m.sum() < 4: return 0.075, 0.010
        p = co[m]
        return float((p[:, 0].min() + p[:, 0].max()) / 2.0), float((p[:, 1].min() + p[:, 1].max()) / 2.0)

    def arm_center(x):
        m = (np.abs(co[:, 0] - x) < 0.016) & (co[:, 2] > 0.62 * H)
        if m.sum() < 4: return 0.025, 0.77 * H
        p = co[m]
        return float((p[:, 1].min() + p[:, 1].max()) / 2.0), float((p[:, 2].min() + p[:, 2].max()) / 2.0)

    # 体幹ランドマーク
    z_hips0 = crotch_z + 0.035
    z_spine0 = crotch_z + 0.125
    z_chest0 = crotch_z + 0.235
    z_uchest0 = crotch_z + 0.345
    z_neck0 = hm['neck_z'] - 0.012
    z_head0 = hm['chin_z'] + 0.012
    z_head1 = H - 0.020

    C_pos = {
        'hips':       ((0.0, torso_cy(z_hips0), z_hips0), (0.0, torso_cy(z_spine0), z_spine0)),
        'spine':      ((0.0, torso_cy(z_spine0), z_spine0), (0.0, torso_cy(z_chest0), z_chest0)),
        'chest':      ((0.0, torso_cy(z_chest0), z_chest0), (0.0, torso_cy(z_uchest0), z_uchest0)),
        'upperChest': ((0.0, torso_cy(z_uchest0), z_uchest0), (0.0, torso_cy(z_neck0), z_neck0)),
        'neck':       ((0.0, torso_cy(z_neck0), z_neck0), (0.0, torso_cy(z_head0)*0.5, z_head0)),
        'head':       ((0.0, torso_cy(z_head0)*0.5, z_head0), (0.0, hm['skull_cy'], z_head1)),
        'jaw':        ((0.0, hm['y_front'] + 0.055, hm['chin_z'] + 0.022), (0.0, hm['y_front'] + 0.010, hm['chin_z'])),
    }

    # 脚ランドマーク
    z_uleg = crotch_z + 0.025
    z_knee = 0.287 * H
    z_ankle = 0.054 * H
    z_toe = 0.016 * H
    x_hip, y_hip = leg_center(z_uleg)
    x_kn, y_kn = leg_center(z_knee)
    x_an, y_an = leg_center(z_ankle)
    foot_pts = co[(co[:, 2] < z_ankle) & (co[:, 0] > 0.005)]
    y_fmin = float(foot_pts[:, 1].min()) if len(foot_pts) else -0.11
    y_ball = y_an + (y_fmin - y_an) * 0.68
    y_tip = y_fmin + 0.008

    # 腕ランドマーク（肩関節を脇上の自然な回転中心 x=0.138、肘を x=0.288 に配置）
    x_clav = 0.042
    x_sh = 0.138
    x_el = 0.288
    y_sh, z_sh = arm_center(x_sh)
    y_el, z_el = arm_center(x_el)
    y_wr, z_wr = arm_center(wx)

    # 手と指のスケーリング（基準55本骨の手首からの相対ベクトルを2体目の手の寸法へ写像）
    hand_pts = co[(co[:, 0] >= wx) & (co[:, 2] > 0.62 * H)]
    hy_min, hy_max = float(hand_pts[:, 1].min()), float(hand_pts[:, 1].max())
    hz_mid = float((hand_pts[:, 2].min() + hand_pts[:, 2].max()) / 2.0)

    ref_b = ref['bones']
    ref_wr = np.array(ref_b['hand.L']['head'], dtype=np.float64)
    ref_hx_max = max(max(ref_b[k]['head'][0], ref_b[k]['tail'][0]) for k in ref_b if k.endswith('.L') and ('_proximal' in k or '_distal' in k or 'hand' in k))
    ref_hy_vals = [v for k in ref_b if k.endswith('.L') and any(f in k for f in ('thumb','index','middle','ring','little','hand')) for v in (ref_b[k]['head'][1], ref_b[k]['tail'][1])]
    ref_hy_min, ref_hy_max = min(ref_hy_vals), max(ref_hy_vals)

    sx_hand = (hx_max - wx) / max(ref_hx_max - ref_wr[0], 1e-4) * 0.96
    sy_hand = (hy_max - hy_min) / max(ref_hy_max - ref_hy_min, 1e-4) * 0.92
    sz_hand = sx_hand * 0.7

    def map_hand_pt(pt):
        d = np.array(pt, dtype=np.float64) - ref_wr
        # 基準骨の手は前後yが少し前寄りなので、手首中心(y_wr, hz_mid)を基準に写す
        return (
            float(wx + d[0] * sx_hand),
            float(y_wr + d[1] * sy_hand),
            float(z_wr + d[2] * sz_hand * 0.35),
        )

    # 目の骨
    # 素体_元から目位置を取得
    eye_z = hm['chin_z'] + 0.38 * (H - hm['chin_z'])
    eye_x = 0.043
    eye_y = hm['y_front'] + 0.025

    L_pos = {
        'shoulder':  ((x_clav, torso_cy(z_neck0 - 0.02), z_neck0 - 0.025), (x_sh, y_sh, z_sh)),
        'upper_arm': ((x_sh, y_sh, z_sh), (x_el, y_el, z_el)),
        'lower_arm': ((x_el, y_el, z_el), (wx, y_wr, z_wr)),
        'hand':      ((wx, y_wr, z_wr), map_hand_pt(ref_b['hand.L']['tail'])),
        'upper_leg': ((x_hip, y_hip, z_uleg), (x_kn, y_kn, z_knee)),
        'lower_leg': ((x_kn, y_kn, z_knee), (x_an, y_an, z_ankle)),
        'foot':      ((x_an, y_an, z_ankle), (x_an, y_ball, z_toe)),
        'toes':      ((x_an, y_ball, z_toe), (x_an, y_tip, z_toe)),
        'eye':       ((eye_x, eye_y, eye_z), (eye_x, eye_y - 0.022, eye_z)),
    }
    for f in ('thumb', 'index', 'middle', 'ring', 'little'):
        for seg in ('proximal', 'intermediate', 'distal'):
            bn = f'{f}_{seg}'
            L_pos[bn] = (map_hand_pt(ref_b[bn + '.L']['head']), map_hand_pt(ref_b[bn + '.L']['tail']))

    pos = {}
    for k, (a, b) in C_pos.items():
        pos[k] = (Vector(a), Vector(b))
    for k, (a, b) in L_pos.items():
        pos[k + '.L'] = (Vector(a), Vector(b))
        pos[k + '.R'] = (Vector((-a[0], a[1], a[2])), Vector((-b[0], b[1], b[2])))

    if arm_name in bpy.data.objects:
        old_a = bpy.data.objects[arm_name]
        bpy.data.objects.remove(old_a, do_unlink=True)
    arm_d = bpy.data.armatures.new(arm_name)
    arm = bpy.data.objects.new(arm_name, arm_d)
    bpy.context.scene.collection.objects.link(arm)
    arm.matrix_world = Matrix.Identity(4)

    bpy.ops.object.select_all(action='DESELECT')
    arm.select_set(True)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    eb = arm_d.edit_bones

    # まず全ボーン生成
    for bname, binfo in ref_b.items():
        b = eb.new(bname)
        h, t = pos[bname]
        b.head = h
        b.tail = t
        b.use_connect = False
        b.use_deform = bool(binfo.get('deform', True))
        b.align_roll(Vector(binfo['z']))

    # 親子付け
    for bname, binfo in ref_b.items():
        p = binfo.get('parent')
        if p and p in eb:
            eb[bname].parent = eb[p]

    bpy.ops.object.mode_set(mode='OBJECT')

    # VRM 1.0 Humanoid 設定
    ext = arm_d.vrm_addon_extension
    ext.spec_version = '1.0'
    hb = ext.vrm1.humanoid.human_bones
    assigned = 0
    for vrm_prop, bname in vmap.items():
        if hasattr(hb, vrm_prop) and bname in arm_d.bones:
            getattr(hb, vrm_prop).node.bone_name = bname
            assigned += 1
    print(f'ARMATURE_BUILT: {len(arm_d.bones)} bones, VRM humanoid mapped: {assigned}')
    return arm, hm, crotch_z, wx

arm, hm, crotch_z, wx = build_auto_armature(
    body_full='素体_元',
    ref_bones_json=os.environ.get('VRM_REF_BONES_JSON', os.path.join(os.path.dirname(__file__), 'schemas', 'humanoid_55_bones_ref.json')),
    vrm_map_json=os.environ.get('VRM_BONE_MAP_JSON', os.path.join(os.path.dirname(__file__), 'schemas', 'vrm1_bone_mapping.json')),
)

# ---------- 2. ウェイト計算＆衣装転写 ----------
FINGER = ('thumb', 'index', 'middle', 'ring', 'little')

def _ramp(v):
    a = np.clip(v, 0.0, 1.0)
    return a * a * (3.0 - 2.0 * a)

def read_weights(o, names):
    W = np.zeros((len(o.data.vertices), len(names)), dtype=np.float64)
    gmap = {o.vertex_groups[n].index: j for j, n in enumerate(names) if n in o.vertex_groups}
    for v in o.data.vertices:
        for g in v.groups:
            j = gmap.get(g.group)
            if j is not None:
                W[v.index, j] = g.weight
    return W

def limit4(W):
    W = np.maximum(W, 0.0)
    if W.shape[1] > 4:
         keep = np.argpartition(-W, 4, axis=1)[:, :4]
         M = np.zeros_like(W)
         rows = np.arange(len(W))[:, None]
         M[rows, keep] = W[rows, keep]
         W = M
    s = W.sum(1, keepdims=True)
    bad = (s[:, 0] < 1e-8)
    s[bad] = 1.0
    return W / s, bad

def write_weights(o, W, names):
    o.vertex_groups.clear()
    used = np.where(W.max(0) > 1e-5)[0]
    for j in used:
        g = o.vertex_groups.new(name=names[j])
        nz = np.where(W[:, j] > 1e-5)[0]
        for i in nz:
            g.add([int(i)], float(W[i, j]), 'REPLACE')

def smooth_weights(o, W, it=2, lam=0.5):
    n = len(o.data.vertices); ne = len(o.data.edges)
    if ne == 0: return W
    e = np.empty(ne * 2, 'i'); o.data.edges.foreach_get('vertices', e); e = e.reshape(-1, 2)
    deg = np.zeros(n); np.add.at(deg, e[:, 0], 1); np.add.at(deg, e[:, 1], 1); deg[deg == 0] = 1
    for _ in range(it):
        acc = np.zeros_like(W)
        np.add.at(acc, e[:, 0], W[e[:, 1]]); np.add.at(acc, e[:, 1], W[e[:, 0]])
        W = (1.0 - lam) * W + lam * acc / deg[:, None]
    return W

def tris_of(o):
    o.data.calc_loop_triangles()
    n = len(o.data.loop_triangles); t = np.empty(n * 3, 'i')
    o.data.loop_triangles.foreach_get('vertices', t)
    return t.reshape(-1, 3)

def transfer_weights(src_co, src_tris, src_W, dst_co):
    bvh = BVHTree.FromPolygons([Vector(v) for v in src_co], [tuple(int(x) for x in t) for t in src_tris])
    out = np.zeros((len(dst_co), src_W.shape[1]), dtype=np.float64)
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
            v = np.clip((d11 * d20 - d01 * d21) / den, 0.0, 1.0)
            u = np.clip((d00 * d21 - d01 * d20) / den, 0.0, 1.0)
            if u + v > 1.0:
                s = u + v; u /= s; v /= s
        w0 = 1.0 - v - u
        out[i] = w0 * src_W[a] + v * src_W[b] + u * src_W[c]
    return out

def _fold(W, names, pred, dst):
    W = W.copy(); j = names.index(dst)
    for i, n in enumerate(names):
        if i != j and pred(n):
            W[:, j] += W[:, i]; W[:, i] = 0.0
    return W

def fallback_bone_dist_weights(co, arm_obj, names):
    """ヒートマップが漏れた頂点に対する線分距離ベースの滑らかなフォールバック重み"""
    segs = []
    for n in names:
        b = arm_obj.data.bones[n]
        segs.append((np.array(b.head_local, dtype=np.float64), np.array(b.tail_local, dtype=np.float64)))
    W = np.zeros((len(co), len(names)), dtype=np.float64)
    for j, (a, b) in enumerate(segs):
        if n := names[j]:
            if n in ('eye.L', 'eye.R', 'jaw'): continue
        ab = b - a; L2 = max(float(ab @ ab), 1e-8)
        t = np.clip(((co - a) @ ab) / L2, 0.0, 1.0)
        proj = a[None, :] + t[:, None] * ab[None, :]
        dist = np.linalg.norm(co - proj, axis=1)
        W[:, j] = 1.0 / np.maximum(dist, 0.008) ** 3.5
    W, _ = limit4(W)
    return W

deform_names = [b.name for b in arm.data.bones if b.use_deform and not b.name.startswith(('eye.', 'jaw'))]

# 素体_元の一時複製で自動ウェイトを計算
src_orig = bpy.data.objects['素体_元']
tmp = src_orig.copy(); tmp.data = src_orig.data.copy(); tmp.name = '_tmp_weight_src'
bpy.context.scene.collection.objects.link(tmp)
tmp.hide_set(False); tmp.hide_render = True

# eye / jaw は一旦 use_deform=False にしておく（顔の肌が顎や目ボーンに引っ張られないように）
for b in arm.data.bones:
    if b.name in ('eye.L', 'eye.R', 'jaw'):
        b.use_deform = False

bpy.ops.object.select_all(action='DESELECT')
tmp.select_set(True); arm.select_set(True)
bpy.context.view_layer.objects.active = arm
bpy.ops.object.parent_set(type='ARMATURE_AUTO')

src_co = wco(tmp)
src_tris = tris_of(tmp)
W_src = read_weights(tmp, deform_names)
fb_W = fallback_bone_dist_weights(src_co, arm, deform_names)
zero_mask = W_src.sum(1) < 1e-5
if zero_mask.any():
    print('Fallback weights applied to', int(zero_mask.sum()), 'verts on full body')
    W_src[zero_mask] = fb_W[zero_mask]

# 左右対称化
kd = _kd.KDTree(len(src_co))
for i, p in enumerate(src_co): kd.insert(p, i)
kd.balance()
mi = np.empty(len(src_co), 'i'); md = np.empty(len(src_co))
for i, p in enumerate(src_co):
    _, j, d = kd.find((-p[0], p[1], p[2])); mi[i] = j; md[i] = d
swap_cols = [deform_names.index(n[:-2] + ('.R' if n.endswith('.L') else '.L')) if n.endswith(('.L', '.R')) else i for i, n in enumerate(deform_names)]
ok_sym = md < 0.003
W_src[ok_sym] = 0.5 * (W_src[ok_sym] + W_src[mi[ok_sym]][:, swap_cols])

# 頭(z > neck_z + 0.022)は head 100% 固定
f_head = _ramp((src_co[:, 2] - (hm['neck_z'] + 0.012)) / 0.022)
f_head = np.maximum(f_head, _ramp((src_co[:, 2] - (hm['chin_z'] - 0.005)) / 0.012) * _ramp((-0.015 - src_co[:, 1]) / 0.015))
H_vec = np.zeros_like(W_src); H_vec[:, deform_names.index('head')] = 1.0
W_src = (1.0 - f_head[:, None]) * W_src + f_head[:, None] * H_vec

# 靴の中(z < 0.068)は foot.L / foot.R 固定
f_foot = 1.0 - _ramp((src_co[:, 2] - 0.055) / 0.025)
for s, sgn in (('.L', 1), ('.R', -1)):
    m = f_foot * (src_co[:, 0] * sgn > 0)
    F_vec = np.zeros_like(W_src); F_vec[:, deform_names.index('foot' + s)] = 1.0
    W_src = (1.0 - m[:, None]) * W_src + m[:, None] * F_vec

W_src, _ = limit4(W_src)

def bind_mesh_to_arm(obj_name, W, bnames):
    o = bpy.data.objects[obj_name]
    write_weights(o, W, bnames)
    o.parent = arm
    o.matrix_parent_inverse = arm.matrix_world.inverted()
    mod = next((m for m in o.modifiers if m.type == 'ARMATURE'), None)
    if mod is None:
        mod = o.modifiers.new('骨', 'ARMATURE')
    mod.object = arm
    mod.use_vertex_groups = True
    mod.use_bone_envelopes = False

# 1) 素体
co_body = wco(bpy.data.objects['素体'])
W_body, _ = limit4(transfer_weights(src_co, src_tris, W_src, co_body))
bind_mesh_to_arm('素体', W_body, deform_names)

# 2) 靴下
co_socks = wco(bpy.data.objects['靴下'])
W_socks, _ = limit4(transfer_weights(src_co, src_tris, W_src, co_socks))
bind_mesh_to_arm('靴下', W_socks, deform_names)

# 3) 靴_左 / 靴_右
for shoe_nm, s in (('靴_左', '.L'), ('靴_右', '.R')):
    o_sh = bpy.data.objects[shoe_nm]; c_sh = wco(o_sh)
    W_sh = np.zeros((len(c_sh), len(deform_names)), dtype=np.float64)
    # 足首上端だけ lower_leg と少しブレンドし、本体は foot と toes
    W_tr = transfer_weights(src_co, src_tris, W_src, c_sh)
    keep_idx = [deform_names.index('foot' + s), deform_names.index('toes' + s), deform_names.index('lower_leg' + s)]
    for ki in keep_idx:
        W_sh[:, ki] = W_tr[:, ki]
    # 靴底〜甲はしっかり foot/toes に
    low_m = c_sh[:, 2] < 0.065
    W_sh[low_m, deform_names.index('lower_leg' + s)] = 0.0
    s_sum = W_sh.sum(1)
    W_sh[s_sum < 1e-5, deform_names.index('foot' + s)] = 1.0
    W_sh = smooth_weights(o_sh, W_sh, it=2)
    W_sh, _ = limit4(W_sh)
    bind_mesh_to_arm(shoe_nm, W_sh, deform_names)

# 4) 下の服（ショートパンツ：腰帯上端はhips固定で形崩れ防止、裾は左右ももへ滑らかに追従）
o_bot = bpy.data.objects['下の服']; c_bot = wco(o_bot)
W_bot = transfer_weights(src_co, src_tris, W_src, c_bot)
for s in ('.L', '.R'):
    W_bot = _fold(W_bot, deform_names, lambda n, s=s: n.endswith(s) and (n.startswith(FINGER) or 'arm' in n or 'hand' in n or 'shoulder' in n or 'lower_leg' in n or 'foot' in n or 'toes' in n), 'hips')
belt_f = _ramp((c_bot[:, 2] - (c_bot[:, 2].max() - 0.06)) / 0.045)
jh_b = deform_names.index('hips')
for s in ('.L', '.R'):
    jl_b = deform_names.index('upper_leg' + s)
    W_bot[:, jh_b] += W_bot[:, jl_b] * belt_f
    W_bot[:, jl_b] *= (1.0 - belt_f)
W_bot = smooth_weights(o_bot, W_bot, it=6, lam=0.55)
W_bot, _ = limit4(W_bot)
bind_mesh_to_arm('下の服', W_bot, deform_names)

# 5) 上の服（長袖ラグラン：肘と肩の折れジワが出ないよう強めに平滑化）
o_top = bpy.data.objects['上の服']; c_top = wco(o_top)
W_top = transfer_weights(src_co, src_tris, W_src, c_top)
for s in ('.L', '.R'):
    W_top = _fold(W_top, deform_names, lambda n, s=s: n.endswith(s) and (n.startswith(FINGER) or n == 'hand' + s), 'lower_arm' + s)
W_top = _fold(W_top, deform_names, lambda n: n in ('head', 'neck'), 'upperChest')
g_front = (1.0 - _ramp((c_top[:, 1] + 0.01) / 0.06)) * 0.30
jh = deform_names.index('hips')
for s in ('.L', '.R'):
    jl = deform_names.index('upper_leg' + s)
    W_top[:, jh] += W_top[:, jl] * (1.0 - g_front)
    W_top[:, jl] *= g_front
W_top = smooth_weights(o_top, W_top, it=9, lam=0.55)
W_top, _ = limit4(W_top)
bind_mesh_to_arm('上の服', W_top, deform_names)

# 6) 顔の部品（head 100%）
o_face = bpy.data.objects['顔の部品']
W_face = np.zeros((len(o_face.data.vertices), len(deform_names)), dtype=np.float64)
W_face[:, deform_names.index('head')] = 1.0
bind_mesh_to_arm('顔の部品', W_face, deform_names)

# 一時素体を削除
bpy.data.objects.remove(tmp, do_unlink=True)

# ---------- 3. ゆれ物（髪の毛先12列×2節 ＋ 上の服すそ4列×1節 ＝ 16列・28節・当たり判定4個） ----------
o_hair = bpy.data.objects['髪']; c_hair = wco(o_hair)
hc_xy = np.array([0.0, hm['skull_cy']])
ang_h = np.arctan2(c_hair[:, 1] - hc_xy[1], c_hair[:, 0] - hc_xy[0])

N_HAIR = 12
z_h_top = hm['top_z'] - 0.10   # ~1.45
z_h_mid = hm['neck_z'] + 0.06  # ~1.37
z_h_bot = float(c_hair[:, 2].min()) + 0.015  # ~1.31

def sector_radius(co_pts, angs, center_xy, th, z, dz=0.025, da=math.radians(18)):
    d = np.abs((angs - th + np.pi) % (2 * np.pi) - np.pi)
    for _ in range(10):
        m = (d < da) & (np.abs(co_pts[:, 2] - z) < dz)
        if m.sum() >= 4:
            return float(np.quantile(np.hypot(co_pts[m, 0] - center_xy[0], co_pts[m, 1] - center_xy[1]), 0.85))
        dz *= 1.35; da *= 1.35
    return 0.095

spring_bones_def = {}
hair_chains = []
for i in range(N_HAIR):
    th = -math.pi + (2 * math.pi) * i / N_HAIR
    pts = []
    for z in (z_h_top, z_h_mid, z_h_bot):
        r = sector_radius(c_hair, ang_h, hc_xy, th, z) * 0.95
        pts.append(Vector((hc_xy[0] + r * math.cos(th), hc_xy[1] + r * math.sin(th), z)))
    b1, b2 = f'hair_{i:02d}_1', f'hair_{i:02d}_2'
    spring_bones_def[b1] = (pts[0], pts[1], 'head')
    spring_bones_def[b2] = (pts[1], pts[2], b1)
    hair_chains.append([b1, b2])

# すそ4列（左前・右前・左後・右後）
N_SUSO = 4
body_top_mask = (np.abs(c_top[:, 0]) < 0.19) & (c_top[:, 2] < crotch_z + 0.22)
c_top_hem = c_top[body_top_mask]
ang_t = np.arctan2(c_top_hem[:, 1], c_top_hem[:, 0])
z_s_top = float(c_top[:, 2].min()) + 0.10
z_s_bot = float(c_top[:, 2].min()) + 0.01
suso_chains = []
suso_angles = []
for i in range(N_SUSO):
    th = -math.pi * 0.75 + (2 * math.pi) * i / N_SUSO
    suso_angles.append(th)
    r1 = sector_radius(c_top_hem, ang_t, (0.0, 0.0), th, z_s_top) * 0.97
    r2 = sector_radius(c_top_hem, ang_t, (0.0, 0.0), th, z_s_bot) * 0.97
    p1 = Vector((r1 * math.cos(th), r1 * math.sin(th), z_s_top))
    p2 = Vector((r2 * math.cos(th), r2 * math.sin(th), z_s_bot))
    bn = f'suso_{i:02d}_1'
    spring_bones_def[bn] = (p1, p2, 'hips')
    suso_chains.append([bn])

# ゆれ骨＋末端(_end)ボーンをArmatureへ追加
bpy.ops.object.select_all(action='DESELECT')
arm.select_set(True); bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode='EDIT')
eb = arm.data.edit_bones
for bn, (h_pt, t_pt, par_nm) in spring_bones_def.items():
    b = eb.new(bn)
    b.head = h_pt; b.tail = t_pt
    b.parent = eb[par_nm]
    b.use_connect = False; b.use_deform = True
for ch in hair_chains + suso_chains:
    last = eb[ch[-1]]
    eb_end = eb.new(ch[-1] + '_end')
    d_vec = (last.tail - last.head).normalized()
    eb_end.head = last.tail.copy()
    eb_end.tail = last.tail + d_vec * 0.02
    eb_end.parent = last
    eb_end.use_connect = False; eb_end.use_deform = False
bpy.ops.object.mode_set(mode='OBJECT')

# 髪のウェイト（頭頂はhead、毛先は12列のhairボーンへ滑らかに分配。顔前の短い前髪は揺れを控えめに）
hair_bnames = ['head'] + [bn for ch in hair_chains for bn in ch]
W_hair = np.zeros((len(c_hair), len(hair_bnames)), dtype=np.float64)
dyn_h = 1.0 - _ramp((c_hair[:, 2] - (z_h_mid - 0.01)) / (z_h_top - z_h_mid + 0.02))
# 顔正面の前髪は目にかぶりすぎないよう揺れ率を半分に抑える
front_bang = _ramp((-0.04 - c_hair[:, 1]) / 0.04) * (1.0 - _ramp((np.abs(c_hair[:, 0]) - 0.04) / 0.04))
dyn_h *= (1.0 - 0.55 * front_bang)
w2_h = (1.0 - _ramp((c_hair[:, 2] - z_h_bot) / max(z_h_mid - z_h_bot, 0.02))) * dyn_h
w1_h = dyn_h - w2_h
W_hair[:, 0] = 1.0 - dyn_h

f_sec = ((ang_h + math.pi) / (2 * math.pi)) * N_HAIR
i0 = np.floor(f_sec).astype(int) % N_HAIR
i1 = (i0 + 1) % N_HAIR
fr = f_sec - np.floor(f_sec)
for i in range(N_HAIR):
    w_ang = np.where(i0 == i, 1.0 - fr, 0.0) + np.where(i1 == i, fr, 0.0)
    W_hair[:, 1 + 2 * i] = w_ang * w1_h
    W_hair[:, 1 + 2 * i + 1] = w_ang * w2_h
W_hair, _ = limit4(W_hair)
bind_mesh_to_arm('髪', W_hair, hair_bnames)

# 上の服のすそにもすそゆれ骨を少しブレンド
top_all_names = deform_names + [ch[0] for ch in suso_chains]
W_top_ext = np.zeros((len(c_top), len(top_all_names)), dtype=np.float64)
W_top_ext[:, :len(deform_names)] = W_top
dyn_s = np.where(body_top_mask, (1.0 - _ramp((c_top[:, 2] - z_s_bot) / max(z_s_top - z_s_bot, 0.02))) * 0.45, 0.0)
W_top_ext[:, :len(deform_names)] *= (1.0 - dyn_s)[:, None]
ang_top_all = np.arctan2(c_top[:, 1], c_top[:, 0])
f_s = (((ang_top_all + math.pi * 0.75) % (2 * math.pi)) / (2 * math.pi)) * N_SUSO
si0 = np.floor(f_s).astype(int) % N_SUSO
si1 = (si0 + 1) % N_SUSO
sfr = f_s - np.floor(f_s)
for i in range(N_SUSO):
    w_ang = np.where(si0 == i, 1.0 - sfr, 0.0) + np.where(si1 == i, sfr, 0.0)
    W_top_ext[:, len(deform_names) + i] = w_ang * dyn_s
W_top_ext, _ = limit4(W_top_ext)
bind_mesh_to_arm('上の服', W_top_ext, top_all_names)

# VRM 1.0 SpringBone & Colliders 設定
sb = arm.data.vrm_addon_extension.spring_bone1
sb.colliders.clear(); sb.collider_groups.clear(); sb.springs.clear()
arm.data.pose_position = 'REST'; bpy.context.view_layer.update()

collider_defs = [
    ('頭', 'head', Vector((0.0, hm['skull_cy'], (hm['chin_z'] + hm['top_z']) * 0.5)), 0.088),
    ('首', 'neck', Vector((0.0, 0.0, hm['neck_z'])), 0.045),
    ('胸', 'upperChest', Vector((0.0, 0.0, hm['neck_z'] - 0.10)), 0.085),
    ('腰', 'hips', Vector((0.0, 0.0, crotch_z + 0.08)), 0.095),
]
cg_idx = {}
for cname, bname, world_pos, rad in collider_defs:
    bpy.ops.vrm.add_spring_bone1_collider(armature_object_name=arm.name)
    col = sb.colliders[-1]
    col.node.bone_name = bname
    col.shape_type = 'Sphere'
    bpy.context.view_layer.update()
    if col.bpy_object:
        col.bpy_object.name = '当たり_' + cname
        mw = col.bpy_object.matrix_world.copy()
        mw.translation = world_pos
        col.bpy_object.matrix_world = mw
    col.shape.sphere.radius = rad
    bpy.ops.vrm.add_spring_bone1_collider_group(armature_object_name=arm.name)
    grp = sb.collider_groups[-1]; grp.vrm_name = cname
    gidx = len(sb.collider_groups) - 1; cg_idx[cname] = gidx
    bpy.ops.vrm.add_spring_bone1_collider_group_collider(armature_object_name=arm.name, collider_group_index=gidx)
    grp.colliders[-1].collider_uuid = col.uuid
    if col.bpy_object: grp.colliders[-1].name = col.bpy_object.name

for ch in hair_chains:
    bpy.ops.vrm.add_spring_bone1_spring(armature_object_name=arm.name)
    sp = sb.springs[-1]; si = len(sb.springs) - 1
    sp.vrm_name = ch[0].rsplit('_', 1)[0]
    for jn in ch + [ch[-1] + '_end']:
        bpy.ops.vrm.add_spring_bone1_spring_joint(armature_object_name=arm.name, spring_index=si)
        jt = sp.joints[-1]
        jt.node.bone_name = jn; jt.stiffness = 2.0; jt.gravity_power = 0.05; jt.drag_force = 0.40; jt.hit_radius = 0.012
    for ck in ('頭', '首', '胸'):
        bpy.ops.vrm.add_spring_bone1_spring_collider_group(armature_object_name=arm.name, spring_index=si)
        sp.collider_groups[-1].collider_group_uuid = sb.collider_groups[cg_idx[ck]].uuid

for ch in suso_chains:
    bpy.ops.vrm.add_spring_bone1_spring(armature_object_name=arm.name)
    sp = sb.springs[-1]; si = len(sb.springs) - 1
    sp.vrm_name = ch[0].rsplit('_', 1)[0]
    for jn in ch + [ch[-1] + '_end']:
        bpy.ops.vrm.add_spring_bone1_spring_joint(armature_object_name=arm.name, spring_index=si)
        jt = sp.joints[-1]
        jt.node.bone_name = jn; jt.stiffness = 1.8; jt.gravity_power = 0.15; jt.drag_force = 0.40; jt.hit_radius = 0.012
    bpy.ops.vrm.add_spring_bone1_spring_collider_group(armature_object_name=arm.name, spring_index=si)
    sp.collider_groups[-1].collider_group_uuid = sb.collider_groups[cg_idx['腰']].uuid

arm.data.pose_position = 'POSE'

# ---------- 4. VRM 1.0 標準表情18個 ＋ アイリ互換カスタム表情20個 ＋ メタデータ ----------
v1 = arm.data.vrm_addon_extension.vrm1
preset = v1.expressions.preset

PRESET_BINDS = {
    'neutral':     ({'neutral_hold': 1.0}, False),
    'happy':       ({'smile_L': 1.0, 'smile_R': 1.0, 'brow_happy': 1.0, 'mouth_happy': 1.0}, True),
    'angry':       ({'angry_eye_L': 1.0, 'angry_eye_R': 1.0, 'brow_angry': 1.0, 'mouth_angry': 1.0}, True),
    'sad':         ({'sad_eye_L': 1.0, 'sad_eye_R': 1.0, 'brow_sad': 1.0, 'mouth_sad': 1.0}, True),
    'relaxed':     ({'jito_L': 1.0, 'jito_R': 1.0, 'mouth_happy': 1.0}, True),
    'surprised':   ({'wide_L': 1.0, 'wide_R': 1.0, 'brow_up': 1.0, 'mouth_surprised': 1.0}, True),
    'aa':          ({'aa': 1.0}, True),
    'ih':          ({'ih': 1.0}, True),
    'ou':          ({'ou': 1.0}, True),
    'ee':          ({'ee': 1.0}, True),
    'oh':          ({'oh': 1.0}, True),
    'blink':       ({'blink_L': 1.0, 'blink_R': 1.0}, True),
    'blink_left':  ({'blink_L': 1.0}, True),
    'blink_right': ({'blink_R': 1.0}, True),
    'look_up':     ({'lookUp': 1.0}, False),
    'look_down':   ({'lookDown': 1.0}, False),
    'look_left':   ({'lookLeft': 1.0}, False),
    'look_right':  ({'lookRight': 1.0}, False),
}

for prop_nm, (binds, is_bin) in PRESET_BINDS.items():
    ex_obj = getattr(preset, prop_nm)
    ex_obj.morph_target_binds.clear()
    ex_obj.is_binary = is_bin
    for sk_nm, w_val in binds.items():
        b = ex_obj.morph_target_binds.add()
        b.node.mesh_object_name = '顔の部品'
        b.index = sk_nm
        b.weight = w_val

# アイリの基準.json に揃えたカスタム表情20個
CUSTOM_BINDS = {
    'angry_eye':       {'angry_eye_L': 1.0, 'angry_eye_R': 1.0},
    'angry_mouth':     {'mouth_angry': 1.0},
    'blush':           {'neutral_hold': 1.0},
    'brow_angry':      {'brow_angry': 1.0},
    'brow_happy':      {'brow_happy': 1.0},
    'brow_relaxed':    {'brow_happy': 1.0},
    'brow_sad':        {'brow_sad': 1.0},
    'brow_surprised':  {'brow_up': 1.0},
    'halfLidded':      {'jito_L': 1.0, 'jito_R': 1.0},
    'happy_eye':       {'smile_L': 1.0, 'smile_R': 1.0},
    'happy_mouth':     {'mouth_happy': 1.0},
    'relaxed_eye':     {'jito_L': 1.0, 'jito_R': 1.0},
    'relaxed_mouth':   {'mouth_happy': 1.0},
    'sad_eye':         {'sad_eye_L': 1.0, 'sad_eye_R': 1.0},
    'sad_mouth':       {'mouth_sad': 1.0},
    'smileEyes':       {'smile_L': 1.0, 'smile_R': 1.0},
    'surprised_eye':   {'wide_L': 1.0, 'wide_R': 1.0},
    'surprised_mouth': {'mouth_surprised': 1.0},
    'tongueOut':       {'aa': 1.0},
    'toothySmile':     {'ih': 1.0},
}
v1.expressions.custom.clear()
for cname, binds in CUSTOM_BINDS.items():
    bpy.ops.vrm.add_vrm1_expressions_custom_expression(armature_object_name=arm.name, custom_expression_name=cname)
    ce = v1.expressions.custom[-1]
    ce.custom_name = cname
    ce.is_binary = True
    for sk_nm, w_val in binds.items():
        b = ce.morph_target_binds.add()
        b.node.mesh_object_name = '顔の部品'
        b.index = sk_nm
        b.weight = w_val

v1.look_at.type = 'expression'
for r in (v1.look_at.range_map_horizontal_inner, v1.look_at.range_map_horizontal_outer,
          v1.look_at.range_map_vertical_down, v1.look_at.range_map_vertical_up):
    r.input_max_value = 25.0
    r.output_scale = 0.8

# メタデータ設定（アイリの基準.json 準拠）
meta = v1.meta
meta.vrm_name = '候補A / 量産実証2体目'
meta.version = '1.0'
meta.authors.clear()
au = meta.authors.add(); au.value = '__CHARAKIT_REVIEW__'
meta.avatar_permission = 'onlyAuthor'
meta.commercial_usage = 'personalNonProfit'
meta.allow_redistribution = False
meta.modification = 'prohibited'
meta.allow_excessively_violent_usage = False
meta.allow_excessively_sexual_usage = False
meta.credit_notation = 'required'
thumb_path = os.path.join(WORK, '記録/検品/顔/00_顔つき_正面.png')
if os.path.exists(thumb_path):
    meta.thumbnail_image = load_image(thumb_path, name='vrm_thumb')

# ---------- 5. 保存 ＆ VRM 1.0 書き出し ----------
blend_out = os.path.join(WORK, '04_組み立て/ryousan_06_骨とゆれとVRM.blend')
bpy.ops.wm.save_as_mainfile(filepath=blend_out)

vrm_dir = os.path.join(WORK, '05_VRM')
os.makedirs(vrm_dir, exist_ok=True)
vrm_out = os.path.join(vrm_dir, '候補A_量産実証2体目.vrm')

bpy.ops.object.select_all(action='DESELECT')
for nm in EXPORT_MESHES:
    o = bpy.data.objects[nm]
    o.hide_set(False); o.select_set(True)
arm.hide_set(False); arm.select_set(True)
bpy.context.view_layer.objects.active = arm

res = bpy.ops.export_scene.vrm(
    filepath=vrm_out,
    export_only_selections=True,
    armature_object_name=arm.name,
    ignore_warning=True,
)
print('VRM_EXPORT_RESULT:', res, 'SIZE_MB:', round(os.path.getsize(vrm_out) / 1e6, 2))

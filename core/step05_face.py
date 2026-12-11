import bpy, os, json, math, addon_utils
import numpy as np
import bmesh
from mathutils import Vector

KIT_LIB = os.environ.get('VRM_RYOUSAN_LIB', os.path.join(os.path.dirname(__file__), 'ryousan_lib.py'))
WORK = os.environ.get('VRM_WORK_DIR', './work/character_run')
exec(open(KIT_LIB).read())

# VRM addon を preferences 付きで有効化
for m in addon_utils.modules():
    if 'vrm' in m.__name__.lower():
        addon_utils.enable(m.__name__, default_set=True, persistent=False)
        break

ACTIVE_MESHES = {'素体', '髪', '上の服', '下の服', '靴下', '靴_左', '靴_右', '顔の部品'}
for o in bpy.data.objects:
    if o.type == 'MESH' and o.name not in ACTIVE_MESHES:
        o.hide_set(True)
        o.hide_render = True

def head_islands_fixed(body, max_verts=1000):
    o = bpy.data.objects[body]; hm = head_measure(body); M = o.matrix_world
    bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table(); seen = set(); isl = []
    for v in bm.verts:
        if v.index in seen: continue
        st = [v]; seen.add(v.index); ids = []
        while st:
            u = st.pop(); ids.append(u.index)
            for e in u.link_edges:
                w = e.other_vert(u)
                if w.index not in seen: seen.add(w.index); st.append(w)
        if len(ids) >= max_verts: continue
        co = np.array([(M @ bm.verts[i].co)[:] for i in ids])
        if co[:, 2].min() > hm['neck_z']: isl.append((co.min(0), co.max(0), ids))
    bm.free()
    out = {}; side, mid = [], []
    for item in isl:
        if abs((item[0][0] + item[1][0]) / 2) > 0.005: side.append(item)
        else: mid.append(item)
    if mid: out['口'] = min(mid, key=lambda i: i[0][2])
    L = sorted([i for i in side if i[0][0] + i[1][0] > 0], key=lambda i: -len(i[2]))
    R = sorted([i for i in side if i[0][0] + i[1][0] < 0], key=lambda i: -len(i[2]))
    if L: out['目_左'] = L[0]
    if R: out['目_右'] = R[0]
    if len(L) > 1: out['まゆ_左'] = L[1]
    if len(R) > 1: out['まゆ_右'] = R[1]
    return out

def clean_and_fill_head_surface(body):
    """素体の頭から立体の目・まゆ・口の島を消し、頭にある穴（アイソケット等）を閉じて滑らかな顔の曲面にする。"""
    hm = head_measure(body)
    isl = head_islands_fixed(body)
    o = bpy.data.objects[body]
    ids = set(i for v in isl.values() for i in v[2])
    bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table()
    if ids:
        bmesh.ops.delete(bm, geom=[bm.verts[i] for i in ids], context='VERTS')
    bm.verts.ensure_lookup_table(); bm.edges.ensure_lookup_table()
    # 頭(z > neck_z + 0.01)の境界辺（穴）を塞いで細かく割り、周囲の曲面に馴染ませる
    z_cut = hm['neck_z'] + 0.012
    b_edges = [e for e in bm.edges if len(e.link_faces) == 1 and e.verts[0].co.z > z_cut and e.verts[1].co.z > z_cut]
    filled_verts = set()
    if b_edges:
        for e in b_edges:
            filled_verts.add(e.verts[0]); filled_verts.add(e.verts[1])
        res = bmesh.ops.holes_fill(bm, edges=b_edges, sides=200)
        new_faces = res.get('faces', [])
        if new_faces:
            # 大きなNゴンを三角化して細分化し、ラプラシアン平滑化で顔の丸みに合わせる
            tri = bmesh.ops.triangulate(bm, faces=new_faces)
            tfaces = tri.get('faces', [])
            inner_edges = list({e for f in tfaces for e in f.edges if e not in b_edges})
            if inner_edges:
                sub = bmesh.ops.subdivide_edges(bm, edges=inner_edges, cuts=2, use_grid_fill=True)
                for g in sub.get('geom', []):
                    if isinstance(g, bmesh.types.BMVert):
                        filled_verts.add(g)
            for f in bm.faces:
                f.material_index = 0
                f.smooth = True
    # 目のくぼみも含め、顔前面の深い凹み頂点と埋めた頂点をラプラシアン反復で滑らかにする
    bm.verts.ensure_lookup_table()
    smooth_targets = set(filled_verts)
    for key in ('目_左', '目_右', '口'):
        if key in isl:
            lo_b, hi_b, _ = isl[key]
            for v in bm.verts:
                if (lo_b[0]-0.008 <= v.co.x <= hi_b[0]+0.008 and
                    lo_b[2]-0.008 <= v.co.z <= hi_b[2]+0.008 and v.co.y < 0.0):
                    smooth_targets.add(v)
    # 境界でないターゲット頂点だけ平均化
    target_list = [v for v in smooth_targets if v.is_valid and not v.is_boundary]
    for _ in range(18):
        nxt = {}
        for v in target_list:
            nbs = [e.other_vert(v).co for e in v.link_edges]
            if nbs:
                avg = sum(nbs, Vector((0,0,0))) / len(nbs)
                nxt[v] = v.co.lerp(avg, 0.65)
        for v, pos in nxt.items():
            v.co = pos
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    rem_holes = sum(1 for e in bm.edges if len(e.link_faces) == 1 and e.verts[0].co.z > z_cut)
    bm.to_mesh(o.data); bm.free(); o.data.update()
    return {'removed_island_verts': len(ids), 'filled_boundary_edges': len(b_edges), 'remaining_head_holes': rem_holes}

# えり元の白い裏返り/浮き確認: 上の服のえり上端(z > 1.285, |x| < 0.075)で首から浮きすぎた銀色影面を滑らかに整える
top_obj = bpy.data.objects['上の服']
for m in top_obj.data.materials:
    if m and hasattr(m, 'vrm_addon_extension'):
        # EEVEEのスペキュラ反射（銀色のテカリ）を消してトゥーン表示と一致させる
        if m.use_nodes:
            for nd in m.node_tree.nodes:
                if nd.type == 'BSDF_PRINCIPLED':
                    if 'Roughness' in nd.inputs: nd.inputs['Roughness'].default_value = 1.0
                    if 'Specular IOR Level' in nd.inputs: nd.inputs['Specular IOR Level'].default_value = 0.0
for nm in ('素体', '髪', '下の服', '靴_左', '靴_右', '靴下'):
    ob = bpy.data.objects[nm]
    for m in ob.data.materials:
        if m and m.use_nodes:
            for nd in m.node_tree.nodes:
                if nd.type == 'BSDF_PRINCIPLED':
                    if 'Roughness' in nd.inputs: nd.inputs['Roughness'].default_value = 1.0
                    if 'Specular IOR Level' in nd.inputs: nd.inputs['Specular IOR Level'].default_value = 0.0

def build_face_vrm(body, body_full, layout_json, atlas_dir, cell=0.0022, depth0=0.0016, layer_step=0.0004, hide_depth=0.030, name='顔の部品'):
    lay = json.load(open(layout_json))
    isl = head_islands_fixed(body_full)
    clean_stat = clean_and_fill_head_surface(body)
    print('CLEAN_HEAD:', clean_stat)
    tree, _ = _bvh(bpy.data.objects[body])

    c = lambda k: (isl[k][0] + isl[k][1]) / 2
    eL, eR, mo = c('目_左'), c('目_右'), c('口'); pe = lay['目印px']
    sx = float((eL[0] - eR[0]) / (pe['目_左'][0] - pe['目_右'][0]))
    ex_px = (pe['目_左'][0] + pe['目_右'][0]) / 2.0
    ey_px = (pe['目_左'][1] + pe['目_右'][1]) / 2.0
    ez = float((eL[2] + eR[2]) / 2.0)
    sz = float((ez - mo[2]) / (pe['口'][1] - ey_px))
    X = lambda px: (px - ex_px) * sx
    Z = lambda py: ez - (py - ey_px) * sz

    def skin_grid(x0, x1, z0, z1):
        nx = max(2, int(round((x1 - x0) / cell)))
        nz = max(2, int(round((z1 - z0) / cell)))
        ys = np.full((nz + 1, nx + 1), np.nan)
        for j in range(nz + 1):
            for i in range(nx + 1):
                x = x0 + (x1 - x0) * i / nx
                z = z1 - (z1 - z0) * j / nz
                best = None
                for ox, oz in ((0,0), (0.0025,0), (-0.0025,0), (0,0.0025), (0,-0.0025)):
                    h = tree.ray_cast(Vector((x + ox, -1.0, z + oz)), Vector((0, 1, 0)), 3.0)
                    if h[0] is not None and (best is None or h[0].y < best):
                        best = h[0].y
                if best is not None:
                    ys[j, i] = best
        if np.isnan(ys).all():
            raise RuntimeError(f'顔の肌に光線が当たらない')
        ys = np.where(np.isnan(ys), np.nanmin(ys), ys)
        # 凸面を絶対に奥へ引っ込めないよう np.minimum で手前側包絡面をとる
        for _ in range(3):
            p = np.pad(ys, 1, mode='edge')
            avg = (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:] + 4 * ys) / 8.0
            ys = np.minimum(ys, avg)
        return nx, nz, ys

    def skin_y_pt(x, z, fallback_y):
        best = None
        for ox, oz in ((0,0), (0.0025,0), (-0.0025,0), (0,0.0025), (0,-0.0025)):
            h = tree.ray_cast(Vector((x + ox, -1.0, z + oz)), Vector((0, 1, 0)), 3.0)
            if h[0] is not None and (best is None or h[0].y < best):
                best = h[0].y
        return best if best is not None else fallback_y

    mat_defs = [
        ('顔_目_地', '目_地.png', 0),
        ('顔_目_黒目', '目_黒目.png', 1),
        ('顔_目_まつ毛', '目_まつ毛.png', 2),
        ('顔_口', '口.png', 2),
        ('顔_まゆ', 'まゆ.png', 3),
    ]
    mats = []
    mat_idx_map = {}
    for mi, (mname, png, q) in enumerate(mat_defs):
        im = load_image(os.path.join(atlas_dir, png), name=mname)
        m = mtoon(mname, image=im, shade=1.0, alpha='BLEND', double=True, queue=q)
        m.vrm_addon_extension.mtoon1.extensions.vrmc_materials_mtoon.transparent_with_z_write = False
        mats.append(m)
        mat_idx_map[mname] = mi

    cards_spec = []
    for side_tag, bkey, row in (('L', '目_左', 0), ('R', '目_右', 1)):
        for c_idx in range(7):
            cards_spec.append((f'eye_{side_tag}_{c_idx}', bkey, '顔_目_地', c_idx, 7, row, 2, 0 if c_idx==0 else 2, c_idx==0))
        cards_spec.append((f'iris_{side_tag}', bkey, '顔_目_黒目', 0, 7, row, 2, 1, True))
        cards_spec.append((f'lash_{side_tag}', bkey, '顔_目_まつ毛', 0, 7, row, 2, 2, True))
    for c_idx in range(5):
        cards_spec.append((f'brow_{c_idx}', 'まゆ', '顔_まゆ', c_idx, 5, 0, 1, 3, c_idx==0))
    for c_idx in range(10):
        cards_spec.append((f'mouth_{c_idx}', '口', '顔_口', c_idx, 10, 0, 1, 2, c_idx==0))

    grid_cache = {}
    verts, faces, uvs, fm = [], [], [], []
    card_v_ranges = {}
    v_skin_y = []
    v_front_y = []

    for cid, bkey, mname, c_idx, N, row, rows, lyr, vis in cards_spec:
        if bkey not in grid_cache:
            b = lay['四角px'][bkey]
            x0, x1, z1, z0 = X(b[0]), X(b[2]), Z(b[1]), Z(b[3])
            nx, nz, ys = skin_grid(x0, x1, z0, z1)
            grid_cache[bkey] = (x0, x1, z0, z1, nx, nz, ys)
        x0, x1, z0, z1, nx, nz, ys = grid_cache[bkey]
        base = len(verts)
        f_off = -(depth0 + lyr * layer_step)
        for j in range(nz + 1):
            for i in range(nx + 1):
                x = x0 + (x1 - x0) * i / nx
                z = z1 - (z1 - z0) * j / nz
                sy = float(ys[j, i])
                fy = sy + f_off
                y_init = fy if vis else (sy + hide_depth)
                verts.append((x, y_init, z))
                v_skin_y.append(sy)
                v_front_y.append(fy)
                u = (c_idx + i / nx) / N
                v = 1.0 - (row + j / nz) / rows
                uvs.append((u, v))
        mi = mat_idx_map[mname]
        for j in range(nz):
            for i in range(nx):
                a = base + j * (nx + 1) + i
                faces.append((a, a + nx + 1, a + nx + 2, a + 1))
                fm.append(mi)
        card_v_ranges[cid] = (base, len(verts), f_off)

    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    if name in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    for m in mats:
        me.materials.append(m)
    uv_layer = me.uv_layers.new(name='絵')
    for p in me.polygons:
        p.material_index = fm[p.index]
        p.use_smooth = True
        for li in p.loop_indices:
            uv_layer.data[li].uv = uvs[me.loops[li].vertex_index]

    basis_co = np.array(verts, dtype=np.float64)
    v_skin_y = np.array(v_skin_y, dtype=np.float64)
    v_front_y = np.array(v_front_y, dtype=np.float64)

    o.shape_key_add(name='Basis')

    def add_swap_key(kname, show_cards, hide_cards):
        kb = o.shape_key_add(name=kname, from_mix=False)
        co = basis_co.copy()
        for hc in hide_cards:
            s, e, _ = card_v_ranges[hc]
            co[s:e, 1] = v_skin_y[s:e] + hide_depth
        for sc_id in show_cards:
            s, e, _ = card_v_ranges[sc_id]
            co[s:e, 1] = v_front_y[s:e]
        kb.data.foreach_set('co', co.ravel().astype(np.float32))
        kb.value = 0.0
        return kb

    eye_key_names = [(1, 'blink'), (2, 'smile'), (3, 'wide'), (4, 'jito'), (5, 'angry_eye'), (6, 'sad_eye')]
    for side_tag in ('L', 'R'):
        open_set = [f'eye_{side_tag}_0', f'iris_{side_tag}', f'lash_{side_tag}']
        for c_idx, prefix in eye_key_names:
            add_swap_key(f'{prefix}_{side_tag}', [f'eye_{side_tag}_{c_idx}'], open_set)

    for c_idx, kname in ((1, 'brow_up'), (2, 'brow_angry'), (3, 'brow_sad'), (4, 'brow_happy')):
        add_swap_key(kname, [f'brow_{c_idx}'], ['brow_0'])

    mouth_keys = [
        (1, 'mouth_happy'), (2, 'mouth_surprised'), (3, 'mouth_angry'), (4, 'mouth_sad'),
        (5, 'aa'), (6, 'ih'), (7, 'ou'), (8, 'ee'), (9, 'oh')
    ]
    for c_idx, kname in mouth_keys:
        add_swap_key(kname, [f'mouth_{c_idx}'], ['mouth_0'])

    eye_w = grid_cache['目_左'][1] - grid_cache['目_左'][0]
    eye_h = grid_cache['目_左'][3] - grid_cache['目_左'][2]
    dx_look = eye_w * 0.11
    dz_look = eye_h * 0.09
    for kname, dx, dz in (('lookLeft', dx_look, 0.0), ('lookRight', -dx_look, 0.0), ('lookUp', 0.0, dz_look), ('lookDown', 0.0, -dz_look)):
        kb = o.shape_key_add(name=kname, from_mix=False)
        co = basis_co.copy()
        for side_tag in ('L', 'R'):
            s, e, f_off = card_v_ranges[f'iris_{side_tag}']
            for vi in range(s, e):
                nx_pt = co[vi, 0] + dx
                nz_pt = co[vi, 2] + dz
                sy_new = min(skin_y_pt(nx_pt, nz_pt, v_skin_y[vi]), v_skin_y[vi])
                co[vi] = (nx_pt, sy_new + f_off, nz_pt)
        kb.data.foreach_set('co', co.ravel().astype(np.float32))
        kb.value = 0.0

    kb_n = o.shape_key_add(name='neutral_hold', from_mix=False)
    co_n = basis_co.copy()
    s0, e0, _ = card_v_ranges['brow_0']
    co_n[s0:e0, 1] -= 0.00002
    kb_n.data.foreach_set('co', co_n.ravel().astype(np.float32))
    kb_n.value = 0.0

    o.active_shape_key_index = 0
    me.update()
    bpy.context.view_layer.update()
    return {'clean': clean_stat, 'verts': len(verts), 'faces': len(faces)}

info = build_face_vrm(
    body='素体',
    body_full='素体_元',
    layout_json=os.path.join(WORK, '04_組み立て/顔の絵/顔の配置.json'),
    atlas_dir=os.path.join(WORK, '04_組み立て/顔の絵'),
)
print('FACE_BUILT_V2:', json.dumps(info, ensure_ascii=False))

show_objs = ['素体', '髪', '上の服', '下の服', '靴下', '靴_左', '靴_右', '顔の部品']
hm = head_measure('素体_元')
head_box = ([-0.14, -0.14, hm['neck_z'] - 0.04], [0.14, 0.14, hm['top_z'] + 0.03])
chk_dir = os.path.join(WORK, '記録/検品/顔')

face_obj = bpy.data.objects['顔の部品']
kb = face_obj.data.shape_keys.key_blocks
test_exprs = [
    ('01_ふつう', {}),
    ('02_まばたき', {'blink_L': 1, 'blink_R': 1}),
    ('03_笑顔', {'smile_L': 1, 'smile_R': 1, 'brow_happy': 1, 'mouth_happy': 1}),
    ('04_怒り', {'angry_eye_L': 1, 'angry_eye_R': 1, 'brow_angry': 1, 'mouth_angry': 1}),
    ('05_困り', {'sad_eye_L': 1, 'sad_eye_R': 1, 'brow_sad': 1, 'mouth_sad': 1}),
    ('06_おどろき', {'wide_L': 1, 'wide_R': 1, 'brow_up': 1, 'mouth_surprised': 1}),
    ('07_じと目_あ', {'jito_L': 1, 'jito_R': 1, 'aa': 1}),
    ('08_視線左_お', {'lookLeft': 1, 'oh': 1}),
]
for tag, st in test_exprs:
    for k in kb[1:]:
        k.value = st.get(k.name, 0.0)
    bpy.context.view_layer.update()
    render_views(show_objs, chk_dir, tag, views=('正面',), res=(540, 540), box=head_box, shading='eevee', pad=1.02)

for k in kb[1:]:
    k.value = 0.0
bpy.context.view_layer.update()
render_views(show_objs, chk_dir, '00_顔つき', views=('正面', '左'), res=(640, 640), box=head_box, shading='eevee', pad=1.05)

out_blend = os.path.join(WORK, '04_組み立て/ryousan_05_顔.blend')
bpy.ops.wm.save_as_mainfile(filepath=out_blend)
print('V2_OK')

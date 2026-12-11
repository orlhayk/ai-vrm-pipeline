# 量産ライブラリ（どのキャラでも使う Blender の道具）。Blender の中で exec(open(このファイル).read()) して使う。
# 決まり: キャラごとの値（名前・高さ・パス）はここに書かない。呼ぶ側が引数か設定(JSON)で渡す。
# 向き: 正面は -Y、上は +Z、キャラの左手は +X。単位は m。
import bpy, os, json, math
import numpy as np
from mathutils import Vector, Matrix


# ---------- 基本 ----------
def wco(o):
    """世界座標の頂点 (N,3)"""
    n = len(o.data.vertices); a = np.empty(n * 3, 'f'); o.data.vertices.foreach_get('co', a)
    a = a.reshape(-1, 3).astype('d'); M = np.array(o.matrix_world)
    return a @ M[:3, :3].T + M[:3, 3]


def bbox(names):
    cs = np.vstack([wco(bpy.data.objects[n]) for n in names])
    return cs.min(0), cs.max(0)


def only(o):
    bpy.ops.object.select_all(action='DESELECT'); o.hide_set(False); o.select_set(True)
    bpy.context.view_layer.objects.active = o


def import_part(path, name):
    """GLB/FBX を読み、網を1つにまとめて、変形を確定した物を返す（骨や空の物は消す）"""
    before = set(bpy.data.objects)
    if path.lower().endswith(('.glb', '.gltf')): bpy.ops.import_scene.gltf(filepath=path)
    else: bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    ms = [o for o in new if o.type == 'MESH']
    bpy.ops.object.select_all(action='DESELECT')
    for o in ms: o.select_set(True)
    bpy.context.view_layer.objects.active = ms[0]
    if len(ms) > 1: bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    bpy.ops.object.parent_clear(type='CLEAR_KEEP_TRANSFORM')
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    o.name = name; o.data.name = name
    for e in new:
        if e.type != 'MESH' and e.name in bpy.data.objects: bpy.data.objects.remove(e)
    return o


def clear_scene():
    """場面を空にする。read_factory_settings は使わない（MCPのアドオンまで外れて、つながりが切れる）"""
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    for blk in (bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.armatures, bpy.data.cameras, bpy.data.lights):
        for b in list(blk):
            if b.users == 0: blk.remove(b)


# ---------- 検品の絵 ----------
VIEWS = {  # 目の方向（対象から目へ）
    '正面': (0, -1, 0), '後ろ': (0, 1, 0), '左': (1, 0, 0), '右': (-1, 0, 0),
    '斜め上': (0.7, -1, 0.8), '斜め下': (0.7, -1, -0.8), '後ろ斜め': (-0.7, 1, 0.3), '真上': (0, -0.001, 1), '真下': (0, -0.001, -1),
}


def render_views(names, out_dir, prefix, views=('正面', '後ろ', '左', '右', '斜め上', '斜め下'), res=(700, 900),
                 box=None, shading='solid', hide_others=True, pad=1.08, color='MATERIAL'):
    """names の物を、決まった方向から正投影で撮る。box=(min,max) を渡すと寄りの絵。戻り値は絵のパスの一覧。
    shading: 'solid'（形を見る灰色）/ 'texture'（色を見る・光なし）/ 'wire'（面の流れ）"""
    os.makedirs(out_dir, exist_ok=True)
    sc = bpy.context.scene
    objs = [bpy.data.objects[n] for n in names]
    hidden = {}
    if hide_others:
        for o in sc.objects:
            hidden[o.name] = o.hide_render
            o.hide_render = o not in objs
    lo, hi = box if box is not None else bbox(names)
    lo = np.array(lo, 'd'); hi = np.array(hi, 'd'); c = (lo + hi) / 2; size = hi - lo
    cam_d = bpy.data.cameras.new('検品cam'); cam_d.type = 'ORTHO'
    cam = bpy.data.objects.new('検品cam', cam_d); sc.collection.objects.link(cam)
    old = (sc.camera, sc.render.engine, sc.render.resolution_x, sc.render.resolution_y, sc.render.filepath, sc.render.film_transparent)
    sc.camera = cam
    if shading == 'eevee':                           # 材質(MToon)どおりの色で撮る
        setup_light_for_check()
        try: sc.render.engine = 'BLENDER_EEVEE'
        except TypeError: sc.render.engine = 'BLENDER_EEVEE_NEXT'
        for nm in ('検品の光', '検品の光_後'):
            if nm in hidden: bpy.data.objects[nm].hide_render = False
    else: sc.render.engine = 'BLENDER_WORKBENCH'
    sc.render.resolution_x, sc.render.resolution_y = res; sc.render.resolution_percentage = 100
    sc.render.film_transparent = False
    sh = sc.display.shading
    sh.light = 'FLAT' if shading == 'texture' else 'STUDIO'
    sh.color_type = 'TEXTURE' if shading == 'texture' else color
    sh.show_cavity = shading != 'texture'; sh.show_object_outline = shading != 'texture'
    sc.display.render_aa = '8'
    outs = []
    for v in views:
        d = Vector(VIEWS[v] if isinstance(v, str) else v).normalized()
        cam.location = Vector(c) + d * 20
        cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()   # カメラは -Z を向き、+Y が上
        bpy.context.view_layer.update()
        # 撮る向きから見た対象の幅と高さ
        R = cam.rotation_euler.to_matrix(); right = np.array(R.col[0]); up = np.array(R.col[1])
        corners = np.array([[x, y, z] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]) - c
        w = np.ptp(corners @ right); h = np.ptp(corners @ up)
        if res[0] >= res[1]:
            cam_d.ortho_scale = max(w, h * res[0] / res[1]) * pad
        else:
            cam_d.ortho_scale = max(h, w * res[1] / res[0]) * pad
        cam_d.clip_start = 0.1; cam_d.clip_end = 100
        p = os.path.join(out_dir, f"{prefix}_{v if isinstance(v, str) else 'v'}.png")
        sc.render.filepath = p; bpy.ops.render.render(write_still=True); outs.append(p)
    bpy.data.objects.remove(cam); bpy.data.cameras.remove(cam_d)
    sc.camera, sc.render.engine, sc.render.resolution_x, sc.render.resolution_y, sc.render.filepath, sc.render.film_transparent = old
    for n, h in hidden.items():
        if n in bpy.data.objects: bpy.data.objects[n].hide_render = h
    return outs


# ---------- 受け取った日の検品（数） ----------
def mesh_stats(name):
    """左右のそろい・穴・ばらばらの島を数で出す（見た目は絵で見る。これは見落としを減らす物差し）"""
    o = bpy.data.objects[name]; co = wco(o); me = o.data
    lo, hi = co.min(0), co.max(0)
    from mathutils import kdtree
    kd = kdtree.KDTree(len(co))
    for i, p in enumerate(co): kd.insert(p, i)
    kd.balance()
    cx = (lo[0] + hi[0]) / 2
    step = max(1, len(co) // 4000); d = []
    for p in co[::step]:
        d.append(kd.find((2 * cx - p[0], p[1], p[2]))[2])
    d = np.array(d); H = hi[2] - lo[2]
    import bmesh
    bm = bmesh.new(); bm.from_mesh(me)
    boundary = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    nonman = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    seen = set(); islands = []
    for v in bm.verts:
        if v.index in seen: continue
        stack = [v]; seen.add(v.index); n = 0
        while stack:
            u = stack.pop(); n += 1
            for e in u.link_edges:
                w = e.other_vert(u)
                if w.index not in seen: seen.add(w.index); stack.append(w)
        islands.append(n)
    bm.free(); islands.sort(reverse=True)
    return {'名前': name, '頂点': len(co), '面': len(me.polygons), '高さ': round(float(H), 4), '幅': round(float(hi[0] - lo[0]), 4),
            '奥行き': round(float(hi[1] - lo[1]), 4), '左右のずれ_平均(高さ比%)': round(float(d.mean() / H * 100), 3),
            '左右のずれ_最大(高さ比%)': round(float(d.max() / H * 100), 3), '穴のふちの辺': boundary, '3面以上の辺': nonman,
            '島の数': len(islands), '島の大きさ(上位5)': islands[:5]}


# ---------- 大きさ合わせ ----------
def scale_to_height(name, height):
    """足の裏を z=0、左右のまん中を x=0 にして、背の高さを height(m) にする。倍率を返す"""
    o = bpy.data.objects[name]; co = wco(o); lo, hi = co.min(0), co.max(0)
    s = height / (hi[2] - lo[2])
    M = Matrix.Translation((0, 0, 0)) @ Matrix.Scale(s, 4) @ Matrix.Translation((-(lo[0] + hi[0]) / 2, 0, -lo[2]))
    o.data.transform(M @ o.matrix_world); o.matrix_world = Matrix.Identity(4); o.data.update()
    return s


def head_measure(body, neck_search=(0.78, 0.92)):
    """素体から頭の寸法を測る。首のいちばん細い高さ・あご・頭の幅と奥行き。高さは背の比で探す"""
    co = wco(bpy.data.objects[body]); H = co[:, 2].max()
    zs = np.arange(neck_search[0] * H, neck_search[1] * H, 0.004 * H); best = None
    for z in zs:
        m = (abs(co[:, 2] - z) < 0.004 * H) & (abs(co[:, 0]) < 0.1 * H)
        if m.sum() < 8: continue
        w = np.ptp(co[m, 0])
        if best is None or w < best[1]: best = (z, w)
    neck_z = best[0]
    head = co[(co[:, 2] > neck_z) & (abs(co[:, 0]) < 0.12 * H)]
    # あご: 首より上で、前(-Y)へいちばん出始める高さの下のはし
    front = head[head[:, 1] < np.percentile(head[:, 1], 8)]
    chin_z = front[:, 2].min()
    skull = head[head[:, 2] > chin_z + 0.55 * (H - chin_z)]
    return {'H': float(H), 'neck_z': float(neck_z), 'neck_w': float(best[1]), 'chin_z': float(chin_z), 'top_z': float(H),
            'skull_w': float(np.ptp(skull[:, 0])), 'y_front': float(head[:, 1].min()), 'y_back': float(head[:, 1].max()),
            'skull_cy': float((skull[:, 1].min() + skull[:, 1].max()) / 2)}


def fit_hair(hair, body, width_ratio=1.28, top_gap=0.004, y_shift=0.0):
    """髪を頭に合わせる。髪の最大の幅 = 頭の幅×width_ratio、てっぺんは頭より top_gap×背 だけ上。前後は頭のまん中＋y_shift×背"""
    hm = head_measure(body); o = bpy.data.objects[hair]; co = wco(o); lo, hi = co.min(0), co.max(0)
    s = hm['skull_w'] * width_ratio / (hi[0] - lo[0])
    c = ((lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, hi[2])
    t = (0, hm['skull_cy'] + y_shift * hm['H'], hm['top_z'] + top_gap * hm['H'])
    M = Matrix.Translation(t) @ Matrix.Scale(s, 4) @ Matrix.Translation((-c[0], -c[1], -c[2]))
    o.data.transform(M @ o.matrix_world); o.matrix_world = Matrix.Identity(4); o.data.update()
    return {'倍率': s, '頭': hm}


# ---------- 服を着せる ----------
from mathutils.bvhtree import BVHTree


def _set_co(o, co):
    Mi = np.array(o.matrix_world.inverted()); loc = co @ Mi[:3, :3].T + Mi[:3, 3]
    o.data.vertices.foreach_set('co', loc.astype('f').ravel()); o.data.update()


def _bvh(o):
    co = wco(o); o.data.calc_loop_triangles()
    t = np.empty(len(o.data.loop_triangles) * 3, 'i'); o.data.loop_triangles.foreach_get('vertices', t)
    return BVHTree.FromPolygons([Vector(v) for v in co], [tuple(int(x) for x in r) for r in t.reshape(-1, 3)]), co


def _slices(co, axis_vals, lo, hi, n, cols, deg=2):
    """軸にそって n 個に切り、切り口ごとの中心と半径を出して、なめらかな線（2次式）に直した値を返す。
    四角面の体は頂点の輪がまばらで、切り口によって頂点が無い・片側だけになる。そのまま使うと、そでがぎざぎざになった（直し6）。
    頂点の少ない切り口は捨ててから式を当てる"""
    edges = np.linspace(lo, hi, n + 1); mid = (edges[:-1] + edges[1:]) / 2
    c = np.full((n, len(cols)), np.nan); r = np.full(n, np.nan); cnt = np.zeros(n)
    for i in range(n):
        m = (axis_vals >= edges[i]) & (axis_vals < edges[i + 1]); cnt[i] = m.sum()
        if m.sum() < 6: continue
        p = co[m][:, cols]; c[i] = (p.min(0) + p.max(0)) / 2; r[i] = np.ptp(p, axis=0).max() / 2
    ok = cnt >= max(6, 0.35 * np.median(cnt[cnt > 0]))
    ok &= r >= 0.6 * np.nanmedian(r[ok])                      # 片側だけの切り口は半径が小さく出るので捨てる
    if ok.sum() > deg + 1:
        for j in range(len(cols)): c[:, j] = np.polyval(np.polyfit(mid[ok], c[ok, j], deg), mid)
        r = np.polyval(np.polyfit(mid[ok], r[ok], deg), mid)
    return mid, c, r


def _fill(a):
    a = a.copy(); idx = np.arange(len(a))
    for j in range(a.shape[1] if a.ndim > 1 else 1):
        col = a[:, j] if a.ndim > 1 else a; ok = ~np.isnan(col)
        if ok.sum() >= 2: col[~ok] = np.interp(idx[~ok], idx[ok], col[ok])
        elif ok.sum() == 1: col[~ok] = col[ok][0]
        else: col[:] = 0
    return a


def wrist_x(body):
    """手首の x（腕のいちばん細い所。手のはしから背の 4〜12% 内がわで探す）"""
    co = wco(bpy.data.objects[body]); H = co[:, 2].max(); xm = co[:, 0].max(); best = None
    for x in np.arange(xm - 0.12 * H, xm - 0.04 * H, 0.003 * H):
        m = abs(co[:, 0] - x) < 0.003 * H
        if m.sum() < 5: continue
        a = np.ptp(co[m, 1]) * np.ptp(co[m, 2])
        if best is None or a < best[1]: best = (x, a)
    return float(best[0])


def push_out(garment, body, gap=0.004, iters=6, smooth=4, max_move=0.05, hard_max=0.0015):
    """服の頂点で、体の中にある物・体に近すぎる物を、体の面から gap だけ外へ出す。動かす量は隣どうしでならす。出した頂点の数を返す"""
    g = bpy.data.objects[garment]; bvh, _ = _bvh(bpy.data.objects[body]); me = g.data
    ne = len(me.edges); e = np.empty(ne * 2, 'i'); me.edges.foreach_get('vertices', e); e = e.reshape(-1, 2)
    n = len(me.vertices); deg = np.zeros(n); np.add.at(deg, e[:, 0], 1); np.add.at(deg, e[:, 1], 1); deg[deg == 0] = 1
    def lap(mv, k):
        for _s in range(k):
            acc = np.zeros_like(mv); np.add.at(acc, e[:, 0], mv[e[:, 1]]); np.add.at(acc, e[:, 1], mv[e[:, 0]])
            mv = 0.5 * mv + 0.5 * acc / deg[:, None]
        return mv

    def need(co):
        mv = np.zeros_like(co); cnt = 0
        for i, p in enumerate(co):
            loc, nor, fi, d = bvh.find_nearest(Vector(p), max_move)
            if loc is None: continue
            nor = np.array(nor); v = np.array(p) - np.array(loc)
            # 体は服の下の面を外してあるので、切り口（ふち）が在る。いちばん近い点が切り口の上だと、
            # 面の向きと関係ない方向になり、内か外かを読みまちがえて服にへこみ・でっぱりを作った（直し9）。そういう点は相手にしない
            if d > 1e-5 and abs(v @ nor) / d < 0.5: continue
            if v @ nor < gap:                       # 面の外がわへ gap に足りない（中にある時は負）
                mv[i] = nor * (gap - v @ nor); cnt += 1
        return mv, cnt
    total = 0
    for _ in range(iters):
        co = wco(g); mv, cnt = need(co); total = max(total, cnt)
        if cnt == 0: break
        # まわりも一緒に少し動かす（とげを作らない）。ならすと足りなくなる分は、少し多めに動かして補う
        _set_co(g, co + lap(mv, smooth) * 1.6)
    co = wco(g); mv, cnt = need(co)                 # 最後に、まだ足りない頂点だけを面の外へ（動く量は小さい）
    if cnt:
        L = np.linalg.norm(mv, axis=1, keepdims=True); mv = mv * np.minimum(1, hard_max / np.maximum(L, 1e-9))
        _set_co(g, co + mv)                         # 1点だけ大きく動かすと、体の形が服に浮き出る（直し8）。hard_max までに止める
    return total


def count_inside(garment, body, gap=0.0):
    """体の中へめりこんでいる服の頂点の数（0 が合格）"""
    g = bpy.data.objects[garment]; bvh, _ = _bvh(bpy.data.objects[body]); n = 0
    for p in wco(g):
        loc, nor, fi, d = bvh.find_nearest(Vector(p), 0.05)
        if loc is None: continue
        v = np.array(p) - np.array(loc); nor = np.array(nor)
        if d > 1e-5 and abs(v @ nor) / d < 0.5: continue
        if v @ nor < -gap: n += 1
    return n


def fit_top(garment, body, cuff='wrist', cuff_in=0.0, arm_from=0.10, arm_full=0.15, ease=1.04, gap=0.004, push=True):
    """Tポーズの上の服を着せる。
    1) そで口からそで口までの長さを、体の手首から手首（cuff='wrist'）に合わせて全体を同じ倍率で大きさ合わせ
    2) えりの穴のまん中を、首のまん中へ
    3) そでの中心線を、腕の中心線へ寄せる（x の切り口ごとに y,z をずらす。肩より内がわは動かさない）
    4) 体にめりこむ所を外へ出す
    arm_from/arm_full は背の比（|x| がここから外で、そでの寄せが 0→1 になる）"""
    g = bpy.data.objects[garment]; b = bpy.data.objects[body]; bco = wco(b); H = bco[:, 2].max()
    co = wco(g); lo, hi = co.min(0), co.max(0)
    wx = wrist_x(body) - cuff_in * H if cuff == 'wrist' else cuff
    s = 2 * wx / (hi[0] - lo[0])
    hm = head_measure(body)
    # えり: 服のいちばん上の 6% にある頂点の中心
    co = (co - [(lo[0] + hi[0]) / 2, 0, 0]) * s
    top = co[co[:, 2] > co[:, 2].max() - 0.06 * np.ptp(co[:, 2])]
    neck = bco[(abs(bco[:, 2] - hm['neck_z']) < 0.01 * H) & (abs(bco[:, 0]) < 0.08 * H)]
    ncy = (neck[:, 1].min() + neck[:, 1].max()) / 2
    # えりの高さ: 首のいちばん細い所より背の 1.2% 下に、えりの上のふちが来る
    co[:, 1] += ncy - (top[:, 1].min() + top[:, 1].max()) / 2
    co[:, 2] += (hm['neck_z'] - 0.012 * H) - co[:, 2].max()
    # そでを腕へ
    n = 24; ax = np.abs(co[:, 0]); x0, x1 = arm_from * H, wx
    mid, gc, gr = _slices(co, ax, x0, x1, n, [1, 2])
    arm = bco[(np.abs(bco[:, 0]) > x0)]
    _, bc, br = _slices(arm, np.abs(arm[:, 0]), x0, x1, n, [1, 2])
    d = _fill(bc) - _fill(gc)
    rr = _fill(br[:, None])[:, 0] * ease / np.maximum(_fill(gr[:, None])[:, 0], 1e-6)   # 腕より細いそでは太らせる
    w = np.clip((ax - x0) / ((arm_full - arm_from) * H), 0, 1); w = w * w * (3 - 2 * w)
    k = np.clip(np.searchsorted(mid, ax), 1, n - 1); t = np.clip((ax - mid[k - 1]) / (mid[k] - mid[k - 1]), 0, 1)
    dv = d[k - 1] * (1 - t)[:, None] + d[k] * t[:, None]
    gcv = _fill(gc)[k - 1] * (1 - t)[:, None] + _fill(gc)[k] * t[:, None]
    rv = np.maximum(rr[k - 1] * (1 - t) + rr[k] * t, 1.0)
    yz = co[:, 1:3]; yz_new = gcv + (yz - gcv) * rv[:, None] + dv
    co[:, 1:3] = yz + (yz_new - yz) * w[:, None]
    g.matrix_world = Matrix.Identity(4); g.data.vertices.foreach_set('co', co.astype('f').ravel()); g.data.update()
    moved = push_out(garment, body, gap=gap) if push else 0
    return {'倍率': float(s), '手首x': float(wx), '外へ出した頂点': moved, 'めりこみ残り': count_inside(garment, body)}


def crotch_z(name, x_half=0.012):
    """またの高さ: x=0 の近くにある頂点の、いちばん低い所"""
    co = wco(bpy.data.objects[name]); H = np.ptp(co[:, 2])
    m = abs(co[:, 0]) < max(x_half, 0.01 * H)
    return float(co[m, 2].min())


def fit_bottom(garment, body, ease=1.05, drop=0.004, gap=0.004, push=True):
    """ズボン・ショートパンツを着せる。またの高さを体のまたに合わせ、腰のいちばん広い幅を 体の幅×ease に合わせる"""
    g = bpy.data.objects[garment]; b = bpy.data.objects[body]; bco = wco(b); H = bco[:, 2].max()
    co = wco(g); lo, hi = co.min(0), co.max(0)
    legs = bco[bco[:, 2] < 0.6 * H]
    m0 = abs(legs[:, 0]) < 0.01 * H; bcz = legs[m0, 2].min() if m0.sum() else 0.47 * H
    # 体のまた: 足の内がわ同士がくっつき始める高さ
    for z in np.arange(0.35 * H, 0.6 * H, 0.002 * H):
        sl = legs[abs(legs[:, 2] - z) < 0.003 * H]
        if len(sl) and abs(sl[:, 0]).min() < 0.004 * H: bcz = z; break
    gz = crotch_z(garment)
    # 大きさ: 服のまたより上の部分の幅 と、体の同じ高さの幅
    gw = np.ptp(co[co[:, 2] > gz][:, 0]); top_h = hi[2] - gz
    s = 1.0
    for _ in range(3):
        band = bco[(bco[:, 2] > bcz) & (bco[:, 2] < bcz + top_h * s) & (abs(bco[:, 0]) < 0.16 * H)]
        s = np.ptp(band[:, 0]) * ease / gw
    band = bco[(bco[:, 2] > bcz) & (bco[:, 2] < bcz + top_h * s) & (abs(bco[:, 0]) < 0.16 * H)]
    cy_b = (band[:, 1].min() + band[:, 1].max()) / 2
    up = co[co[:, 2] > gz]; cy_g = (up[:, 1].min() + up[:, 1].max()) / 2
    co = (co - [(lo[0] + hi[0]) / 2, cy_g, gz]) * s + [0, cy_b, bcz - drop]
    g.matrix_world = Matrix.Identity(4); g.data.vertices.foreach_set('co', co.astype('f').ravel()); g.data.update()
    moved = push_out(garment, body, gap=gap) if push else 0
    return {'倍率': float(s), '体のまたz': float(bcz), '外へ出した頂点': moved, 'めりこみ残り': count_inside(garment, body)}


# ---------- 服の下にかくれる体の面を外す ----------
def remove_covered(body, garments, reach=0.05, keep_rings=1, backup=True, island_ratio=0.8, inward=0.02):
    """服にすっかりかくれる体の面を消す（動かした時に、下の体や下着が服をつき抜けて見えるのを元から無くす）。
    面のまん中から外向きに光線を出して、reach(m) より近くで服に当たれば「かくれる」。
    そで口・すそ・えりの近くの面は残す（かくれる面の集まりを、ふちから keep_rings 輪ぶん削って残す）。
    backup=True なら、消す前の体を「<名前>_元」として隠して残す。消した面の数を返す"""
    import bmesh
    b = bpy.data.objects[body]
    if backup and (body + '_元') not in bpy.data.objects:
        c = b.copy(); c.data = b.data.copy(); c.name = body + '_元'; bpy.context.scene.collection.objects.link(c)
        c.hide_set(True); c.hide_render = True
    trees = [_bvh(bpy.data.objects[g])[0] for g in garments]
    bm = bmesh.new(); bm.from_mesh(b.data); bm.faces.ensure_lookup_table(); M = b.matrix_world; R = M.to_3x3()
    cov = np.zeros(len(bm.faces), bool)
    for f in bm.faces:
        c = M @ f.calc_center_median(); nrm = (R @ f.normal).normalized()
        for t in trees:
            hit = t.ray_cast(c + nrm * 0.0005, nrm, reach)
            if hit[0] is None and inward > 0: hit = t.ray_cast(c - nrm * 0.0005, -nrm, inward)   # 服をつき抜けて外へ出ている面も「かくれるはずの面」
            if hit[0] is not None: cov[f.index] = True; break
    # つながった島ごとに見て、ほとんど(island_ratio 以上)かくれる島は、まるごと消す（体と別の島になっている下着など）。
    # 島のふちを残すと、服のすぐ下に帯のように残って、まだらに透けて見えた（直し7）。
    whole = np.zeros(len(bm.faces), bool); seen = set()
    for f0 in bm.faces:
        if f0.index in seen: continue
        st = [f0]; seen.add(f0.index); ids = []
        while st:
            f = st.pop(); ids.append(f.index)
            for e in f.edges:
                for g2 in e.link_faces:
                    if g2.index not in seen: seen.add(g2.index); st.append(g2)
        if cov[ids].mean() >= island_ratio: whole[ids] = True
    for _ in range(keep_rings):                      # ふちを削る: かくれていない面と頂点を分け合う面は残す
        keepv = set()
        for f in bm.faces:
            if not cov[f.index]: keepv.update(v.index for v in f.verts)
        for f in bm.faces:
            if cov[f.index] and any(v.index in keepv for v in f.verts): cov[f.index] = False
    dead = [f for f in bm.faces if cov[f.index] or whole[f.index]]
    bmesh.ops.delete(bm, geom=dead, context='FACES')
    bm.to_mesh(b.data); bm.free(); b.data.update()
    return len(dead)


def tuck_under(body, garments, depth=0.006, reach=0.03):
    """【使わない】試したら、残した帯が全部でこぼこに浮いて悪くなった（直し7）。記録のために残す。
    服の下に残した体の面（そで口・すその近く）を、服の面より depth(m) だけ内がわへ寄せる。
    remove_covered の後に使う。残した下着や肌が、服の面から浮いて見える・まだらに重なるのを無くす（直し7）。
    外向きの光線が服に当たる頂点だけを動かす（服から出ている肌は動かさない）。動かした頂点の数を返す"""
    b = bpy.data.objects[body]; co = wco(b); me = b.data
    nr = np.empty(len(me.vertices) * 3, 'f'); me.vertices.foreach_get('normal', nr); nr = nr.reshape(-1, 3).astype('d')
    nr = nr @ np.array(b.matrix_world.to_3x3()).T; nr /= np.maximum(np.linalg.norm(nr, axis=1, keepdims=True), 1e-9)
    trees = [_bvh(bpy.data.objects[g])[0] for g in garments]; n = 0
    for i, p in enumerate(co):
        best = None
        for t in trees:
            loc, nor, fi, d = t.find_nearest(Vector(p), reach)
            if loc is not None and (best is None or d < best[1]): best = (np.array(loc), d, np.array(nor), t)
        if best is None: continue
        loc, d, gn, t = best
        hit = t.ray_cast(Vector(p + nr[i] * 0.0003), Vector(nr[i]), reach)
        out = (p - loc) @ gn                         # 服の面から見た高さ（+ は服の外）
        if hit[0] is None and out < 0: continue      # 外へ光線が当たらず、服の内がわでもない＝出ている肌
        if hit[0] is None and out >= 0 and d > 0.004: continue
        if out > -depth:
            co[i] = p - gn * (out + depth); n += 1
    _set_co(b, co)
    return n


def lengthen_hem(garment, target_z, from_z):
    """上の服のすそを下へのばす。すその線のいちばん高い所が target_z まで下がるように、
    from_z より下を縦にのばす。もう届いている時は何もしない。のばした倍率を返す"""
    # すそは「胴のまわりを 24 に分けた向きごとの、いちばん低い点」をつないだ線として読む。
    # （穴のふちで読む方法は、途中の小さい穴を拾って30倍にのび、次は、すそが折り返しで閉じていて1つも拾えなかった。直し10）
    g = bpy.data.objects[garment]; co = wco(g)
    m = (co[:, 2] < from_z); t = co[m]
    if len(t) < 50: return 1.0
    cy = (t[:, 1].min() + t[:, 1].max()) / 2
    ang = np.floor((np.arctan2(t[:, 1] - cy, t[:, 0]) + np.pi) / (2 * np.pi) * 24).astype(int) % 24
    mins = np.array([t[ang == a, 2].min() for a in range(24) if (ang == a).any()])
    hi = mins.max()
    if hi <= target_z: return 1.0
    k = (from_z - target_z) / (from_z - hi)
    if k > 1.6: raise RuntimeError(f'すそののばしが大きすぎる({k:.2f}倍)。すその輪の読みを確かめる')
    m = co[:, 2] < from_z; co[m, 2] = from_z - (from_z - co[m, 2]) * k
    _set_co(g, co); return float(k)


def drape_over(top, bottom, blend=0.10, gap=0.004, sectors=48):
    """上の服のすそを、下の服の上にかぶせる。
    胴のまわりを sectors に分け、向きごとに「下の服のいちばん外の半径」を出して、なめらかにならす。上の服のすその近くが
    それより内がわなら、外へ広げる（すそに近いほど強く、blend(m) 上で 0）。向きごとの半径だけを使うので、帯の形は浮き出ない。
    その後、すその線より上にある下の服の面を外す（上の服の下で見えない所）。広げた頂点と外した面の数を返す"""
    import bmesh
    t = bpy.data.objects[top]; b = bpy.data.objects[bottom]; tc = wco(t); bc = wco(b)
    btop = bc[:, 2].max(); cy = (bc[:, 1].min() + bc[:, 1].max()) / 2
    def sec(c): return np.floor((np.arctan2(c[:, 1] - cy, c[:, 0]) + np.pi) / (2 * np.pi) * sectors).astype(int) % sectors
    def rad(c): return np.hypot(c[:, 0], c[:, 1] - cy)
    low = tc[:, 2] < btop + blend; ts = sec(tc); tr = rad(tc)
    hem = np.full(sectors, np.nan)
    for a in range(sectors):
        m = low & (ts == a)
        if m.any(): hem[a] = tc[m, 2].min()
    hem = _fill(hem[:, None])[:, 0]
    bs = sec(bc); br = rad(bc); R = np.zeros(sectors)
    for a in range(sectors):
        m = (bs == a) & (bc[:, 2] > hem[a] - 0.03)
        if m.any(): R[a] = br[m].max()
    R = np.maximum(R, np.roll(R, 1)); R = np.maximum(R, np.roll(R, -1))            # となりの向きの出っぱりも見る
    R = (np.roll(R, 1) + 2 * R + np.roll(R, -1)) / 4
    w = np.clip((btop + blend - tc[:, 2]) / blend, 0, 1); w = w * w * (3 - 2 * w)
    need = np.maximum(R[ts] + gap - tr, 0) * w * low
    k = (tr + need) / np.maximum(tr, 1e-9)
    tc[:, 0] *= k; tc[:, 1] = cy + (tc[:, 1] - cy) * k; _set_co(t, tc)
    bm = bmesh.new(); bm.from_mesh(b.data); M = b.matrix_world
    dead = []
    for f in bm.faces:
        c = np.array([M @ v.co for v in f.verts])
        if (c[:, 2] > hem[sec(c)] + 0.004).all(): dead.append(f)
    n = len(dead); bmesh.ops.delete(bm, geom=dead, context='FACES'); bm.to_mesh(b.data); bm.free(); b.data.update()
    return {'広げた頂点': int((need > 1e-5).sum()), '外した面': n}


def dress(body, tops=(), bottoms=(), gap=0.004, layer_gap=0.04, hem_overlap=0.03):
    """着せる流れを1回で: ①大きさと位置を合わせる（まだ押し出さない）②服にかくれる体の面を外す ③残った体（そで口・すその肌）に対してだけ服を外へ出す。
    この順にしないと、かくれる下着や体の形が、押し出しで服の表に浮き出る（直し8）。数を返す"""
    out = {}
    for g in tops: out[g] = fit_top(g, body, push=False)
    for g in bottoms: out[g] = fit_bottom(g, body, push=False)
    if tops and bottoms:                             # 上の服のすそが、下の服の上のふちより hem_overlap(m) 下まで来るように、のばす（腰の帯が服の上に出ない）
        H = wco(bpy.data.objects[body])[:, 2].max(); btop = min(bbox([bt])[1][2] for bt in bottoms)
        for t in tops: out[t]['すそをのばした倍率'] = lengthen_hem(t, btop - hem_overlap, btop + 0.12 * H)
    gs = list(tops) + list(bottoms)
    out['体から外した面'] = remove_covered(body, gs)
    for g in gs:
        out[g]['外へ出した頂点'] = push_out(g, body, gap=gap); out[g]['めりこみ残り'] = count_inside(g, body)
    # ④上の服のすそを下の服にかぶせ、すそより上の下の服を外す。
    # （上の服を下の服の外へ押し出す方法は帯の形が浮き出た＝直し11。光線でかくれる面を外す方法は帯の切れはしが残った＝直し12）
    for t in tops:
        for bt in bottoms: out[bt]['かぶせ'] = drape_over(t, bt)
    return out


# ---------- 色（元の絵から貼る・MToon の材質） ----------
def srgb_to_lin(c):
    c = np.asarray(c, 'd') / 255.0
    return tuple(np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4))


def load_image(path, name=None):
    im = bpy.data.images.load(path, check_existing=True)
    if name: im.name = name
    return im


def image_content_box(im, white=245):
    """絵の中で、白でない所の四角を (u0, v0, u1, v1) で返す（0〜1。v は下が0＝Blender の UV と同じ）"""
    w, h = im.size; px = np.empty(w * h * 4, 'f'); im.pixels.foreach_get(px); px = px.reshape(h, w, 4)
    m = ((px[:, :, :3] < white / 255.0).any(2)) & (px[:, :, 3] > 0.5)
    ys = np.where(m.any(1))[0]; xs = np.where(m.any(0))[0]
    return xs[0] / w, ys[0] / h, (xs[-1] + 1) / w, (ys[-1] + 1) / h


def mtoon(name, color=(255, 255, 255), image=None, shade=0.82, alpha='OPAQUE', cutoff=0.5, double=False, outline=0.0, outline_color=(40, 30, 40),
          queue=0):
    """VRM の MToon 材質を作る（在れば設定し直す）。color は 0〜255 の sRGB。image を渡すと、その絵が地の色になる。
    shade は影の色の濃さ（地の色×shade）。outline は輪郭線の太さ(m)。alpha は 'OPAQUE' 'MASK' 'BLEND'"""
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    e = m.vrm_addon_extension.mtoon1; e.enabled = True
    lin = srgb_to_lin(color); e.pbr_metallic_roughness.base_color_factor = (*lin, 1.0)
    x = e.extensions.vrmc_materials_mtoon
    x.shade_color_factor = tuple(v * shade for v in lin)
    x.shading_shift_factor = -0.05; x.shading_toony_factor = 0.9; x.gi_equalization_factor = 1.0
    if image is not None:
        e.pbr_metallic_roughness.base_color_texture.index.source = image
        x.shade_multiply_texture.index.source = image
    if outline > 0:
        x.outline_width_mode = 'worldCoordinates'; x.outline_width_factor = outline
        x.outline_color_factor = srgb_to_lin(outline_color); x.outline_lighting_mix_factor = 0.0
    else:
        x.outline_width_mode = 'none'
    e.alpha_mode = alpha
    if alpha == 'MASK': e.alpha_cutoff = cutoff
    e.double_sided = double
    if queue: x.render_queue_offset_number = queue
    return m


def set_material(obj_name, mat):
    o = bpy.data.objects[obj_name]; o.data.materials.clear(); o.data.materials.append(mat)
    for p in o.data.polygons: p.material_index = 0


def paste_front_back(obj_name, front_png, back_png, shade=0.82, outline=0.0, double=True, inset=0.025):
    """服や髪に、正面の絵と後ろの絵を貼る。受け取ったままの形（着せる前）に対して使う。
    面の向きが前(-Y)なら正面の絵、後ろなら後ろの絵。絵の中の「白でない所の四角」を、物の幅と高さの四角に合わせる。
    正面の絵は右が +X、後ろの絵は右が -X。UV は頂点に付くので、この後で形を動かしても絵は付いて来る。
    inset は、絵のふち（輪郭線や白い地）を拾わないように、四角を内へ寄せる比"""
    o = bpy.data.objects[obj_name]; me = o.data; co = wco(o); lo, hi = co.min(0), co.max(0)
    imf = load_image(front_png); imb = load_image(back_png)
    bf = image_content_box(imf); bb = image_content_box(imb)
    mf = mtoon(f'{obj_name}_前', image=imf, shade=shade, outline=outline, double=double)
    mb = mtoon(f'{obj_name}_後', image=imb, shade=shade, outline=outline, double=double)
    me.materials.clear(); me.materials.append(mf); me.materials.append(mb)
    uv = me.uv_layers.get('絵') or me.uv_layers.new(name='絵'); me.uv_layers.active = uv
    R = np.array(o.matrix_world.to_3x3())
    tx = np.clip((co[:, 0] - lo[0]) / (hi[0] - lo[0]), 0, 1); tz = np.clip((co[:, 2] - lo[2]) / (hi[2] - lo[2]), 0, 1)
    tx = inset + tx * (1 - 2 * inset); tz = inset + tz * (1 - 2 * inset)
    # 前の面か後ろの面かは、面の向きでなく「場所」で決める: 面のまん中から前(-Y)と後ろ(+Y)へ光線を出し、
    # 自分の網に当たる回数が少ない方の側に在る、と読む。
    # （面の向きで決めたら、Tripo の服は面の表裏がそろっていない所が在り、背中に正面の絵がまだらに混ざった。直し15）
    tree, _ = _bvh(o); M = o.matrix_world
    def hits(c, d):
        n = 0; p0 = c + d * 0.0008
        for _ in range(8):
            h = tree.ray_cast(p0, d, 3.0)
            if h[0] is None: break
            n += 1; p0 = h[0] + d * 0.0008
        return n
    fwd = Vector((0, -1, 0)); bwd = Vector((0, 1, 0))
    for p in me.polygons:
        c = M @ p.center; nf = hits(c, fwd); nb = hits(c, bwd)
        back = nb < nf if nb != nf else (R @ np.array(p.normal))[1] > 0
        p.material_index = 1 if back else 0
        b = bb if back else bf
        for li in p.loop_indices:
            vi = me.loops[li].vertex_index
            u = (1 - tx[vi]) if back else tx[vi]
            uv.data[li].uv = (b[0] + u * (b[2] - b[0]), b[1] + tz[vi] * (b[3] - b[1]))
    me.update()
    return {'前の四角': [round(v, 3) for v in bf], '後の四角': [round(v, 3) for v in bb]}


def sample_color(png, box=(0.4, 0.4, 0.6, 0.6)):
    """絵の一部（0〜1 の四角。v は下が0）の、まん中の色（中央値）を 0〜255 で返す"""
    im = load_image(png); w, h = im.size; px = np.empty(w * h * 4, 'f'); im.pixels.foreach_get(px); px = px.reshape(h, w, 4)
    a = px[int(box[1] * h):int(box[3] * h), int(box[0] * w):int(box[2] * w), :3].reshape(-1, 3)
    return tuple(int(round(v * 255)) for v in np.median(a, axis=0))


def setup_light_for_check():
    """色を見る絵のための光と背景（EEVEE）。在れば作らない"""
    sc = bpy.context.scene
    if '検品の光' not in bpy.data.objects:
        for nm, rot, e in (('検品の光', (math.radians(60), 0, math.radians(20)), 3.0), ('検品の光_後', (math.radians(60), 0, math.radians(200)), 2.0)):
            l = bpy.data.lights.new(nm, 'SUN'); l.energy = e; l.use_shadow = False
            ob = bpy.data.objects.new(nm, l); sc.collection.objects.link(ob); ob.rotation_euler = rot
    w = sc.world or bpy.data.worlds.new('検品の地'); sc.world = w; w.use_nodes = True
    bg = next(n for n in w.node_tree.nodes if n.type == 'BACKGROUND'); bg.inputs[0].default_value = (0.35, 0.35, 0.38, 1); bg.inputs[1].default_value = 1.0
    sc.view_settings.view_transform = 'Standard'


def ensure_vrm_addon():
    """VRM のアドオンを、この Blender の中だけで有効にする（設定には保存しない）。Blender を起こし直すと外れているので、最初に呼ぶ"""
    import addon_utils
    if hasattr(bpy.types.Material, 'vrm_addon_extension'): return 'もう有効'
    for m in addon_utils.modules():
        if 'vrm' in m.__name__.lower():
            addon_utils.enable(m.__name__, default_set=False, persistent=False); return m.__name__
    raise RuntimeError('VRM のアドオンが入っていない')


# ---------- 靴と靴下 ----------
def orient_shoe(name):
    """片足の靴を「つま先が前(-Y)・底が下」の向きに直す。長い方の水平の軸をつま先〜かかととし、背の低い方のはしをつま先と読む"""
    o = bpy.data.objects[name]; co = wco(o); lo, hi = co.min(0), co.max(0); ext = hi - lo
    if ext[0] > ext[1]:                                     # 長い軸が X → Z のまわりに 90 度回して Y へ
        co = np.c_[-co[:, 1], co[:, 0], co[:, 2]]
    lo, hi = co.min(0), co.max(0); L = hi[1] - lo[1]
    front = co[co[:, 1] < lo[1] + 0.25 * L][:, 2].max(); back = co[co[:, 1] > hi[1] - 0.25 * L][:, 2].max()
    if front > back: co[:, 1] *= -1; co[:, 0] *= -1          # つま先が後ろを向いていたら、半回転
    o.matrix_world = Matrix.Identity(4); o.data.vertices.foreach_set('co', co.astype('f').ravel()); o.data.update()
    return {'長さ': float(L), 'つま先が低い': bool(front <= back)}


def paste_side(obj_name, side_png, toe_left=True, shade=0.85, inset=0.03):
    """靴に、真横の絵を左右の両面へ貼る（orient_shoe の後で）。絵のつま先が左なら toe_left=True"""
    o = bpy.data.objects[obj_name]; me = o.data; co = wco(o); lo, hi = co.min(0), co.max(0)
    im = load_image(side_png); b = image_content_box(im)
    m = mtoon(f'{obj_name}_横', image=im, shade=shade, double=True); me.materials.clear(); me.materials.append(m)
    uv = me.uv_layers.get('絵') or me.uv_layers.new(name='絵'); me.uv_layers.active = uv
    ty = np.clip((co[:, 1] - lo[1]) / (hi[1] - lo[1]), 0, 1); tz = np.clip((co[:, 2] - lo[2]) / (hi[2] - lo[2]), 0, 1)
    if not toe_left: ty = 1 - ty
    ty = inset + ty * (1 - 2 * inset); tz = inset + tz * (1 - 2 * inset)
    for p in me.polygons:
        p.material_index = 0
        for li in p.loop_indices:
            vi = me.loops[li].vertex_index
            uv.data[li].uv = (b[0] + ty[vi] * (b[2] - b[0]), b[1] + tz[vi] * (b[3] - b[1]))
    me.update()


def foot_box(body, side=1, ankle=0.045):
    """足（くるぶしより下）の四角。side=1 が左(+X)。ankle は背の比"""
    co = wco(bpy.data.objects[body]); H = co[:, 2].max()
    f = co[(co[:, 2] < ankle * H) & (co[:, 0] * side > 0)]
    return f.min(0), f.max(0)


def fit_shoes(shoe, body, length_ease=1.10, width_ease=1.12, names=('靴_左', '靴_右')):
    """片足の靴（orient_shoe 済み）を左足に合わせ、鏡に写して右足も作る。長さ=足の長さ×length_ease、幅=足の幅×width_ease。
    高さは長さと同じ倍率。靴の底を床(z=0)に置く。足の先は靴の中に入る（中の足は後で remove_covered で外す）"""
    src = bpy.data.objects[shoe]; flo, fhi = foot_box(body, 1); co = wco(src); lo, hi = co.min(0), co.max(0)
    sy = (fhi[1] - flo[1]) * length_ease / (hi[1] - lo[1]); sx = (fhi[0] - flo[0]) * width_ease / (hi[0] - lo[0])
    c = np.array([(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2]])
    t = np.array([(flo[0] + fhi[0]) / 2, (flo[1] + fhi[1]) / 2, 0.0])
    out = []
    for nm, sgn in zip(names, (1, -1)):
        if nm in bpy.data.objects: bpy.data.objects.remove(bpy.data.objects[nm])
        o = src.copy(); o.data = src.data.copy(); o.name = nm; bpy.context.scene.collection.objects.link(o)
        o.hide_set(False); o.hide_render = False
        p = (co - c) * [sx, sy, sy] + t; p[:, 0] *= sgn
        o.matrix_world = Matrix.Identity(4); o.data.vertices.foreach_set('co', p.astype('f').ravel())
        if sgn < 0: o.data.flip_normals()
        o.data.update(); out.append(nm)
    return {'長さの倍率': float(sy), '幅の倍率': float(sx), '靴の高さ': float((hi[2] - lo[2]) * sy)}


def make_socks(body, top=0.085, bottom=0.02, thick=0.0025, color=(25, 25, 30), name='靴下'):
    """靴下を、体の足の面から作る。高さ bottom〜top（背の比）にある体の面を写し、thick(m) だけふくらませて、color の材質を付ける。
    remove_covered で足を外す前の体（<体>_元 が在ればそちら）から作る"""
    import bmesh
    srcn = body + '_元' if (body + '_元') in bpy.data.objects else body
    b = bpy.data.objects[srcn]; H = wco(b)[:, 2].max()
    bm = bmesh.new(); bm.from_mesh(b.data); M = b.matrix_world
    dead = [f for f in bm.faces if not all(bottom * H <= (M @ v.co).z <= top * H for v in f.verts)]
    bmesh.ops.delete(bm, geom=dead, context='FACES')
    bm.normal_update()
    for v in bm.verts: v.co += v.normal * thick
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    if name in bpy.data.objects: bpy.data.objects.remove(bpy.data.objects[name])
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); o.matrix_world = M.copy()
    me.materials.append(mtoon(name, color=color, shade=0.7))
    return len(me.polygons)


def remove_below(name, z):
    """高さ z より下にある面を全部消す（靴の中の足など。つま先が靴の先から出て見えたため＝直し16）。消した面の数を返す"""
    import bmesh
    o = bpy.data.objects[name]; M = o.matrix_world; bm = bmesh.new(); bm.from_mesh(o.data)
    dead = [f for f in bm.faces if all((M @ v.co).z < z for v in f.verts)]
    n = len(dead); bmesh.ops.delete(bm, geom=dead, context='FACES'); bm.to_mesh(o.data); bm.free(); o.data.update()
    return n


# ---------- 顔（アイソケット閉鎖＋絵の板＋VRM1.0用ShapeKey） ----------
def head_islands(body, max_verts=1000):
    """頭にある小さい島（Tripo が別の島として作る 目・まゆ・口）を探す。"""
    import bmesh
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
    """頭にある立体の目・まゆ・口の島を消し、目のくぼみの穴（境界辺）を閉じて滑らかな顔の肌曲面にする。"""
    import bmesh
    hm = head_measure(body); isl = head_islands(body); o = bpy.data.objects[body]
    ids = set(i for v in isl.values() for i in v[2])
    bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table()
    if ids:
        bmesh.ops.delete(bm, geom=[bm.verts[i] for i in ids], context='VERTS')
    bm.verts.ensure_lookup_table(); bm.edges.ensure_lookup_table()
    z_cut = hm['neck_z'] + 0.012
    b_edges = [e for e in bm.edges if len(e.link_faces) == 1 and e.verts[0].co.z > z_cut and e.verts[1].co.z > z_cut]
    filled_verts = set()
    if b_edges:
        for e in b_edges:
            filled_verts.add(e.verts[0]); filled_verts.add(e.verts[1])
        res = bmesh.ops.holes_fill(bm, edges=b_edges, sides=200)
        new_faces = res.get('faces', [])
        if new_faces:
            tri = bmesh.ops.triangulate(bm, faces=new_faces)
            tfaces = tri.get('faces', [])
            inner_edges = list({e for f in tfaces for e in f.edges if e not in b_edges})
            if inner_edges:
                sub = bmesh.ops.subdivide_edges(bm, edges=inner_edges, cuts=2, use_grid_fill=True)
                for g in sub.get('geom', []):
                    if isinstance(g, bmesh.types.BMVert): filled_verts.add(g)
            for f in bm.faces:
                f.material_index = 0; f.smooth = True
    bm.verts.ensure_lookup_table()
    smooth_targets = set(filled_verts)
    for key in ('目_左', '目_右', '口'):
        if key in isl:
            lo_b, hi_b, _ = isl[key]
            for v in bm.verts:
                if (lo_b[0]-0.008 <= v.co.x <= hi_b[0]+0.008 and lo_b[2]-0.008 <= v.co.z <= hi_b[2]+0.008 and v.co.y < 0.0):
                    smooth_targets.add(v)
    target_list = [v for v in smooth_targets if v.is_valid and not v.is_boundary]
    for _ in range(18):
        nxt = {}
        for v in target_list:
            nbs = [e.other_vert(v).co for e in v.link_edges]
            if nbs: nxt[v] = v.co.lerp(sum(nbs, Vector((0, 0, 0))) / len(nbs), 0.65)
        for v, pos in nxt.items(): v.co = pos
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(o.data); bm.free(); o.data.update()
    return {'消した島の頂点': len(ids), '塞いだ境界辺': len(b_edges)}


def build_face_vrm(body, body_full, layout_json, atlas_dir, cell=0.0022, depth0=0.0016, layer_step=0.0004, hide_depth=0.030, name='顔の部品'):
    """face_atlas.py で切り出した帯画像と顔の配置.jsonから、肌の前後に動くShapeKey方式の顔部品を構築する（キャラ非依存）。"""
    lay = json.load(open(layout_json)); isl = head_islands(body_full)
    clean_stat = clean_and_fill_head_surface(body)
    tree, _ = _bvh(bpy.data.objects[body])
    c = lambda k: (isl[k][0] + isl[k][1]) / 2
    eL, eR, mo = c('目_左'), c('目_右'), c('口'); pe = lay['目印px']
    sx = float((eL[0] - eR[0]) / (pe['目_左'][0] - pe['目_右'][0]))
    ex_px = (pe['目_左'][0] + pe['目_右'][0]) / 2.0; ey_px = (pe['目_左'][1] + pe['目_右'][1]) / 2.0
    ez = float((eL[2] + eR[2]) / 2.0); sz = float((ez - mo[2]) / (pe['口'][1] - ey_px))
    X = lambda px: (px - ex_px) * sx; Z = lambda py: ez - (py - ey_px) * sz

    def skin_y_pt(x, z, fallback_y=None):
        best = None
        for ox, oz in ((0, 0), (0.0025, 0), (-0.0025, 0), (0, 0.0025), (0, -0.0025)):
            h = tree.ray_cast(Vector((x + ox, -1.0, z + oz)), Vector((0, 1, 0)), 3.0)
            if h[0] is not None and (best is None or h[0].y < best): best = h[0].y
        return best if best is not None else fallback_y

    def skin_grid(x0, x1, z0, z1):
        nx = max(2, int(round((x1 - x0) / cell))); nz = max(2, int(round((z1 - z0) / cell)))
        ys = np.full((nz + 1, nx + 1), np.nan)
        for j in range(nz + 1):
            for i in range(nx + 1):
                val = skin_y_pt(x0 + (x1 - x0) * i / nx, z1 - (z1 - z0) * j / nz)
                if val is not None: ys[j, i] = val
        if np.isnan(ys).all(): raise RuntimeError('顔の肌に光線が当たらない')
        ys = np.where(np.isnan(ys), np.nanmin(ys), ys)
        for _ in range(3):
            p = np.pad(ys, 1, mode='edge')
            ys = np.minimum(ys, (p[:-2, 1:-1] + p[2:, 1:-1] + p[1:-1, :-2] + p[1:-1, 2:] + 4 * ys) / 8.0)
        return nx, nz, ys

    mat_defs = [('顔_目_地', '目_地.png', 0), ('顔_目_黒目', '目_黒目.png', 1), ('顔_目_まつ毛', '目_まつ毛.png', 2), ('顔_口', '口.png', 2), ('顔_まゆ', 'まゆ.png', 3)]
    mats, mat_idx_map = [], {}
    for mi, (mname, png, q) in enumerate(mat_defs):
        im = load_image(os.path.join(atlas_dir, png), name=mname)
        m = mtoon(mname, image=im, shade=1.0, alpha='BLEND', double=True, queue=q)
        m.vrm_addon_extension.mtoon1.extensions.vrmc_materials_mtoon.transparent_with_z_write = False
        mats.append(m); mat_idx_map[mname] = mi

    cards_spec = []
    for side_tag, bkey, row in (('L', '目_左', 0), ('R', '目_右', 1)):
        for c_idx in range(7):
            cards_spec.append((f'eye_{side_tag}_{c_idx}', bkey, '顔_目_地', c_idx, 7, row, 2, 0 if c_idx == 0 else 2, c_idx == 0))
        cards_spec.append((f'iris_{side_tag}', bkey, '顔_目_黒目', 0, 7, row, 2, 1, True))
        cards_spec.append((f'lash_{side_tag}', bkey, '顔_目_まつ毛', 0, 7, row, 2, 2, True))
    for c_idx in range(5): cards_spec.append((f'brow_{c_idx}', 'まゆ', '顔_まゆ', c_idx, 5, 0, 1, 3, c_idx == 0))
    for c_idx in range(10): cards_spec.append((f'mouth_{c_idx}', '口', '顔_口', c_idx, 10, 0, 1, 2, c_idx == 0))

    grid_cache, verts, faces, uvs, fm, card_v_ranges, v_skin_y, v_front_y = {}, [], [], [], [], {}, [], []
    for cid, bkey, mname, c_idx, N, row, rows, lyr, vis in cards_spec:
        if bkey not in grid_cache:
            b = lay['四角px'][bkey]; x0, x1, z1, z0 = X(b[0]), X(b[2]), Z(b[1]), Z(b[3])
            grid_cache[bkey] = (x0, x1, z0, z1, *skin_grid(x0, x1, z0, z1))
        x0, x1, z0, z1, nx, nz, ys = grid_cache[bkey]; base = len(verts); f_off = -(depth0 + lyr * layer_step)
        for j in range(nz + 1):
            for i in range(nx + 1):
                sy = float(ys[j, i]); fy = sy + f_off
                verts.append((x0 + (x1 - x0) * i / nx, fy if vis else (sy + hide_depth), z1 - (z1 - z0) * j / nz))
                v_skin_y.append(sy); v_front_y.append(fy)
                uvs.append(((c_idx + i / nx) / N, 1.0 - (row + j / nz) / rows))
        mi = mat_idx_map[mname]
        for j in range(nz):
            for i in range(nx):
                a = base + j * (nx + 1) + i; faces.append((a, a + nx + 1, a + nx + 2, a + 1)); fm.append(mi)
        card_v_ranges[cid] = (base, len(verts), f_off)

    me = bpy.data.meshes.new(name); me.from_pydata(verts, [], faces); me.update()
    if name in bpy.data.objects: bpy.data.objects.remove(bpy.data.objects[name], do_unlink=True)
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    for m in mats: me.materials.append(m)
    uv_layer = me.uv_layers.new(name='絵')
    for p in me.polygons:
        p.material_index = fm[p.index]; p.use_smooth = True
        for li in p.loop_indices: uv_layer.data[li].uv = uvs[me.loops[li].vertex_index]

    basis_co = np.array(verts, dtype=np.float64); v_skin_y = np.array(v_skin_y, dtype=np.float64); v_front_y = np.array(v_front_y, dtype=np.float64)
    o.shape_key_add(name='Basis')
    def add_swap_key(kname, show_cards, hide_cards):
        kb = o.shape_key_add(name=kname, from_mix=False); co = basis_co.copy()
        for hc in hide_cards: s, e, _ = card_v_ranges[hc]; co[s:e, 1] = v_skin_y[s:e] + hide_depth
        for sc_id in show_cards: s, e, _ = card_v_ranges[sc_id]; co[s:e, 1] = v_front_y[s:e]
        kb.data.foreach_set('co', co.ravel().astype(np.float32)); kb.value = 0.0
    for side_tag in ('L', 'R'):
        open_set = [f'eye_{side_tag}_0', f'iris_{side_tag}', f'lash_{side_tag}']
        for c_idx, prefix in ((1, 'blink'), (2, 'smile'), (3, 'wide'), (4, 'jito'), (5, 'angry_eye'), (6, 'sad_eye')):
            add_swap_key(f'{prefix}_{side_tag}', [f'eye_{side_tag}_{c_idx}'], open_set)
    for c_idx, kname in ((1, 'brow_up'), (2, 'brow_angry'), (3, 'brow_sad'), (4, 'brow_happy')):
        add_swap_key(kname, [f'brow_{c_idx}'], ['brow_0'])
    for c_idx, kname in ((1, 'mouth_happy'), (2, 'mouth_surprised'), (3, 'mouth_angry'), (4, 'mouth_sad'), (5, 'aa'), (6, 'ih'), (7, 'ou'), (8, 'ee'), (9, 'oh')):
        add_swap_key(kname, [f'mouth_{c_idx}'], ['mouth_0'])
    dx_look = (grid_cache['目_左'][1] - grid_cache['目_左'][0]) * 0.11; dz_look = (grid_cache['目_左'][3] - grid_cache['目_左'][2]) * 0.09
    for kname, dx, dz in (('lookLeft', dx_look, 0.0), ('lookRight', -dx_look, 0.0), ('lookUp', 0.0, dz_look), ('lookDown', 0.0, -dz_look)):
        kb = o.shape_key_add(name=kname, from_mix=False); co = basis_co.copy()
        for side_tag in ('L', 'R'):
            s, e, f_off = card_v_ranges[f'iris_{side_tag}']
            for vi in range(s, e):
                nx_pt, nz_pt = co[vi, 0] + dx, co[vi, 2] + dz
                co[vi] = (nx_pt, min(skin_y_pt(nx_pt, nz_pt, v_skin_y[vi]), v_skin_y[vi]) + f_off, nz_pt)
        kb.data.foreach_set('co', co.ravel().astype(np.float32)); kb.value = 0.0
    kb_n = o.shape_key_add(name='neutral_hold', from_mix=False); co_n = basis_co.copy()
    s0, e0, _ = card_v_ranges['brow_0']; co_n[s0:e0, 1] -= 0.00002
    kb_n.data.foreach_set('co', co_n.ravel().astype(np.float32)); kb_n.value = 0.0
    o.active_shape_key_index = 0; me.update()
    return {'clean': clean_stat, '頂点': len(verts), '面': len(faces)}

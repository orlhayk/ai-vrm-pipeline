# 106 骨入れ: ポーズと確認の絵（Blenderの中で exec。lib106.py の後に読む）
import bpy, math, os, time
from mathutils import Vector, Matrix, Quaternion

AX = {'X': Vector((1, 0, 0)), 'Y': Vector((0, 1, 0)), 'Z': Vector((0, 0, 1))}


def reset_pose():
    arm = bpy.data.objects[ARM]
    for pb in arm.pose.bones:
        pb.rotation_mode = 'QUATERNION'
        pb.rotation_quaternion = (1, 0, 0, 0); pb.location = (0, 0, 0); pb.scale = (1, 1, 1)


def rot(bone, axis, deg):
    """基準の姿での世界の軸まわりに回す（親が回っていれば親といっしょに回った軸）"""
    arm = bpy.data.objects[ARM]; pb = arm.pose.bones[bone]
    Br = arm.data.bones[bone].matrix_local.to_3x3()
    R = Matrix.Rotation(math.radians(deg), 3, AX[axis])
    q = (Br.inverted() @ R @ Br).to_quaternion()
    pb.rotation_quaternion = q @ pb.rotation_quaternion


def move(bone, vec):
    arm = bpy.data.objects[ARM]; pb = arm.pose.bones[bone]
    Br = arm.data.bones[bone].matrix_local.to_3x3()
    pb.location = Br.inverted() @ Vector(vec)


def arms_down(deg=70):
    rot('upper_arm.L', 'Y', deg); rot('upper_arm.R', 'Y', -deg)


def P_tachi(): arms_down()
def P_banzai():
    rot('shoulder.L', 'Y', -15); rot('shoulder.R', 'Y', 15)
    rot('upper_arm.L', 'Y', -60); rot('upper_arm.R', 'Y', 60)
def P_hiji():
    arms_down(); rot('lower_arm.L', 'Z', -90); rot('lower_arm.R', 'Z', 90)
def P_hiza():
    arms_down(); rot('upper_leg.L', 'X', -90); rot('lower_leg.L', 'X', 90)
def P_shagamu():
    arms_down(60)
    for s in ('.L', '.R'):
        rot('upper_leg' + s, 'X', -45); rot('lower_leg' + s, 'X', 90); rot('foot' + s, 'X', -45)
    move('hips', (0, 0, -0.232))
def P_unazuki(): arms_down(); rot('head', 'X', 20)
def P_kashige(): arms_down(); rot('head', 'Y', 15)
def P_hineri():
    arms_down()
    for b in ('spine', 'chest', 'upperChest'): rot(b, 'Z', 10)
def P_T(): pass
def P_nigiru():
    for s, k in (('.L', 1), ('.R', -1)):
        for f in ('index', 'middle', 'ring', 'little'):
            for seg in ('proximal', 'intermediate', 'distal'):
                rot('%s_%s%s' % (f, seg, s), 'Y', 60 * k)
        for seg in ('proximal', 'intermediate', 'distal'):
            rot('thumb_%s%s' % (seg, s), 'Z', 25 * k)
def P_tekubi():
    rot('hand.L', 'Y', 45); rot('hand.R', 'Y', -45)

POSES = {'立ち': P_tachi, '腕上げ': P_banzai, 'ひじ90': P_hiji, 'ひざ上げ': P_hiza, 'しゃがむ': P_shagamu,
         'うなずき': P_unazuki, 'かしげ': P_kashige, 'ひねり': P_hineri, 'T': P_T, 'にぎる': P_nigiru, '手首': P_tekubi}

DIRS = {'正面': (0, -1, 0), 'ななめ': (0.7071, -0.7071, 0), '横': (1, 0, 0), '後ろ': (0, 1, 0),
        '後ろななめ': (0.7071, 0.7071, 0), '下ななめ': (0.5, -0.7, -0.5), '上': (0, -0.3, 1)}

# 寄り: 名前 → (ポーズ, 中心になる骨 or 座標, 大きさ, 方向のならび)
CLOSE = {
 '立ち':   [('肩わき', 'upper_arm.L', 0.55, ['正面', '後ろ']), ('手', 'hand.L', 0.30, ['正面', '横'])],
 '腕上げ': [('肩わき', 'upper_arm.L', 0.60, ['正面', '後ろ', 'ななめ']), ('胸', (0, 0, 1.2), 0.60, ['正面'])],
 'ひじ90': [('ひじ', 'lower_arm.L', 0.45, ['正面', '横', '後ろ']), ('手', 'hand.L', 0.30, ['正面', '横'])],
 'ひざ上げ': [('股ひざ', (0.07, -0.15, 0.75), 0.75, ['正面', '横', '後ろ', 'ななめ'])],
 'しゃがむ': [('股ひざ', (0.0, -0.1, 0.45), 0.9, ['正面', '横', '後ろ'])],
 'うなずき': [('首', (0, 0, 1.38), 0.45, ['正面', '横', '後ろ'])],
 'かしげ': [('首', (0, 0, 1.38), 0.45, ['正面', '横', '後ろ'])],
 'ひねり': [('胴', (0, 0, 1.1), 0.8, ['正面', '横', '後ろ'])],
 'にぎる': [('手', 'hand.L', 0.26, ['正面', '上', '下ななめ'])],
 '手首': [('手', 'hand.L', 0.40, ['正面', '後ろ'])],
}

_state = {}


def cam_begin():
    sc = bpy.context.scene; r = sc.render
    _state['old'] = (sc.camera, r.resolution_x, r.resolution_y, r.resolution_percentage, r.filepath, r.image_settings.file_format)
    cd = bpy.data.objects['cam84'].data.copy(); cd.type = 'ORTHO'; cd.name = 'cam106_tmp'
    cam = bpy.data.objects.new('cam106_tmp', cd); sc.collection.objects.link(cam)
    _state['cam'] = cam; sc.camera = cam
    r.image_settings.file_format = 'PNG'; r.resolution_percentage = 100


def cam_end():
    sc = bpy.context.scene; r = sc.render
    cam = _state.pop('cam'); cd = cam.data
    sc.camera, r.resolution_x, r.resolution_y, r.resolution_percentage, r.filepath, r.image_settings.file_format = _state.pop('old')
    bpy.data.objects.remove(cam); bpy.data.cameras.remove(cd)


def shot(path, center, scale, direction, res=(800, 1000)):
    sc = bpy.context.scene; cam = _state['cam']
    d = Vector(direction).normalized(); c = Vector(center)
    cam.data.ortho_scale = scale
    cam.location = c + d * 3
    cam.rotation_euler = (-d).to_track_quat('-Z', 'Y').to_euler()
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def set_keys(vals):
    """同じ名前の形キーを、全部の物で同じ値に（ドライバーで動くキーは触らない）"""
    n = 0
    for k in bpy.data.shape_keys:
        driven = set()
        if k.animation_data:
            for d in k.animation_data.drivers: driven.add(d.data_path)
        for kb in k.key_blocks:
            if kb.name in vals and ('key_blocks["%s"].value' % kb.name) not in driven:
                kb.value = vals[kb.name]; n += 1
    return n


def jobs_for(tag, poses, full=True, close=True):
    out = []
    for p in poses:
        if full:
            for dn in ('正面', 'ななめ', '横', '後ろ'):
                out.append((p, '%s/%s_全身_%s.png' % (tag, p, dn), (0, 0.0, 0.92), 2.0, DIRS[dn], (800, 1000)))
        if close:
            for (nm, cen, sca, dl) in CLOSE.get(p, []):
                for dn in dl:
                    out.append((p, '%s/%s_寄り_%s_%s.png' % (tag, p, nm, dn), cen, sca, DIRS[dn], (800, 800)))
    return out


def run_queue(jobs, logname, per_tick=2, keys=None):
    """タイマーで少しずつレンダーする。進みはログへ"""
    logp = WORK + logname
    open(logp, 'w').write('start %d\n' % len(jobs))
    q = list(jobs); st = {'pose': None, 'begun': False}

    def tick():
        try:
            if not st['begun']:
                cam_begin(); st['begun'] = True
            for _ in range(per_tick):
                if not q:
                    reset_pose(); set_keys({k: 0.0 for k in (keys or {})})
                    cam_end(); bpy.context.view_layer.update()
                    open(logp, 'a').write('DONE\n'); return None
                p, rel, cen, sca, d, res = q.pop(0)
                if st['pose'] != p:
                    reset_pose(); POSES[p](); st['pose'] = p
                    if keys: set_keys(keys)
                    bpy.context.view_layer.update()
                if isinstance(cen, str):
                    arm = bpy.data.objects[ARM]; pb = arm.pose.bones[cen]
                    cen = arm.matrix_world @ ((pb.head + pb.tail) / 2)
                path = WORK + 'koma/' + rel
                os.makedirs(os.path.dirname(path), exist_ok=True)
                shot(path, cen, sca, d, res)
                open(logp, 'a').write(rel + '\n')
            return 0.05
        except Exception as e:
            import traceback
            open(logp, 'a').write('ERROR ' + traceback.format_exc() + '\n')
            try: cam_end()
            except Exception: pass
            return None
    bpy.app.timers.register(tick, first_interval=0.1)

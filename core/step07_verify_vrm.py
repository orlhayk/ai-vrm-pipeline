import bpy, os, sys, json, math, addon_utils
import numpy as np
from mathutils import Vector, Matrix, Quaternion, Euler

KIT_LIB = os.environ.get('VRM_RYOUSAN_LIB', os.path.join(os.path.dirname(__file__), 'ryousan_lib.py'))
WORK = os.environ.get('VRM_WORK_DIR', './work/character_run')
VRM_PATH = os.path.join(WORK, '05_VRM/候補A_量産実証2体目.vrm')
OUT_DIR = os.path.join(WORK, '記録/検品/VRM実物')
os.makedirs(OUT_DIR, exist_ok=True)

exec(open(KIT_LIB).read())
for m in addon_utils.modules():
    if 'vrm' in m.__name__.lower():
        addon_utils.enable(m.__name__, default_set=True, persistent=False)
        break

clear_scene()
bpy.ops.import_scene.vrm(filepath=VRM_PATH)

arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE')
meshes = [o.name for o in bpy.data.objects if o.type == 'MESH' and not o.hide_render]
print('REIMPORTED_VRM:', arm.name, 'MESHES:', meshes)

# EEVEEのスペキュラ反射を抑えてMToon本来の色味で見る
for nm in meshes:
    ob = bpy.data.objects[nm]
    for m in ob.data.materials:
        if m and m.use_nodes:
            for nd in m.node_tree.nodes:
                if nd.type == 'BSDF_PRINCIPLED':
                    if 'Roughness' in nd.inputs: nd.inputs['Roughness'].default_value = 1.0
                    if 'Specular IOR Level' in nd.inputs: nd.inputs['Specular IOR Level'].default_value = 0.0

# 1) 全方向（6方向）撮影（正方形解像度で頭頂から靴底まで見切れなし）
full_box = ([-0.68, -0.25, -0.02], [0.68, 0.25, 1.58])
render_views(meshes, OUT_DIR, 'dir', views=('正面', '後ろ', '左', '右', '斜め上', '後ろ斜め'), res=(720, 720), box=full_box, shading='eevee', pad=1.08)

# 2) VRM 1.0 全18標準表情を VRM拡張バインド経由で再現して撮影
face_obj = next(o for o in bpy.data.objects if o.type == 'MESH' and o.data.shape_keys and len(o.data.shape_keys.key_blocks) > 10)
kb = face_obj.data.shape_keys.key_blocks
v1 = arm.data.vrm_addon_extension.vrm1
preset = v1.expressions.preset

hm = head_measure(next(n for n in meshes if '素体' in n))
head_box = ([-0.135, -0.14, hm['neck_z'] - 0.035], [0.135, 0.14, hm['top_z'] + 0.025])

expr_order = [
    ('01_neutral', 'neutral'), ('02_happy', 'happy'), ('03_angry', 'angry'),
    ('04_sad', 'sad'), ('05_relaxed', 'relaxed'), ('06_surprised', 'surprised'),
    ('07_blink', 'blink'), ('08_blinkLeft', 'blink_left'), ('09_blinkRight', 'blink_right'),
    ('10_aa', 'aa'), ('11_ih', 'ih'), ('12_ou', 'ou'),
    ('13_ee', 'ee'), ('14_oh', 'oh'), ('15_lookLeft', 'look_left'),
    ('16_lookRight', 'look_right'), ('17_lookUp', 'look_up'), ('18_lookDown', 'look_down'),
]

for tag, prop_nm in expr_order:
    for k in kb[1:]:
        k.value = 0.0
    ex = getattr(preset, prop_nm)
    for b in ex.morph_target_binds:
        if b.index in kb:
            kb[b.index].value = b.weight
    bpy.context.view_layer.update()
    render_views(meshes, OUT_DIR, f'expr_{tag}', views=('正面',), res=(380, 380), box=head_box, shading='eevee', pad=1.02)

for k in kb[1:]:
    k.value = 0.0

# 3) 動き検品（自然立ち・歩く・走る・ひざ上げ・ひねり＆指曲げ）
# 世界座標系での回転をボーンのローカル回転へ正確に変換して適用するヘルパー
REST = {b.name: (arm.matrix_world @ b.matrix_local).copy() for b in arm.data.bones}

def reset_pose():
    for pb in arm.pose.bones:
        pb.rotation_mode = 'QUATERNION'
        pb.rotation_quaternion = Quaternion((1, 0, 0, 0))
        pb.location = Vector((0, 0, 0))
        pb.scale = Vector((1, 1, 1))
    for k in kb[1:]:
        k.value = 0.0

def rot_world(bname, axis_char, deg):
    if bname not in arm.pose.bones: return
    pb = arm.pose.bones[bname]
    Rw = Matrix.Rotation(math.radians(deg), 3, axis_char)
    Br = REST[bname].to_3x3()
    q_loc = (Br.inverted() @ Rw @ Br).to_quaternion()
    pb.rotation_quaternion = pb.rotation_quaternion @ q_loc

def apply_expr(prop_nm):
    ex = getattr(preset, prop_nm)
    for b in ex.morph_target_binds:
        if b.index in kb:
            kb[b.index].value = b.weight

def pose_stand():
    reset_pose()
    # Tポーズ(腕が真横+X/-X)から自然に腕を下ろす: 正面-Yから見て左腕(+X)を下げるには Y軸まわりに +68度
    rot_world('upper_arm.L', 'Y', 68)
    rot_world('upper_arm.R', 'Y', -68)
    rot_world('lower_arm.L', 'Z', -10)
    rot_world('lower_arm.R', 'Z', 10)
    # 軽く指を丸める
    for s, sg in (('.L', 1), ('.R', -1)):
        for f in ('index', 'middle', 'ring', 'little'):
            for seg in ('proximal', 'intermediate', 'distal'):
                rot_world(f'{f}_{seg}{s}', 'Y', 14 * sg)

def pose_walk():
    pose_stand()
    # 歩く（左足前・右足後ろ・右腕前・左腕後ろ）
    # 正面は -Y。太ももを前(-Y)へ振り上げるのは X軸まわり: +Z から -Y へ？
    # 右手系: X=(1,0,0), Y=(0,1,0), Z=(0,0,1)。脚は下(-Z)へ伸びている (0,0,-1)。
    # X軸まわり +θ 回転: (0, y, z) -> (0, y*cos - z*sin, y*sin + z*cos)。z=-1 のとき +θ で y = +sin(+Y=後ろ)！
    # よって脚を前(-Y)へ出すには X軸まわり マイナス角度 (-θ)！膝を後ろ(+Y)へ曲げるには X軸まわり プラス角度 (+θ)！
    rot_world('upper_leg.L', 'X', -28)
    rot_world('lower_leg.L', 'X', 22)
    rot_world('foot.L', 'X', -8)
    rot_world('upper_leg.R', 'X', 22)
    rot_world('lower_leg.R', 'X', 28)
    rot_world('foot.R', 'X', 12)
    # 下ろした腕(ほぼ-Z向き)を前(-Y)へ振るのは X軸 -θ、後ろ(+Y)へ振るのは +θ
    rot_world('upper_arm.R', 'X', -24)
    rot_world('lower_arm.R', 'X', -18)
    rot_world('upper_arm.L', 'X', 20)
    rot_world('lower_arm.L', 'X', -10)
    rot_world('hips', 'Z', -6)
    rot_world('chest', 'Z', 6)
    apply_expr('happy')

def pose_run():
    reset_pose()
    rot_world('upper_arm.L', 'Y', 62)
    rot_world('upper_arm.R', 'Y', -62)
    # 走る（前傾＋大きなストライド＋肘曲げ＋髪のなびき）
    rot_world('spine', 'X', 12)
    rot_world('chest', 'X', 8)
    rot_world('head', 'X', -12)
    rot_world('upper_leg.R', 'X', -52)
    rot_world('lower_leg.R', 'X', 65)
    rot_world('upper_leg.L', 'X', 34)
    rot_world('lower_leg.L', 'X', 58)
    rot_world('upper_arm.L', 'X', -42)
    rot_world('lower_arm.L', 'X', -70)
    rot_world('upper_arm.R', 'X', 36)
    rot_world('lower_arm.R', 'X', -65)
    # 髪の毛先の後ろなびき表現
    for pb in arm.pose.bones:
        if pb.name.startswith('hair_'):
            rot_world(pb.name, 'X', 10)
    apply_expr('aa')

def pose_knee_up():
    pose_stand()
    # 左ひざを大きく上げる（75度）→ ショートパンツと素体の突き抜け・裾の破綻テスト
    rot_world('upper_leg.L', 'X', -75)
    rot_world('lower_leg.L', 'X', 85)
    rot_world('foot.L', 'X', 10)
    rot_world('upper_arm.L', 'Y', -30)
    rot_world('lower_arm.L', 'X', -45)
    apply_expr('surprised')

def pose_twist():
    pose_stand()
    # 体をひねる＋首振り＋片手上げ＆指握りテスト
    rot_world('hips', 'Z', 20)
    rot_world('spine', 'Z', 14)
    rot_world('chest', 'Z', 12)
    rot_world('head', 'Z', -18)
    rot_world('upper_leg.L', 'Z', -18)
    rot_world('upper_leg.R', 'Z', -18)
    # 右手を上げてグッと握る
    rot_world('upper_arm.R', 'Y', 95)
    rot_world('lower_arm.R', 'Z', 55)
    for f in ('index', 'middle', 'ring', 'little'):
        for seg in ('proximal', 'intermediate', 'distal'):
            rot_world(f'{f}_{seg}.R', 'Y', -55)
    rot_world('thumb_intermediate.R', 'Z', -35)
    # 髪の横揺れ
    for pb in arm.pose.bones:
        if pb.name.startswith('hair_'):
            rot_world(pb.name, 'Y', 8)
    apply_expr('relaxed')

motion_specs = [
    ('01_立ち', pose_stand, ('正面', '左')),
    ('02_歩く', pose_walk, ('斜め上', '左')),
    ('03_走る', pose_run, ('斜め上', '左')),
    ('04_ひざ上げ', pose_knee_up, ('正面', '左')),
    ('05_ひねり', pose_twist, ('正面', '後ろ斜め')),
]

pose_box = ([-0.50, -0.58, -0.02], [0.50, 0.58, 1.58])
for mtag, fn, vws in motion_specs:
    fn()
    bpy.context.view_layer.update()
    render_views(meshes, OUT_DIR, f'mot_{mtag}', views=vws, res=(720, 720), box=pose_box, shading='eevee', pad=1.08)

reset_pose()
print('VERIFY_RENDERS_DONE')

# 106 骨入れ: 旧い骨(人型骨)を写して、今の体の関節へ合わせる
import bpy, json
from mathutils import Vector, Matrix

OLD = '人型骨'
NEW = '候補6_骨_106'

# 今の体から測った関節（左側。右は鏡写し）。単位 m、正面 -Y、上 +Z
L = {
 'shoulder':   ((0.022, 0.030, 1.275), (0.125, 0.038, 1.255)),
 'upper_arm':  ((0.125, 0.038, 1.255), (0.305, 0.039, 1.253)),
 'lower_arm':  ((0.305, 0.039, 1.253), (0.490, 0.034, 1.254)),
 'hand':       ((0.490, 0.034, 1.254), (0.578, 0.030, 1.254)),
 'thumb_proximal':     ((0.512, 0.012, 1.250), (0.545, -0.002, 1.248)),
 'thumb_intermediate': ((0.545, -0.002, 1.248), (0.572, -0.011, 1.245)),
 'thumb_distal':       ((0.572, -0.011, 1.245), (0.596, -0.021, 1.243)),
 'index_proximal':     ((0.578, 0.0105, 1.255), (0.607, 0.0105, 1.255)),
 'index_intermediate': ((0.607, 0.0105, 1.255), (0.626, 0.0100, 1.255)),
 'index_distal':       ((0.626, 0.0100, 1.255), (0.641, 0.0090, 1.256)),
 'middle_proximal':     ((0.580, 0.028, 1.255), (0.611, 0.028, 1.255)),
 'middle_intermediate': ((0.611, 0.028, 1.255), (0.631, 0.028, 1.255)),
 'middle_distal':       ((0.631, 0.028, 1.255), (0.649, 0.028, 1.256)),
 'ring_proximal':     ((0.578, 0.045, 1.254), (0.607, 0.045, 1.254)),
 'ring_intermediate': ((0.607, 0.045, 1.254), (0.626, 0.046, 1.254)),
 'ring_distal':       ((0.626, 0.046, 1.254), (0.641, 0.047, 1.255)),
 'little_proximal':     ((0.570, 0.061, 1.252), (0.592, 0.062, 1.251)),
 'little_intermediate': ((0.592, 0.062, 1.251), (0.607, 0.063, 1.251)),
 'little_distal':       ((0.607, 0.063, 1.251), (0.620, 0.063, 1.252)),
 'upper_leg':  ((0.075, 0.005, 0.875), (0.068, 0.008, 0.500)),
 'lower_leg':  ((0.068, 0.008, 0.500), (0.068, 0.030, 0.085)),
 'foot':       ((0.068, 0.030, 0.085), (0.068, -0.085, 0.022)),
 'toes':       ((0.068, -0.085, 0.022), (0.068, -0.135, 0.022)),
 'eye':        ((0.047, -0.060, 1.449), (0.047, -0.085, 1.449)),
}
C = {
 'hips':       ((0, 0.005, 0.880), (0, 0.008, 0.960)),
 'spine':      ((0, 0.008, 0.960), (0, 0.005, 1.060)),
 'chest':      ((0, 0.005, 1.060), (0, 0.012, 1.160)),
 'upperChest': ((0, 0.012, 1.160), (0, 0.022, 1.305)),
 'neck':       ((0, 0.022, 1.305), (0, 0.012, 1.375)),
 'head':       ((0, 0.012, 1.375), (0, 0.012, 1.600)),
 'jaw':        ((0, 0.000, 1.395), (0, -0.060, 1.365)),
}
pos = {k: (Vector(a), Vector(b)) for k, (a, b) in C.items()}
for k, (a, b) in L.items():
    pos[k + '.L'] = (Vector(a), Vector(b))
    pos[k + '.R'] = (Vector((-a[0], a[1], a[2])), Vector((-b[0], b[1], b[2])))

old = bpy.data.objects[OLD]
assert set(pos) == set(b.name for b in old.data.bones), set(pos) ^ set(b.name for b in old.data.bones)

if NEW in bpy.data.objects:
    raise RuntimeError('すでにある')
new = old.copy(); new.data = old.data.copy(); new.name = NEW; new.data.name = NEW
col = bpy.data.collections.new('106_骨')
bpy.context.scene.collection.children.link(col)
col.objects.link(new)
new.matrix_world = Matrix.Identity(4)

fit = {}
for b in old.data.bones:
    B = b.matrix_local.copy()
    h, t = pos[b.name]
    d_new = (t - h).normalized()
    d_old = B.to_3x3().col[1].normalized()
    q = d_old.rotation_difference(d_new)
    R = q.to_matrix() @ B.to_3x3()
    P = Matrix.Translation(h) @ R.to_4x4()
    fit[b.name] = {'P': [list(r) for r in P], 'B': [list(r) for r in B],
                   'ratio': (t - h).length / b.length, 'head': list(h), 'tail': list(t)}

vl = bpy.context.view_layer
for o in vl.objects: o.select_set(False)
vl.objects.active = new; new.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
for eb in new.data.edit_bones:
    h, t = pos[eb.name]
    eb.use_connect = False
    eb.head = h; eb.tail = t
    P = Matrix(fit[eb.name]['P'])
    eb.align_roll(P.to_3x3().col[2])
bpy.ops.object.mode_set(mode='OBJECT')
err = 0
for b in new.data.bones:
    P = Matrix(fit[b.name]['P'])
    e = max(abs(b.matrix_local[i][j] - P[i][j]) for i in range(3) for j in range(4))
    err = max(err, e)
    fit[b.name]['P'] = [list(r) for r in b.matrix_local]  # 実際の値を正にする
print('rest matrix max diff', err)
new.show_in_front = True
json.dump(fit, open('./work/mcp_workspace/106_rig/fit.json', 'w'))
print('bones', len(new.data.bones))

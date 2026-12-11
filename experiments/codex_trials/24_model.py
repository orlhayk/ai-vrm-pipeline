"""依頼23のA・Tを読み、姿勢と単色を別ファイルに保存する。"""
import hashlib
import json
import math
from pathlib import Path
import sys

import bpy
from mathutils import Quaternion, Vector
from mathutils.bvhtree import BVHTree

out = Path('out/24_直しと色')
previous = next(Path('out').glob('16*/23*/着せ付け_袖調整'))
control = Path('scripts/13_views.py').read_text()
fit = Path('scripts/16_garment_fit_23.py').read_text()
exec(control[control.index('def turn('):control.index("if job=='計測':")])
exec(fit[fit.index('def evaluated_triangles'):fit.index('\nreset()\nbpy.context.view_layer.update()')])
palette = {'シャツ': (236,224,199), 'スカート': (162,147,137),
           'パーカー': (206,169,166), '靴下': (248,246,240), '靴': (99,66,49)}
def linear(v):
    v /= 255
    return v/12.92 if v <= .04045 else ((v+.055)/1.055)**2.4

def material(name, rgb):
    m = bpy.data.materials.new(name)
    m.diffuse_color = (*map(linear,rgb),1)
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    light = t.nodes.new('ShaderNodeBsdfDiffuse')
    bw = t.nodes.new('ShaderNodeShaderToRGB')
    ramp = t.nodes.new('ShaderNodeValToRGB')
    ramp.color_ramp.interpolation = 'CONSTANT'
    ramp.color_ramp.elements[0].color = (*(linear(v)*.60 for v in rgb),1)
    ramp.color_ramp.elements[1].position = .36
    ramp.color_ramp.elements[1].color = m.diffuse_color
    emission = t.nodes.new('ShaderNodeEmission')
    output = t.nodes.new('ShaderNodeOutputMaterial')
    for a,b in ((light.outputs[0],bw.inputs[0]),(bw.outputs[0],ramp.inputs[0]),
                (ramp.outputs[0],emission.inputs[0]),(emission.outputs[0],output.inputs[0])):
        t.links.new(a,b)
    return m

def standing(weight=False):
    reset()
    for side, sign in (('L',1),('R',-1)):
        bone = rig.data.bones['upper_arm.'+side]
        d = bone.tail_local-bone.head_local
        angle = math.degrees(math.atan2(abs(d.x),-d.z))
        turn(bone.name,(0,1,0),sign*(angle-14))
        turn('lower_arm.'+side,(1,0,0),-9)
        turn('hand.'+side,(1,0,0),4)
    for bone in rig.pose.bones:
        bone.location = (0,0,0)
        if bone.name.startswith(('index_','middle_','ring_','little_')):
            turn(bone.name,(0,1,0),12 if bone.name.endswith('.L') else -12)
    if weight:
        b = rig.pose.bones['hips']
        b.location = b.bone.matrix_local.to_quaternion().inverted()@Vector((.018,0,0))
        turn('spine',(0,1,0),-2)
        turn('neck',(0,1,0),3)
    bpy.context.view_layer.update()

def landmarks():
    names = ['head','chest','hips','foot.L','foot.R','hand.L','hand.R']
    p = {name: list(rig.matrix_world@rig.pose.bones[name].head) for name in names if name in rig.pose.bones}
    ankle = (p['foot.L'][1]+p['foot.R'][1])/2
    return {'XYZ_m':p,'前傾度':math.degrees(math.atan2(ankle-p['head'][1],p['head'][2]-p['foot.L'][2]))}

def objects():
    return [o for o in bpy.context.scene.objects if o.type=='MESH']

def save(name):
    path = out/name
    assert not path.exists(), path
    bpy.ops.wm.save_as_mainfile(filepath=str(path.resolve()))

def open_basis(kind):
    global rig, scene, shirt, skirt, hood
    bpy.ops.wm.open_mainfile(filepath=str(next(previous.glob(f'*_{kind}.blend')).resolve()))
    scene = bpy.context.scene
    rig = bpy.data.objects['人型骨']
    shirt = bpy.data.objects['依頼20 シャツ候補3']
    skirt = bpy.data.objects['依頼23 プリーツスカート']
    hood = bpy.data.objects['依頼23 前開きパーカー']

def expressions():
    result = {}
    keys = list(json.loads(next(Path('out').glob('F06*/曲面追従版/07_three-vrm.json')).read_text())['expressions'])
    assert len(keys)==19
    for exp in keys:
        digest = hashlib.sha256()
        count = 0
        for obj in sorted(objects(),key=lambda o:o.name):
            blocks = obj.data.shape_keys
            if blocks and exp in blocks.key_blocks:
                digest.update(obj.name.encode())
                digest.update(bytes(memoryview(_coords(blocks.key_blocks[exp]))))
                count += 1
        result[exp] = [count,digest.hexdigest()]
    return result

def _coords(key):
    from array import array
    data = array('f',[0])*(3*len(key.data))
    key.data.foreach_get('co',data)
    return data

def recolor():
    for label,obj in zip(('シャツ','スカート','パーカー'),(shirt,skirt,hood)):
        assign(obj,label)
    for obj in objects():
        if obj not in (shirt,skirt,hood):
            if '靴下' in obj.name: assign(obj,'靴下')
            elif any(w in obj.name for w in ('ローファー','靴')): assign(obj,'靴')

def assign(obj,label):
    obj.data.materials.clear()
    obj.data.materials.append(bpy.data.materials.get('24 '+label) or material('24 '+label,palette[label]))

def hem():
    mat = shirt.matrix_world
    z = min((mat@v.co).z for v in shirt.data.vertices if abs((mat@v.co).x)<.11)
    belt = bpy.data.objects['写し 丈調整 腰帯']
    top = max((belt.matrix_world@v.co).z for v in belt.data.vertices)
    for v in shirt.data.vertices:
        p = mat@v.co
        if p.z<z+.023:
            p.z -= .002*max(0,1-(p.z-z)/.023)
            v.co = mat.inverted()@p
    return [(top-z)*1000,(top-min((mat@v.co).z for v in shirt.data.vertices if abs((mat@v.co).x)<.11))*1000]

if not (out/'候補6_v2_服と色_T基準.blend').exists():
    open_basis('Tポーズ')
    recolor()
    hem()
    save('候補6_v2_服と色_T基準.blend')
open_basis('A')
before = expressions()
reset()
arms(-55)
bpy.context.view_layer.update()
old = landmarks()
reset()
recolor()
depth = hem()
after = expressions()
with (out/'09_顔が同じか.json').open('x') as f:
    json.dump({k: {'頂点データ一致':before[k]==v,'対象メッシュ':v[0]} for k,v in after.items()},f,ensure_ascii=False)
save('候補6_v2_服と色_A原本.blend')
standing()
normal = landmarks()
standing(True)
weighted = landmarks()
save('候補6_v2_服と色.blend')
with (out/'計測.json').open('x') as f:
    json.dump({'前':old,'後':normal,'片足荷重':weighted,'裾mm':depth,'材質RGB指定':palette,
               '旧指定':'両肩の外旋補正なしで上腕にワールドY軸55度の一律回転。A原本の前後成分は補正されない。'},
              f,ensure_ascii=False,indent=2)

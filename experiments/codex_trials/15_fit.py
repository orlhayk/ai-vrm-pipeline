import bpy, bmesh, json, math, sys
from pathlib import Path
from collections import defaultdict
from mathutils import Vector, Quaternion
from mathutils.bvhtree import BVHTree
from mathutils.geometry import barycentric_transform
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
from assemble_parts_09 import shoot, VIEWS

out = Path('out/15_服を着せる').resolve()
source_file = out/'旧服の作業用写し.blend'
if '--revised' in sys.argv:
    out = out/('試行3' if '--clean-weights' in sys.argv else '試行2')
    out.mkdir(exist_ok=True)
frames = out/'コマ'
frames.mkdir(exist_ok=True)
mode = sys.argv[-1]
scene = bpy.context.scene
rig = bpy.data.objects['人型骨']
body = bpy.data.objects['旧H1・F06 ＋ B-A_2']
source = Path('scripts/13_views.py').read_text()
exec(source[source.index('def turn('):source.index("if job=='計測':")].replace('-70+130*f','-70+150*f'))
source = Path('scripts/13_checks.py').read_text()
exec(source[source.index('def section('):source.index('for name in names:')])
audit = {}
if '--revised' in sys.argv:
    original_arms = arms
    def arms(angle,axis=(0,1,0)):
        original_arms(angle,axis)
        if mode == 'A':
            for side,sign in [('L',1),('R',-1)]:
                b=rig.pose.bones['upper_arm.'+side]
                d=b.bone.tail_local-b.bone.head_local
                correction=math.degrees(math.atan2(-d.z,abs(d.x)))
                q=b.bone.matrix_local.to_quaternion().inverted()@Vector((0,1,0))
                b.rotation_quaternion=Quaternion(q,-sign*math.radians(correction))@b.rotation_quaternion
    settings = Path('scripts/13_views.py').read_text()
    lighting = settings[settings.index("    s.eevee.taa_render_samples"):settings.index("    d=s.display.shading")]
    def apply_lighting(s):
        exec(lighting.replace('\n    ','\n').lstrip(), {'s':s,'bpy':bpy,'Vector':Vector})
    apply_lighting(scene)


def mesh_data(obj):
    e = obj.evaluated_get(bpy.context.evaluated_depsgraph_get())
    e.data.calc_loop_triangles()
    return [e.matrix_world @ v.co for v in e.data.vertices], [tuple(f.vertices) for f in e.data.loop_triangles]

def photo(name, view=0, center=(0,0,.9), scale=2.1, size=1000, gray=False):
    if (frames/(name+'.png')).exists():
        return
    scene.render.engine = 'BLENDER_WORKBENCH' if gray or '--revised' not in sys.argv else 'BLENDER_EEVEE'
    scene.eevee.taa_render_samples = 8
    scene.render.image_settings.file_format = 'PNG'
    scene.render.resolution_percentage = 100
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.display.shading.color_type = 'SINGLE' if gray else 'MATERIAL'
    scene.display.shading.light = 'STUDIO'
    scene.display.shading.show_cavity = True
    shoot(scene.camera, frames/(name+'.png'), *VIEWS[view][1:], target=center, scale=scale)

def pose(name, strength=1, fixed=True):
    set_pose(name, strength)
    if name in ('指さし','ピース'):
        set_pose('握る', strength)
        straight = ('index_', 'middle_') if name == 'ピース' else ('index_',)
        for bone in rig.pose.bones:
            if bone.name.startswith(straight):
                bone.rotation_quaternion = (1,0,0,0)
    if fixed and name in ('握る','指さし','ピース'):
        for side, sign in [('L',1),('R',-1)]:
            for joint, angle in [('proximal',17),('intermediate',22),('distal',12)]:
                turn('thumb_'+joint+'.'+side,(0,1,0),sign*angle*strength)
    if name == 'A':
        reset()
    bpy.context.view_layer.update()

def tree(points, faces):
    return BVHTree.FromPolygons(points, faces, all_triangles=True)

def face_snapshot():
    cfg = json.loads(next(Path('out').glob('F06*/曲面追従版/07_three-vrm.json')).read_text())
    objs = [o for o in scene.objects if o.type=='MESH' and o.data.shape_keys and not o.hide_render]
    ids = {o.name: np.arange(len(o.data.vertices)) for o in objs}
    ids[body.name] = [v.index for v in body.data.vertices if (body.matrix_world @ v.co).z >= 1.458]
    values = {}
    for state in ['通常',*cfg['expressions']]:
        for o in objs:
            for k in list(o.data.shape_keys.key_blocks)[1:]:
                k.value = float(state == k.name)
        bpy.context.view_layer.update()
        deps = bpy.context.evaluated_depsgraph_get()
        points = []
        for o in objs:
            e = o.evaluated_get(deps)
            points.extend(e.matrix_world @ e.data.vertices[int(i)].co for i in ids[o.name])
        values[state] = np.array(points)
    for o in objs:
        for k in list(o.data.shape_keys.key_blocks)[1:]:
            k.value = 0
    return values

if mode == 'A':
    for fixed, tag in [(False,'前'),(True,'後')]:
        for state in ('握る','立ち','指さし','ピース'):
            pose(state, fixed=fixed)
            center = rig.pose.bones['hand.L'].head.copy()
            points, faces = mesh_data(body)
            hand = [f for f in faces if all((points[i]-center).length < .16 for i in f)]
            surface = tree(points, hand)
            audit[tag+state] = sum(i<j and not set(hand[i])&set(hand[j]) for i,j in surface.overlap(surface))
            for view in (0,2):
                photo('親指_'+tag+state+str(view),view,center,.31,gray=True)
    pose('立ち')
    standing_data, triangles = mesh_data(body)
    triangles = np.array(triangles)
    standing = np.array(standing_data)
    chest = (abs(standing[:,0])<.104)&(standing[:,2]>1.15)&(standing[:,2]<1.337)
    for state in ('立ち','腕上げ','腕前'):
        pose(state)
        points = np.array(mesh_data(body)[0])
        bone = rig.pose.bones['upper_arm.L']
        axis = np.array((bone.tail-bone.head).normalized())
        audit[state] = {'肩断面':section(points,np.array(bone.head)+axis*.019,axis,.073),
                       '胸最大移動mm':float(np.linalg.norm(points[chest]-standing[chest],axis=1).max()*1000)}
        if state != '立ち':
            for view in (0,3):
                photo('肩_'+state+str(view),view,(.15,0,1.32),.5,gray=True)
    pose('A')
    face_before = face_snapshot()

# Map the legacy shell from the old body onto the corresponding region of the T reference.
# The A file uses the inverse of the T pose's blended skinning matrix for each new vertex.
pose('A')
if mode == 'A':
    for side, sign in [('L',1),('R',-1)]:
        arm = rig.pose.bones['upper_arm.'+side]
        direction = arm.tail-arm.head
        angle = math.degrees(math.atan2(-direction.z, abs(direction.x)))
        turn(arm.name,(0,1,0),-sign*angle)
    bpy.context.view_layer.update()
target_pts, target_faces = mesh_data(body)
target_tree = tree(target_pts,target_faces)
bone_matrices = {b.name:np.array(b.matrix @ b.bone.matrix_local.inverted()) for b in rig.pose.bones}
with bpy.data.libraries.load(str(source_file), link=False) as (before, after):
    after.objects = list(before.objects)
oldbody = next(o for o in after.objects if '身体・着せ替え用' in o.name)
oldbody.data.calc_loop_triangles()
old_pts = [v.co.copy() for v in oldbody.data.vertices]
old_faces = [tuple(f.vertices) for f in oldbody.data.loop_triangles]
old_tree = tree(old_pts,old_faces)
groups = [g.name for g in body.vertex_groups]
weights = [{groups[g.group]:g.weight for g in v.groups if groups[g.group] in bone_matrices} for v in body.data.vertices]
garments = defaultdict(list)
source_names = {'パーカー内側':'シャツ','前開き':'シャツ予備','プリーツ':'スカート','丈調整 腰帯':'スカート',
                '複製した靴下':'靴下','ローファー':'靴','P2 パーカー':'パーカー'}
geo_stats = {}

def place(obj,label,points,from_old):
    scene.collection.objects.link(obj)
    if from_old and '--clean-weights' in sys.argv:
        # Evaluated library meshes can retain deform indices from the old rig.
        mesh_edit = bmesh.new()
        mesh_edit.from_mesh(obj.data)
        layer = mesh_edit.verts.layers.deform.active
        if layer is not None:
            mesh_edit.verts.layers.deform.remove(layer)
            mesh_edit.to_mesh(obj.data)
        mesh_edit.free()
    new_groups = {}
    clearance = []
    shoe_delta = Vector((0,0,0))
    if label == '靴' and '--revised' in sys.argv:
        points_np=np.array(points)
        center=points_np.mean(0)
        feet=np.array(target_pts)
        feet=feet[(feet[:,0]*center[0]>0)&(feet[:,2]<.105)]
        shoe_delta=Vector((np.median(feet[:,0])-center[0],np.median(feet[:,1])-center[1],-points_np[:,2].min()))

    for v, point in zip(obj.data.vertices, points):
        p = point.copy()
        if from_old:
            old, normal, _, dist = old_tree.find_nearest(p)
            offset = p-old
            guess = Vector((old.x*.91,old.y*.85,old.z*.99))
            q, n, index, _ = target_tree.find_nearest(guess)
            # Keep the tangential component, horizontal pleats and the original signed ease.
            p = q + offset
            if '--revised' in sys.argv:
                if label=='靴':
                    p=point+shoe_delta
                    q,n,index,_=target_tree.find_nearest(p)
                elif label=='パーカー':
                    p=guess+offset+(q-guess)*.45
                elif label=='スカート':
                    p=Vector((p.x*.94,p.y*.94,1.045+(p.z-1.045)*.9))
            if label not in ('靴','パーカー') and offset.dot(normal) < .003:
                p += n * (.003-offset.dot(normal))
            clearance.append(float(dist*1000))
        else:
            q,n,index,_ = target_tree.find_nearest(p)
        a,b,c = target_faces[index]
        blend = barycentric_transform(q,target_pts[a],target_pts[b],target_pts[c],
                                      Vector((1,0,0)),Vector((0,1,0)),Vector((0,0,1)))
        w = defaultdict(float)
        for i,fraction in zip((a,b,c),blend):
            for key,value in weights[i].items():
                w[key] += max(0,float(fraction))*value
        if label=='パーカー' and (p.z>1.38 or 'head' in w):
            w['neck'] += w.pop('head',0)
        if not sum(w.values()):
            w['hips'] = 1
        total = sum(w.values())
        w = {k:value/total for k,value in w.items() if value>0}
        if mode=='A':
            matrix = sum(bone_matrices[k]*value for k,value in w.items())
            p = Vector(np.linalg.solve(matrix, [*p,1])[:3])
        v.co = p
        for key,value in w.items():
            if key not in new_groups:
                new_groups[key] = obj.vertex_groups.new(name=key)
            new_groups[key].add([v.index],value,'REPLACE')
    modifier = obj.modifiers.new('合わせ版の重み','ARMATURE')
    modifier.object = rig
    obj.data.update()
    garments[label].append(obj)
    geo_stats[obj.name] = {'頂点':len(points),'旧衣装から旧肌への最近距離中央値mm':float(np.median(clearance)) if clearance else None}

def shell(name, points, faces, material, label):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points, [], faces)
    mesh.materials.append(material)
    obj = bpy.data.objects.new(name,mesh)
    place(obj,label,points,False)
    return obj

pose_names = ('腕上げ','腕前','ひじ90','ひざ','しゃがむ','ひねり')
stages = [('01_シャツ',('シャツ',)), ('02_スカート',('シャツ','スカート','スパッツ')),
          ('03_靴下と靴',('シャツ','スカート','スパッツ','靴下','靴')),
          ('04_パーカー',('シャツ','スカート','スパッツ','靴下','靴','パーカー'))]

def toggle(active):
    for label,objects in garments.items():
        for o in objects:
            o.hide_render = o.hide_viewport = label not in active

def intersections(active, hair=False):
    points,faces = mesh_data(body)
    surface = tree(points,faces)
    if hair:
        hp,hf = [],[]
        for o in scene.objects:
            if o.type=='MESH' and o.name.startswith('tripo_part_') and not o.hide_render:
                p,f = mesh_data(o)
                hf.extend(tuple(len(hp)+i for i in tri) for tri in f)
                hp.extend(p)
        hair_surface = tree(hp,hf) if hf else None
    tables, trees, clothing = {}, [], {}
    for label in active:
        for o in garments[label]:
            t = tree(*mesh_data(o))
            tables[o.name] = len({i for i,j in surface.overlap(t)})
            for other, t2 in trees:
                if other != label:
                    key = other+'×'+label
                    clothing[key] = clothing.get(key,0)+len(t2.overlap(t))
            trees.append((label,t))
            if hair and hair_surface and label=='パーカー':
                clothing['髪×パーカー'] = len(hair_surface.overlap(t))
    return {'肌交差候補三角面':tables,'服間候補三角面ペア':clothing}

for prefix,active in stages:
    pose('A')
    if mode=='A':
        for side,sign in [('L',1),('R',-1)]:
            arm=rig.pose.bones['upper_arm.'+side]
            d=arm.tail-arm.head
            turn(arm.name,(0,1,0),-sign*math.degrees(math.atan2(-d.z,abs(d.x))))
        bpy.context.view_layer.update()
    for obj in after.objects:
        if obj==oldbody or obj.name.endswith('腰帯・パーカー内側'):
            continue
        label=next((v for k,v in source_names.items() if k in obj.name),None)
        new_labels = {'01':('シャツ',), '02':('スカート',), '03':('靴下','靴'), '04':('パーカー',)}
        if label not in new_labels[prefix[:2]]:
            continue
        place(obj,label,[v.co.copy() for v in obj.data.vertices],True)
    if prefix.startswith('01'):
        shirt = garments['シャツ'][0]
        mat = shirt.data.materials[0]
        if '--revised' in sys.argv:
            mat=bpy.data.materials.new('シャツ 白の仮材質')
            mat.diffuse_color=(.92,.91,.85,1)
            mat.use_nodes=True
            diff=mat.node_tree.nodes.new('ShaderNodeBsdfDiffuse')
            diff.inputs['Color'].default_value=mat.diffuse_color
            output=mat.node_tree.nodes.new('ShaderNodeOutputMaterial')
            mat.node_tree.links.new(diff.outputs[0],output.inputs['Surface'])
            def covered(p):
                neck = 1.34 + min(abs(p.x),.12)*.5 if p.y<0 else 1.425
                return 1.01<p.z<neck and abs(p.x)<.247
            polys=[f for f in target_faces if all(covered(target_pts[i]) for i in f)]
            ids=sorted({i for f in polys for i in f})
            idx={i:j for j,i in enumerate(ids)}
            coords=[target_pts[i]+target_tree.find_nearest(target_pts[i])[1]*.011 for i in ids]
            shell('白い身ごろと短い袖 試作',coords,[tuple(idx[i] for i in f) for f in polys],mat,'シャツ')
        if mat:
            pts = [Vector(v) for v in [(-.071,.039,1.422),(0,.062,1.427),(.071,.039,1.422),
                (-.065,-.037,1.393),(-.107,-.054,1.375),(-.047,-.097,1.324),(-.025,-.089,1.351),
                (.065,-.037,1.393),(.107,-.054,1.375),(.047,-.097,1.324),(.025,-.089,1.351)]]
            collar = shell('平えり 試作',pts,[(0,1,6,3),(1,2,7,10),(3,6,5,4),(7,8,9,10)],mat,'シャツ')
            collar.modifiers.new('厚み 1.5mm','SOLIDIFY').thickness=.0015
    if prefix.startswith('02'):
        mat = bpy.data.materials.new('スパッツ 仮黒')
        mat.diffuse_color=(.021,.020,.025,1)
        polys = [f for f in target_faces if all(.79 < target_pts[i].z < 1.025 for i in f)]
        ids=sorted({i for f in polys for i in f})
        idx={i:j for j,i in enumerate(ids)}
        points=[target_pts[i]+target_tree.find_nearest(target_pts[i])[1]*.004 for i in ids]
        shell('短いスパッツ 試作',points,[tuple(idx[i] for i in f) for f in polys],mat,'スパッツ')
    toggle(active)
    if mode=='A':
        rows={}
        for state in ('A','立ち',*pose_names):
            pose(state)
            rows[state]=intersections(active)
            for view in range(4 if state in ('A','立ち') else 2):
                photo(prefix+'_'+state+str(view),view)
                photo(prefix+'_'+state+str(view)+'灰',view,gray=True)
        audit[prefix]=rows
        if prefix.startswith('01'):
            pose('立ち')
            for view in (0,2): photo('えり'+str(view),view,(0,0,1.39),.28)
        if prefix.startswith('02'):
            for state in ('立ち','ひざ','しゃがむ'):
                pose(state)
                photo('スパッツ'+state,4,(0,0,.88),.55)
        if prefix.startswith('03'):
            pose('立ち')
            audit['靴底最低点mm']={o.name:min(p.z for p in mesh_data(o)[0])*1000 for o in garments['靴']}
            audit['足最低点mm']=min(p.z for p in mesh_data(body)[0])*1000
            photo('靴寄り',1,(0,-.02,.14),.47)
pose('A')
toggle(stages[-1][1])
if mode=='A':
    face_after=face_snapshot()
    (out/'09_顔が同じか.json').open('x').write(json.dumps({
        'F06表情数':len(face_before)-1,
        '評価頂点の最大差mm':{k:float(np.linalg.norm(face_before[k]-face_after[k],axis=1).max()*1000) for k in face_before}},ensure_ascii=False,indent=2))
name='候補6_v2_服つき'+('_T' if mode=='T' else '')+'.blend'
assert not (out/name).exists()
bpy.ops.wm.save_as_mainfile(filepath=str(out/name),compress=True)
if mode=='T':
    sys.exit()
for with_hood,active in [('あり',stages[-1][1]),('なし',stages[-2][1])]:
    toggle(active)
    audit[with_hood]={}
    for state in ('立ち',*pose_names,'首振り','うなずき'):
        pose(state)
        audit[with_hood][state]=intersections(active,hair=with_hood=='あり')
    pose('立ち')
    for view in range(5):
        photo('全身'+with_hood+str(view),view,size=1400)
        photo('上半身'+with_hood+str(view),view,(0,0,1.38),.82,size=1400)
toggle(stages[-1][1])
for label,state,view,center,scale in [('腕','腕上げ',1,(0,0,.96),2.1),('ひざ','ひざ',2,(0,0,.93),2.1),('首','首振り',1,(0,0,1.47),.6)]:
    for i in range(18):
        angle=2*math.pi*i/18
        pose(state, math.sin(angle) if label=='首' else (1-math.cos(angle))/2)
        photo(f'動き{label}{i:02}',view,center,scale,480)
audit['転写']=geo_stats
audit['条件']='交差は三角面BVH候補。服の外に出た肌だけを数えた値ではない。'
(out/'計測.json').open('x').write(json.dumps(audit,ensure_ascii=False,indent=2))

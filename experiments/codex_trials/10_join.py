"""Join B-A_2 to the retained F06 head in Blender background mode."""
import json
import sys
from pathlib import Path

import bmesh
from mathutils.kdtree import KDTree

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from assemble_parts_09 import (
    bpy, np, Matrix, Vector, VIEWS, REAR, cut, triangles, coords,
    mesh_objects, part, render,
)

out = Path(sys.argv[-1]).resolve()
frames = out / ('素材' if not (out/'素材').exists() else '素材_再試行')
frames.mkdir()
scene = bpy.context.scene
head = bpy.data.objects['身体・着せ替え用']
head_faces = triangles(head)
old = {key.name: np.array([p.co[:] for p in key.data])
       for key in head.data.shape_keys.key_blocks}
body = part('B-A', 2)[0]
body_scale, body_cut, root, seat, lower = 1.515, .990, .940, 1.452, 1.449
body_points = coords(body)
body_faces = triangles(body)
h = cut(head_faces, seat)
b = cut(body_faces, body_cut)
center_h = np.array(h['center'][:2])/1000
center_b = np.array(b['center'][:2])*body_scale/1000
root_center = np.array(cut(body_faces,root)['center'][:2])*body_scale/1000
body_shift = center_h-root_center + np.array([0,.002])
base = root*body_scale
ratio = np.array([h[k]/(b[k]*body_scale) for k in ('width','depth')])

def fit(points):
    p = np.array(points)*body_scale
    t = np.clip((points[:,2]-root)/(body_cut-root),0,1)
    smooth = (t*t*(3-2*t))[:,None]
    p[:,:2] += body_shift + smooth*((p[:,:2]-center_b)*(ratio-1)+center_h-center_b-body_shift)
    p[:,2] += t*(lower-body_cut*body_scale)
    return p

def border(bm, z):
    return [e for e in bm.edges if e.is_boundary and
            all(abs(v.co.z-z)<.000015 for v in e.verts)]

def bisect(bm, height, keep_above):
    bmesh.ops.bisect_plane(
        bm, geom=list(bm.verts)+list(bm.edges)+list(bm.faces),
        dist=1e-7, plane_co=(0,0,height), plane_no=(0,0,1),
        clear_inner=keep_above, clear_outer=not keep_above)

bm = bmesh.new()
bm.from_mesh(head.data)
bisect(bm, seat, True)
head_edge = border(bm,seat)
body_mesh = bmesh.new()
body_mesh.from_mesh(body.data)
for vert, point in zip(body_mesh.verts,body_points):
    vert.co = point
bisect(body_mesh,body_cut,False)
body_edge = border(body_mesh,body_cut)
body_mesh.verts.ensure_lookup_table()
fitted = fit(np.array([v.co[:] for v in body_mesh.verts]))
layers = list(bm.verts.layers.shape.values())
skin_slot = 1
skin = head.data.materials[skin_slot]
mapping = {}
for source, point in zip(body_mesh.verts,fitted):
    v = bm.verts.new(point)
    for layer in layers:
        v[layer] = v.co
    mapping[source] = v
for face in body_mesh.faces:
    f = bm.faces.new([mapping[v] for v in face.verts])
    f.material_index = skin_slot
    f.smooth = True
body_boundary = sum(e.is_boundary for e in body_mesh.edges)
body_rim = [bm.edges.get(tuple(mapping[v] for v in e.verts)) for e in body_edge]
if not head_edge or not body_rim:
    raise ValueError((len(head_edge),len(body_rim)))
bridge = bmesh.ops.bridge_loops(bm, edges=head_edge+body_rim)
for face in bridge['faces']:
    face.material_index = skin_slot
    face.smooth = True
seam = head_edge + body_rim + list(bridge['edges'])
opened = sum(e.is_boundary for e in seam)
total_boundary = sum(e.is_boundary for e in bm.edges)
bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
bm.to_mesh(head.data)
bm.free()
body_mesh.free()
bpy.data.objects.remove(body,do_unlink=True)

# Preserve F06 face data and remove the inherited wardrobe and deformation rig.
hair = []
for obj in list(scene.objects):
    if obj.type == 'ARMATURE':
        continue
    if obj.type != 'MESH':
        continue
    if obj != head and ((obj.hide_render and not obj.name.startswith('F03 閉じ目アトラス')) or not obj.name.startswith(('tripo_part_', 'F03 ', 'F05 ほお', 'A・'))):
        bpy.data.objects.remove(obj,do_unlink=True)
        continue
    world = obj.matrix_world.copy()
    obj.parent = None
    obj.matrix_world = world
    for modifier in list(obj.modifiers):
        if modifier.type == 'ARMATURE':
            obj.modifiers.remove(modifier)
    if obj.name.startswith('tripo_part_'):
        hair.append(obj)
for obj in list(scene.objects):
    if obj.type == 'ARMATURE':
        bpy.data.objects.remove(obj,do_unlink=True)
bpy.context.view_layer.update()

new = {key.name: np.array([p.co[:] for p in key.data])
       for key in head.data.shape_keys.key_blocks}
basis = next(iter(old))
kd = KDTree(len(new[basis]))
for i,point in enumerate(new[basis]):
    kd.insert(point,i)
kd.balance()
pairs = [(i,kd.find(p)[1]) for i,p in enumerate(old[basis]) if p[2] > seat+.00002]
a,c = np.array(pairs).T
delta = {key:float(np.linalg.norm(value[a]-new[key][c],axis=1).max()*1000)
         for key,value in old.items()}
final = triangles(head)

def profile(surface, levels):
    return [[z*1000,-s['center'][1]] for z in levels if (s:=cut(surface,z))]

before_surface = np.concatenate([body_faces[body_faces[:,:,2].max(1)<body_cut]*body_scale,
                                head_faces[head_faces[:,:,2].min(1)>seat]])
levels = np.arange(base+.001,1.466,.002)
before = profile(before_surface,levels)
after = profile(final,levels)

def kink(line):
    dz,dy = np.diff(line,axis=0).T
    return float(np.abs(np.diff(np.degrees(np.arctan2(dy,dz)))).max())

measure = {
    '切断前の頭': {k:v for k,v in h.items() if k!='points'},
    '切断前の体_拡大後': {'z':body_cut*body_scale*1000,'center':(np.array(b['center'])*body_scale).tolist(),
                        **{k:b[k]*body_scale for k in ('width','depth')}},
    '首中心線_高さと前mm': {'加工前_独立断面':before,'加工後':after},
    '中心線折れ度_2mm間隔':kink(after),
    '接合部の開いた辺':opened,'全開いた辺':total_boundary,
    '体切断後の開いた辺_切断輪を含む':body_boundary,
    '体の水平移動mm':(body_shift*1000).tolist(),
    '接合帯高さmm':(seat-lower)*1000,
    '断面_下_中央_上': [{k:v for k,v in cut(final,z).items() if k!='points'}
                        for z in (lower-.001,(seat+lower)/2,seat+.001)],
    '首丈比%_ランドマーク推定':100*(1.47-base)/(1.727-1.47),
    '頭身_頭皮頂とあご推定':1.727/(1.727-1.47),
    '肩幅比_09と同じ肩幅代理値':.18*body_scale/np.ptp(np.concatenate([coords(o) for o in hair])[:,0]),
    '材質':{'顔_首_体':skin.name,'viewport_RGBA':list(skin.diffuse_color),'接合面と体の材質差':0,
            '画素色差':None},
    '頭部100%形状差mm_残した旧頂点':delta,
    '照合した旧頭部頂点':len(a),
    '設定JSONの変更':[],
    '寸法補正':{'体拡大率':body_scale,'首の補正開始高さm':base,
                '首体側の縮みmm':(body_cut*body_scale-lower)*1000},
}
with (frames/'計測.json').open('x') as f:
    json.dump(measure,f,ensure_ascii=False,indent=2,default=float)
cam = scene.camera
cam.data.type = 'ORTHO'
scene.render.image_settings.file_format = 'PNG'
scene.render.resolution_x = scene.render.resolution_y = 1000
scene.render.resolution_percentage = 100
scene.render.film_transparent = True
head.name = '旧H1・F06 ＋ B-A_2'
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(frames/'候補6_v2_頭と体.blend'))
# E2 (A + B2), using the original 32-stage lighting coefficients.
sun = bpy.data.objects['サン']
fill = bpy.data.objects['正面補助光']
sun.data.energy *= .55
fill.hide_render = False
fill.data.energy = 1.1
fill.rotation_euler = (-Vector((0,-2,1))).to_track_quat('-Z','Y').to_euler()
for material in {m for o in mesh_objects() for m in o.data.materials if m and m.node_tree}:
    tree = material.node_tree
    shade = next((n for n in tree.nodes if n.type=='SHADERTORGB'),None)
    if shade and shade.outputs[0].is_linked:
        destinations = [link.to_socket for link in shade.outputs[0].links]
        ramp = tree.nodes.new('ShaderNodeValToRGB')
        ramp.color_ramp.interpolation = 'CONSTANT'
        ramp.color_ramp.elements[0].color = (.68,.68,.68,1)
        ramp.color_ramp.elements[1].position = .48
        tree.links.new(shade.outputs[0],ramp.inputs[0])
        for socket in destinations:
            tree.links.new(ramp.outputs[0],socket)
for mode in ('色','形'):
    if mode=='形':
        scene.render.engine = 'BLENDER_WORKBENCH'
        shade = scene.display.shading
        shade.light = 'STUDIO'
        shade.color_type = 'SINGLE'
        shade.single_color = (.65,.65,.65)
        shade.show_cavity = False
    for visible in (True,False):
        for obj in hair:
            obj.hide_render = not visible
        render(cam,frames,f'{mode}{int(visible)}_',VIEWS,(0,0,.89),2.0)
    if mode=='形':
        render(cam,frames,'首_',(VIEWS[2],VIEWS[4],REAR),(0,.01,1.447),.26)

# Trial neck motion via a smooth weight field, with the lower torso pinned.
matrix = head.matrix_world.copy()
inverse = matrix.inverted()
original = [v.co.copy() for v in head.data.vertices]
attached = {o:o.matrix_world.copy() for o in mesh_objects() if o!=head}
keys = [(k,[v.co.copy() for v in k.data]) for k in head.data.shape_keys.key_blocks]
pivot = Vector((*center_h,1.442))
for axis, angles in (('X',(-20,20)),('Z',(-30,30)),('Y',(-15,15))):
    for angle in angles:
        def deform(v):
            t = max(0,min(1,(v.z-base)/(1.466-base)))
            turn = Matrix.Rotation(np.radians(angle*t*t*(3-2*t)),4,axis)
            return pivot+turn@(v-pivot)
        for vertex,point in zip(head.data.vertices,original):
            vertex.co = inverse@deform(matrix@point)
        for key,points in keys:
            for vertex,point in zip(key.data,points):
                vertex.co = inverse@deform(matrix@point)
        turn = Matrix.Translation(pivot)@Matrix.Rotation(np.radians(angle),4,axis)@Matrix.Translation(-pivot)
        for obj, world in attached.items():
            obj.matrix_world = turn@world
        render(cam,frames,f'{axis}{angle:+d}_',(VIEWS[0],VIEWS[2],VIEWS[4]),(0,.01,1.447),.32)

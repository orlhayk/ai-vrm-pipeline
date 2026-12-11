"""Reproduce the chosen fit and test a reversible skin mask."""
from mathutils import Quaternion
from mathutils.kdtree import KDTree

from pathlib import Path
source = Path('scripts/16_shirt_landmark_fit.py').read_text()
source = source[:source.index('    scene.collection.objects.link(shirt)')]
exec(source.replace("19_目印合わせ_再計測", "20_候補3の再検査")
     .replace("range(1, 5)", "(3,)")
     .replace("(.003, .004, .005)", "(.005,)"))

scene.collection.objects.link(shirt)
shirt.name = '依頼20 シャツ候補3'
# Extend the lower torso band along the waist surface, preserving the upper garment.
belt = bpy.data.objects['写し 丈調整 腰帯']
belt_top = max((belt.matrix_world @ v.co).z for v in belt.data.vertices)
hem_target = min(waist_z, belt_top) - .030
extension = max(0, min(p.z for p in result) - hem_target)
for vertex, point in zip(shirt.data.vertices, result):
    if abs(point.x) > .15 or point.z > waist_z + .08:
        continue
    delta = extension * smooth((waist_z + .08 - point.z) / .08)
    moved = point - Vector((0, 0, delta))
    near, normal, _, _ = body_tree.find_nearest(moved)
    if delta and (moved-near).dot(normal) < .004:
        moved.x, moved.y = (near + .004 * normal).xy
    vertex.co = shirt.matrix_world.inverted() @ moved
shirt.data.update()
cloth_points = [shirt.matrix_world @ v.co for v in shirt.data.vertices]
cloth_tree = BVHTree.FromPolygons(cloth_points, faces)

mask = body.data.attributes.new('shirt_covered', 'BOOLEAN', 'FACE')
count = 0
for face in body.data.polygons:
    points = [body_points[i] for i in face.vertices]
    covered = True
    for p in points:
        if p.z > neck.z - .025 or p.z < waist_z - .018:
            covered = False
            break
        sign = 1 if p.x >= 0 else -1
        shoulder, elbow, wrist = arms[sign]
        axis = (wrist-elbow).normalized()
        if abs(p.x) > .2 and (wrist-p).dot(axis) < .010:
            covered = False
            break
        near, normal, _, distance = cloth_tree.find_nearest(p)
        if distance > .045 or (p-near).dot(normal) > .015:
            covered = False
            break
    mask.data[face.index].value = covered
    count += covered

nodes = bpy.data.node_groups.new('シャツ着用時の肌表示', 'GeometryNodeTree')
nodes.interface.new_socket(name='Geometry', in_out='INPUT', socket_type='NodeSocketGeometry')
nodes.interface.new_socket(name='Geometry', in_out='OUTPUT', socket_type='NodeSocketGeometry')
inp = nodes.nodes.new('NodeGroupInput')
out = nodes.nodes.new('NodeGroupOutput')
attribute = nodes.nodes.new('GeometryNodeInputNamedAttribute')
attribute.data_type = 'BOOLEAN'
attribute.inputs['Name'].default_value = mask.name
delete = nodes.nodes.new('GeometryNodeDeleteGeometry')
delete.domain = 'FACE'
nodes.links.new(inp.outputs[0], delete.inputs['Geometry'])
nodes.links.new(attribute.outputs['Attribute'], delete.inputs['Selection'])
nodes.links.new(delete.outputs[0], out.inputs[0])
modifier = body.modifiers.new('シャツの下の肌を隠す', 'NODES')
modifier.node_group = nodes
driver = modifier.driver_add('show_render').driver
driver.type = 'SCRIPTED'
var = driver.variables.new()
var.name = 'shirt_hidden'
var.type = 'SINGLE_PROP'
var.targets[0].id = shirt
var.targets[0].data_path = 'hide_render'
driver.expression = '1 - shirt_hidden'
driver = modifier.driver_add('show_viewport').driver
driver.type = 'SCRIPTED'
var = driver.variables.new()
var.name = 'shirt_hidden'
var.type = 'SINGLE_PROP'
var.targets[0].id = shirt
var.targets[0].data_path = 'hide_viewport'
driver.expression = '1 - shirt_hidden'

# Transfer weights within the matching arm or torso, using the four nearest body vertices.
trees = {key: KDTree(len(body_points)) for key in ('L','R','torso')}
for i,p in enumerate(body_points):
    if p.z < 1.02 or p.z > neck.z + .055:
        continue
    key = 'L' if p.x > .17 else 'R' if p.x < -.17 else 'torso'
    trees[key].insert(p, i)
for tree in trees.values():
    tree.balance()
groups = {g.index:shirt.vertex_groups.new(name=g.name) for g in body.vertex_groups}
for vertex, p in zip(shirt.data.vertices, cloth_points):
    key = 'L' if p.x > .17 else 'R' if p.x < -.17 else 'torso'
    weights = {}
    for _, index, distance in trees[key].find_n(p, 4):
        for weight in body.data.vertices[index].groups:
            name = body.vertex_groups[weight.group].name
            arm_group = name.startswith(('upper_arm','lower_arm','hand','shoulder'))
            if key == 'torso' and arm_group or key != 'torso' and arm_group and not name.endswith('.'+key):
                continue
            weights[weight.group] = weights.get(weight.group,0) + weight.weight / max(distance,.001)
    total = sum(weights.values())
    if not total:
        fallback = 'upper_arm.' + key if key != 'torso' else 'spine'
        shirt.vertex_groups[fallback].add([vertex.index], 1, 'REPLACE')
    else:
        for index, weight in weights.items():
            groups[index].add([vertex.index], weight/total, 'REPLACE')
armature = shirt.modifiers.new('部位別の重み', 'ARMATURE')
armature.object = rig
for obj in scene.objects:
    if obj.type == 'MESH' and obj not in (shirt,body):
        if any(label in obj.name for label in ('シャツ','腰帯','プリーツ','パーカー','身ごろと短い袖','平えり')):
            obj.hide_render = True
            obj.hide_set(True)
scene.render.engine = 'BLENDER_WORKBENCH'
scene.display.shading.color_type = 'OBJECT'
scene.display.shading.show_cavity = True
body.color = (.87,.56,.49,1)
shirt.color = (.86,.82,.70,1)
scene.render.resolution_x = scene.render.resolution_y = 700
scene.render.resolution_percentage = 100
if scene.camera is None:
    bpy.ops.object.camera_add()
    scene.camera = bpy.context.object
camera = scene.camera
camera.data.type = 'ORTHO'
camera.data.ortho_scale = 1.32
center = Vector((0,0,1.21))
scene.render.image_settings.file_format = 'PNG'
bpy.ops.wm.save_as_mainfile(filepath=str((output/'シャツ候補3_A.blend').resolve()))
settings = Path('scripts/13_views.py').read_text()
exec(settings[settings.index('def turn('):settings.index("if job=='計測':")])
directions = {'正面':(0,-1,0),'斜め':(1,-1,0),'横':(1,0,0),'背面':(0,1,0),'見上げ':(0,-1,-.65)}

def photo(filename, direction):
    camera.location = center + 3*Vector(direction)
    camera.rotation_euler = (center-camera.location).to_track_quat('-Z','Y').to_euler()
    scene.render.filepath = str(output/filename)
    bpy.ops.render.render(write_still=True)

for pose in ('A','腕前','腕上げ','ひじ90','しゃがむ','ひねり','首振り'):
    reset()
    if pose=='腕上げ':
        arms(80)
    elif pose=='腕前':
        arms(90,(0,0,1))
    elif pose!='A':
        # Use the A rest pose while applying the requested local joint rotations.
        original_arms = arms
        arms = lambda *args: None
        set_pose(pose)
        arms = original_arms
    bpy.context.view_layer.update()
    for view, direction in directions.items():
        photo(f'{pose}_{view}.png', direction)
    if True:
        scene.display.shading.light = 'FLAT'
        scene.display.shading.show_cavity = False
        body.color = (1,0,0,1)
        shirt.color = (0,1,0,1)
        for view, direction in directions.items():
            photo(f'肌検査_{pose}_{view}.png', direction)
            body.hide_render = True
            photo(f'服外形_{pose}_{view}.png', direction)
            body.hide_render = False
        body.color = (.87,.56,.49,1)
        shirt.color = (.86,.82,.70,1)
        scene.display.shading.light = 'STUDIO'
        scene.display.shading.show_cavity = True
with (output/'計測.json').open('x') as stream:
    json.dump(dict(依頼19再計測=summary, 非表示指定面=count, 裾延長mm=extension*1000, 旧腰帯上端mm=belt_top*1000,
                   裾最低高さmm=1000*min(p.z for p in cloth_points),
                   重みなし頂点=sum(not v.groups for v in shirt.data.vertices)),
              stream, indent=2, ensure_ascii=False)

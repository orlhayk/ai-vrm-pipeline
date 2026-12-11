"""依頼12の結合済みF06を複製したシーンで静止画を採取。"""
import bpy
import numpy as np
import json, math, sys
from pathlib import Path
from mathutils import Vector
o = Path(sys.argv[-1]).resolve()
scene = bpy.context.scene.copy()
bpy.context.window.scene = scene
cam = scene.camera
body = bpy.data.objects['旧H1・F06 ＋ B-A_2']
hair = [ob for ob in scene.objects if ob.name.startswith('tripo_part')]
for ob in scene.objects:
    if ob.type == 'MESH' and ob.data.shape_keys:
        for key in ob.data.shape_keys.key_blocks:
            key.value = 0
scene.render.resolution_x = scene.render.resolution_y = 1024
scene.render.resolution_percentage = 100
scene.render.film_transparent = True
scene.render.image_settings.file_format = 'PNG'
scene.eevee.taa_render_samples = 8
cam.data.type = 'ORTHO'
views = {'正面':(0,0),'真横':(90,0),'斜め45度':(45,0),'見上げ':(0,-30),'斜め後ろ':(135,0)}
def photo(prefix, name, z, scale):
    yaw, pitch = map(math.radians, views[name])
    direction = Vector((math.sin(yaw)*math.cos(pitch),-math.cos(yaw)*math.cos(pitch),math.sin(pitch)))
    target = Vector((-.004,.019,z))
    cam.location = target + direction*3
    cam.rotation_euler = (-direction).to_track_quat('-Z','Y').to_euler()
    cam.data.ortho_scale = scale
    scene.render.filepath = str(o/f'{prefix}_{name}.png')
    if not Path(scene.render.filepath).exists():
        bpy.ops.render.render(write_still=True)
sun, fill = [bpy.data.objects[n] for n in ('サン','正面補助光')]
sun.data.energy *= .55
fill.data.energy = 1.1
fill.hide_render = False
fill.rotation_euler = Vector((0,2,-1)).to_track_quat('-Z','Y').to_euler()
for material in {m for ob in scene.objects if ob.type=='MESH' for m in ob.data.materials if m and m.node_tree}:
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
for mode in ('E2','影なし'):
    scene.render.engine = 'BLENDER_EEVEE' if mode=='E2' else 'BLENDER_WORKBENCH'
    shading = scene.display.shading
    shading.light = 'FLAT'
    shading.color_type = 'MATERIAL'
    shading.show_shadows = shading.show_cavity = False
    for present in (True,False):
        for ob in hair:
            ob.hide_render = not present
        for name in list(views)[:4]:
            photo(f'{mode}_髪{"あり" if present else "なし"}',name,1.51,.56)
    for name in ('正面','真横','斜め後ろ','見上げ'):
        photo(f'寄り_{mode}',name,1.413,.255)

mesh = body.data
mesh.calc_loop_triangles()
xyz = np.array([body.matrix_world @ v.co for v in mesh.vertices])
tri = xyz[np.array([t.vertices[:] for t in mesh.loop_triangles])]
edges = np.roll(tri,-1,axis=1)
sections = {}
for mm in range(1280,1501):
    z = mm/1000
    mask = (tri[:,:,2]<z)!=(edges[:,:,2]<z)
    a,b = tri[mask],edges[mask]
    xy = (a+(b-a)*((z-a[:,2])/(b[:,2]-a[:,2]))[:,None])[:,:2]
    sections[mm] = [xy.min(0).tolist(),xy.max(0).tolist()]
(o/'断面素材.json').write_text(json.dumps(sections))
for ob in scene.objects:
    if ob.type=='MESH':
        ob.hide_render = ob != body
material = bpy.data.materials.new('法線 XYZ')
material.use_nodes = True
tree = material.node_tree
tree.nodes.clear()
geometry = tree.nodes.new('ShaderNodeNewGeometry')
scale = tree.nodes.new('ShaderNodeVectorMath')
scale.operation = 'SCALE'
scale.inputs['Scale'].default_value = .5
add = tree.nodes.new('ShaderNodeVectorMath')
add.operation = 'ADD'
add.inputs[1].default_value = (.5,.5,.5)
emission = tree.nodes.new('ShaderNodeEmission')
output = tree.nodes.new('ShaderNodeOutputMaterial')
for source, target in ((geometry.outputs['True Normal'],scale.inputs[0]),(scale.outputs[0],add.inputs[0]),(add.outputs[0],emission.inputs[0]),(emission.outputs[0],output.inputs[0])):
    tree.links.new(source,target)
for index in range(len(mesh.materials)):
    mesh.materials[index] = material
scene.render.engine = 'BLENDER_EEVEE'
scene.view_settings.view_transform = 'Standard'
for name in ('正面','真横','斜め後ろ','見上げ'):
    photo('法線',name,1.413,.255)

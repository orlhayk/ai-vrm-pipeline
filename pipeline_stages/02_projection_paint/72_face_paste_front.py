# 依頼72: 顔を「描かずに、元の絵から貼る」。髪なしの頭の絵(依頼32・頭_正面.png)の、
# 目・まゆ・鼻・口・ほおだけを、正面からまっすぐ顔へ映す。輪郭線は貼らない(切り出しの絵 face_paste_front.png)。
# 位置合わせ: 3Dの顔の目のくぼみと口へ、絵の目と口が重なる倍率(横1.015・縦1.073)。
# MCPのBlenderで流す: exec(open(このファイル).read())
import bpy, os
W = os.path.expanduser('./work/mcp_workspace/')
img = bpy.data.images.get('face_paste_front.png') or bpy.data.images.load(W + 'face_paste_front.png')
img.reload(); img.pack()

AU, BU = 3.0788, 0.49996      # u = AU * X + BU   (X: 世界座標の横)
AV, BV = 2.9124, -3.7467      # v = AV * Z + BV   (Z: 世界座標の高さ)

skin = bpy.data.materials['色_肌']
m = bpy.data.materials.get('色_肌_顔') or skin.copy(); m.name = '色_肌_顔'
nt = m.node_tree
for n in [n for n in nt.nodes if n.name.startswith('貼り_')]:
    nt.nodes.remove(n)
def N(t, name):
    n = nt.nodes.new(t); n.name = '貼り_' + name; return n
emi = next(n for n in nt.nodes if n.type == 'EMISSION')
ramp = next(n for n in nt.nodes if n.type == 'VALTORGB')
geo = N('ShaderNodeNewGeometry', 'geo')
sep = N('ShaderNodeSeparateXYZ', 'pos'); nt.links.new(geo.outputs['Position'], sep.inputs[0])
u = N('ShaderNodeMath', 'u'); u.operation = 'MULTIPLY_ADD'; u.inputs[1].default_value = AU; u.inputs[2].default_value = BU
v = N('ShaderNodeMath', 'v'); v.operation = 'MULTIPLY_ADD'; v.inputs[1].default_value = AV; v.inputs[2].default_value = BV
nt.links.new(sep.outputs['X'], u.inputs[0]); nt.links.new(sep.outputs['Z'], v.inputs[0])
uv = N('ShaderNodeCombineXYZ', 'uv'); nt.links.new(u.outputs[0], uv.inputs[0]); nt.links.new(v.outputs[0], uv.inputs[1])
tex = N('ShaderNodeTexImage', 'tex'); tex.image = img; tex.extension = 'CLIP'; tex.interpolation = 'Cubic'
nt.links.new(uv.outputs[0], tex.inputs['Vector'])
# 前を向いた面だけ(頭の後ろ・耳の裏へ映さない)
nrm = N('ShaderNodeSeparateXYZ', 'nrm'); nt.links.new(geo.outputs['True Normal'], nrm.inputs[0])
ff = N('ShaderNodeMapRange', 'front'); ff.inputs['From Min'].default_value = -0.15; ff.inputs['From Max'].default_value = -0.45
ff.inputs['To Min'].default_value = 0.0; ff.inputs['To Max'].default_value = 1.0; ff.clamp = True
nt.links.new(nrm.outputs['Y'], ff.inputs['Value'])
fac = N('ShaderNodeMath', 'fac'); fac.operation = 'MULTIPLY'
nt.links.new(tex.outputs['Alpha'], fac.inputs[0]); nt.links.new(ff.outputs['Result'], fac.inputs[1])
mix = N('ShaderNodeMixRGB', 'mix')
nt.links.new(fac.outputs[0], mix.inputs['Fac']); nt.links.new(ramp.outputs['Color'], mix.inputs['Color1']); nt.links.new(tex.outputs['Color'], mix.inputs['Color2'])
nt.links.new(mix.outputs['Color'], emi.inputs['Color'])

# 体のうち、頭(高さ1.33mより上)の面だけを、顔の材質にする
o = bpy.data.objects['候補6 v3 段1 仕上げ直し']
if '色_肌_顔' not in [s.name for s in o.data.materials if s]:
    o.data.materials.append(m)
idx = [s.name for s in o.data.materials].index('色_肌_顔')
zoff = o.matrix_world.translation.z; n = 0
for p in o.data.polygons:
    if p.center.z + zoff > 1.33:
        p.material_index = idx; n += 1
print('顔の材質にした面', n)

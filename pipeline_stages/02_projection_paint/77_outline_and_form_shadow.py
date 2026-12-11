# 依頼77: 全部の部品に輪郭線を入れ、布のひだ・重なりの影を「形」から出す。髪の内側を暗くする。0円。
# (1) 輪郭線: 部品を少し太らせて裏返した殻(Solidify・裏面を消す材質)。どの向きから見ても線が出る。
# (2) 形の影: 形のくぼみ(Ambient Occlusion)で、影の色へ切りかえる(2段)。絵の線と3Dのひだが合わない問題が起きない。
# (3) 髪の内側: 頭の中心を向いた面を、こげ茶寄りの色にする。
# (4) B案の材質: 髪とパーカーは「絵を貼らず、形の影＋輪郭線」。A案(絵を貼った材質)もファイルに残す。
# MCPのBlenderで流す: exec(open(このファイル).read())   ※依頼76の .blend の上で
import bpy

def lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

def line_mat(name, rgb):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True; nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial'); e = nt.nodes.new('ShaderNodeEmission')
    e.inputs['Color'].default_value = (*[lin(c) for c in rgb], 1); nt.links.new(e.outputs[0], out.inputs[0])
    m.use_backface_culling = True
    m.diffuse_color = (*[lin(c) for c in rgb], 1)
    return m

LINES = {  # 部品: (線の材質, 線の色, 太さm)
    'C候補1 髪': ('線_髪', (128, 84, 78), 0.0007), '候補6 v3 段1 仕上げ直し': ('線_肌', (150, 100, 92), 0.0006),
    'パーカー候補3': ('線_パーカー', (104, 70, 68), 0.0008), 'ブラウス候補3': ('線_ブラウス', (140, 118, 112), 0.0006),
    'スカート候補4': ('線_スカート', (112, 94, 88), 0.0008), '靴下ア': ('線_靴下', (150, 132, 126), 0.0006),
    '靴 1 右': ('線_靴', (58, 38, 34), 0.0008), '靴 1 左': ('線_靴', (58, 38, 34), 0.0008)}
for on, (mn, rgb, th) in LINES.items():
    o = bpy.data.objects[on]; m = line_mat(mn, rgb)
    if mn not in [s.name for s in o.data.materials]: o.data.materials.append(m)
    idx = [s.name for s in o.data.materials].index(mn)
    md = o.modifiers.get('輪郭線') or o.modifiers.new('輪郭線', 'SOLIDIFY')
    md.thickness = th; md.offset = 1.0; md.use_flip_normals = True; md.use_rim = False
    md.material_offset = idx; md.use_quality_normals = True

def add_ao_shadow(mat_name, dist=0.06, th=0.72, new_name=None):
    """材質の最後の色に、形のくぼみで決まる影を掛ける。影の濃さは、その材質の 影の色÷地の色。"""
    m = bpy.data.materials[mat_name]
    if new_name:
        old = bpy.data.materials.get(new_name)
        if old: bpy.data.materials.remove(old)
        m = m.copy(); m.name = new_name
    nt = m.node_tree
    for n in [n for n in nt.nodes if n.name.startswith('AO影_')]: nt.nodes.remove(n)
    emi = next(n for n in nt.nodes if n.type == 'EMISSION')
    ramp = next(n for n in nt.nodes if n.type == 'VALTORGB' and not n.name.startswith('AO影_'))
    base = ramp.color_ramp.elements[1].color[:]; shade = ramp.color_ramp.elements[0].color[:]
    prev = emi.inputs['Color'].links[0].from_socket
    def N(t, nm):
        n = nt.nodes.new(t); n.name = 'AO影_' + nm; return n
    ao = N('ShaderNodeAmbientOcclusion', 'ao'); ao.inputs['Distance'].default_value = dist; ao.samples = 16
    s2 = N('ShaderNodeValToRGB', 'ramp'); s2.color_ramp.interpolation = 'CONSTANT'
    e = s2.color_ramp.elements
    e[0].position = 0.0; e[0].color = (shade[0] / base[0], shade[1] / base[1], shade[2] / base[2], 1)
    e[1].position = th; e[1].color = (1, 1, 1, 1)
    nt.links.new(ao.outputs['AO'], s2.inputs[0])
    mul = N('ShaderNodeMixRGB', 'mul'); mul.blend_type = 'MULTIPLY'; mul.inputs['Fac'].default_value = 1.0
    nt.links.new(prev, mul.inputs['Color1']); nt.links.new(s2.outputs['Color'], mul.inputs['Color2'])
    nt.links.new(mul.outputs['Color'], emi.inputs['Color'])
    return m

for mn in ['色_スカート', '色_ブラウス', '色_靴', '色_靴下', '色_肌']:
    add_ao_shadow(mn)
add_ao_shadow('色_パーカー', new_name='色_パーカー_形の影')

# 髪の内側(頭の中心を向いた面)を暗く。絵を貼った材質(A案)へ入れてから、B案を写しで作る
m = bpy.data.materials['色_髪_貼り']; nt = m.node_tree
for n in [n for n in nt.nodes if n.name.startswith('内側_')]: nt.nodes.remove(n)
emi = next(n for n in nt.nodes if n.type == 'EMISSION'); prev = emi.inputs['Color'].links[0].from_socket
def N(t, nm):
    n = nt.nodes.new(t); n.name = '内側_' + nm; return n
geo = N('ShaderNodeNewGeometry', 'geo')
sub = N('ShaderNodeVectorMath', 'sub'); sub.operation = 'SUBTRACT'; sub.inputs[1].default_value = (0, 0.03, 1.46)
nt.links.new(geo.outputs['Position'], sub.inputs[0])
nor = N('ShaderNodeVectorMath', 'nor'); nor.operation = 'NORMALIZE'; nt.links.new(sub.outputs[0], nor.inputs[0])
dot = N('ShaderNodeVectorMath', 'dot'); dot.operation = 'DOT_PRODUCT'
nt.links.new(geo.outputs['True Normal'], dot.inputs[0]); nt.links.new(nor.outputs[0], dot.inputs[1])
mr = N('ShaderNodeMapRange', 'mr'); mr.inputs['From Min'].default_value = -0.10; mr.inputs['From Max'].default_value = -0.35
mr.inputs['To Min'].default_value = 0; mr.inputs['To Max'].default_value = 1; mr.clamp = True
nt.links.new(dot.outputs['Value'], mr.inputs['Value'])
mix = N('ShaderNodeMixRGB', 'mix'); mix.inputs['Color2'].default_value = (lin(178), lin(128), lin(122), 1)
nt.links.new(mr.outputs['Result'], mix.inputs['Fac']); nt.links.new(prev, mix.inputs['Color1'])
nt.links.new(mix.outputs['Color'], emi.inputs['Color'])

old = bpy.data.materials.get('色_髪_形の影')
if old: bpy.data.materials.remove(old)
m2 = m.copy(); m2.name = '色_髪_形の影'
t = bpy.data.images.get('_透明') or bpy.data.images.new('_透明', 8, 8, alpha=True)
t.pixels = [0.0] * (8 * 8 * 4); t.pack()
for n in m2.node_tree.nodes:   # 髪の線の絵だけ外す(つやの絵は残す)
    if n.type == 'TEX_IMAGE' and n.image.name.startswith('hair_paste_'): n.image = t
add_ao_shadow('色_髪_形の影', dist=0.03, th=0.62)

# B案を当てる(A案へ戻す時は、スロット0を 色_髪_貼り / 色_パーカー_貼り に)
bpy.data.objects['C候補1 髪'].data.materials[0] = m2
bpy.data.objects['パーカー候補3'].data.materials[0] = bpy.data.materials['色_パーカー_形の影']
for nm in ('色_髪_貼り', '色_パーカー_貼り'): bpy.data.materials[nm].use_fake_user = True

# 依頼71 (段2の1手目): 部品ごとの地の色を、設定画(候補1)から拾った単色で付ける。0円。
# 見え方は、アニメ調の2段(明るい所=地の色・影=少し暗い色)。光の当たり方で色が変わらない。
# MCPのBlenderで流す: exec(open(このファイル).read())
import bpy, bmesh

def lin(c):  # 画面の色(0-255) → Blenderの中の数字
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

# 設定画から拾った色 (R,G,B)。影は設定画の影の所の色、無い物は地の色を少し暗く赤寄りに
COL = {
    '肌':       ((254, 232, 226), (243, 205, 198)),
    '髪':       ((239, 203, 195), (214, 170, 160)),
    'パーカー':  ((213, 175, 170), (178, 139, 135)),
    'ひも':      ((244, 238, 234), (214, 204, 200)),
    'ファスナー': ((186, 176, 172), (140, 128, 124)),
    'ブラウス':  ((249, 241, 236), (226, 212, 208)),
    'スカート':  ((216, 197, 188), (186, 164, 156)),
    '靴下':      ((251, 246, 243), (226, 216, 212)),
    '靴':        ((135, 99, 88),   (100, 72, 64)),
    '靴底':      ((98, 84, 80),    (70, 58, 56)),
}

def make(name, base, shade):
    m = bpy.data.materials.get('色_' + name) or bpy.data.materials.new('色_' + name)
    m.use_nodes = True
    nt = m.node_tree; nt.nodes.clear()
    out = nt.nodes.new('ShaderNodeOutputMaterial')
    dif = nt.nodes.new('ShaderNodeBsdfDiffuse')
    s2r = nt.nodes.new('ShaderNodeShaderToRGB')
    ramp = nt.nodes.new('ShaderNodeValToRGB')
    emi = nt.nodes.new('ShaderNodeEmission')
    ramp.color_ramp.interpolation = 'CONSTANT'
    e = ramp.color_ramp.elements
    e[0].position = 0.0; e[0].color = (*[lin(c) for c in shade], 1)
    e[1].position = 0.42; e[1].color = (*[lin(c) for c in base], 1)
    nt.links.new(dif.outputs[0], s2r.inputs[0])
    nt.links.new(s2r.outputs[0], ramp.inputs[0])
    nt.links.new(ramp.outputs[0], emi.inputs[0])
    nt.links.new(emi.outputs[0], out.inputs[0])
    m.diffuse_color = (*[lin(c) for c in base], 1)   # 単色表示でも同じ色に
    m['base_rgb'] = list(base); m['shade_rgb'] = list(shade)
    return m

MAT = {k: make(k, *v) for k, v in COL.items()}

def set_single(obj_name, key):
    o = bpy.data.objects[obj_name]
    o.data.materials.clear(); o.data.materials.append(MAT[key])
    for p in o.data.polygons: p.material_index = 0
    return o

set_single('候補6 v3 段1 仕上げ直し', '肌')
set_single('ブラウス候補3', 'ブラウス')
set_single('スカート候補4', 'スカート')
set_single('靴下ア', '靴下')

# 髪: 印の材質は残さず1色(内側の印は面の属性に有る)
set_single('C候補1 髪', '髪')

# パーカー: 本体 / ひも / ファスナー を、つながりの島で分ける
o = set_single('パーカー候補3', 'パーカー')
o.data.materials.append(MAT['ひも']); o.data.materials.append(MAT['ファスナー'])
bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table()
seen = set(); n_himo = n_fas = 0
for v in bm.verts:
    if v.index in seen: continue
    st = [v]; comp = []; seen.add(v.index)
    while st:
        a = st.pop(); comp.append(a)
        for ed in a.link_edges:
            b = ed.other_vert(a)
            if b.index not in seen: seen.add(b.index); st.append(b)
    if len(comp) > 5000 or len(comp) < 3: continue
    xs = [abs(c.co.x) for c in comp]
    himo = min(xs) > 0.07            # ひもは中心から7cmより外。ファスナーは中心寄り
    fs = set(f for c in comp for f in c.link_faces)
    for f in fs: f.material_index = 1 if himo else 2
    if himo: n_himo += len(fs)
    else: n_fas += len(fs)
bm.to_mesh(o.data); bm.free()
print('パーカー: ひもの面', n_himo, 'ファスナーの面', n_fas)

# 靴: 底(高さ18mmより下で、下向きか横向きの面)を別の色に
for nm in ('靴 1 右', '靴 1 左'):
    o = set_single(nm, '靴'); o.data.materials.append(MAT['靴底'])
    zoff = o.matrix_world.translation.z; n = 0
    for p in o.data.polygons:
        if p.center.z + zoff < 0.018:
            p.material_index = 1; n += 1
    print(nm, '底の面', n, '/', len(o.data.polygons))
print('材質を付けた')

# 依頼80: (1) そでの下の、ぎざぎざの暗いすじを消す (2) そで口の奥に見える白(ブラウスのそで)を暗くする。0円。
# 依頼79の .blend の上で、MCPのBlenderで流す: exec(open(このファイル).read())
# (1) 原因: 正面・後ろの絵の「パーカーの色の所だけ残した切りぬき」のはしが、ぎざぎざ。そこに絵の輪郭線も乗っていた。
#     直し: 切りぬきのはしを 12px けずり、ぼかす(絵は4倍なので、元の絵で約3px)。輪郭線は、依頼77の3Dの輪郭線が出すので、絵のはしの線は要らない。
# (2) ブラウスの |x| > 0.36〜0.42m (パーカーのそでの中)を、こげ茶へ切りかえる。
import bpy, numpy as np

def lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

def erode_soft(name, r=12, b=7):
    src = bpy.data.images[name]; w, h = src.size
    a = np.array(src.pixels[:], dtype=np.float32).reshape(h, w, 4)
    al = a[:, :, 3].copy()
    for ax in (0, 1):                      # はしを r px けずる
        m = al.copy()
        for s in range(1, r + 1):
            m = np.minimum(m, np.roll(al, s, axis=ax)); m = np.minimum(m, np.roll(al, -s, axis=ax))
        al = m
    for _ in range(2):                     # ぼかす
        for ax in (0, 1):
            acc = np.zeros_like(al)
            for s in range(-b, b + 1): acc += np.roll(al, s, axis=ax)
            al = acc / (2 * b + 1)
    a[:, :, 3] = np.minimum(al, a[:, :, 3])
    nn = name.replace('.png', '_e.png')
    d = bpy.data.images.get(nn) or bpy.data.images.new(nn, w, h, alpha=True)
    d.pixels = a.ravel(); d.pack(); d.alpha_mode = src.alpha_mode
    d.colorspace_settings.name = src.colorspace_settings.name
    return d

m = bpy.data.materials['色_パーカー_貼り_79']
for n in m.node_tree.nodes:
    if n.type == 'TEX_IMAGE' and n.image.name in ('parka_paste_front.png', 'parka_paste_back.png'):
        n.image = erode_soft(n.image.name)

m = bpy.data.materials['色_ブラウス']; nt = m.node_tree
for n in [n for n in nt.nodes if n.name.startswith('そで奥_')]: nt.nodes.remove(n)
emi = next(n for n in nt.nodes if n.type == 'EMISSION'); prev = emi.inputs['Color'].links[0].from_socket
def N(t, nm):
    n = nt.nodes.new(t); n.name = 'そで奥_' + nm; return n
geo = N('ShaderNodeNewGeometry', 'geo'); sp = N('ShaderNodeSeparateXYZ', 'sp'); nt.links.new(geo.outputs['Position'], sp.inputs[0])
ab = N('ShaderNodeMath', 'abs'); ab.operation = 'ABSOLUTE'; nt.links.new(sp.outputs['X'], ab.inputs[0])
mr = N('ShaderNodeMapRange', 'mr'); mr.inputs['From Min'].default_value = 0.36; mr.inputs['From Max'].default_value = 0.42; mr.clamp = True
nt.links.new(ab.outputs[0], mr.inputs['Value'])
mix = N('ShaderNodeMixRGB', 'mix'); mix.inputs['Color2'].default_value = (lin(150), lin(112), lin(108), 1)
nt.links.new(mr.outputs['Result'], mix.inputs['Fac']); nt.links.new(prev, mix.inputs['Color1']); nt.links.new(mix.outputs['Color'], emi.inputs['Color'])

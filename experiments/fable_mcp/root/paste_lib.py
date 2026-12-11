# 依頼73〜: 「元の絵を、向きごとに貼る」材質を作る共通の道具。
# 1つの材質に、何枚でも絵を足せる。1枚ごとに「どの向きから映すか」「絵のどこが3Dのどこか(倍率と位置)」「どの向きの面に効かせるか」を持つ。
# UV(展開図)は使わない。世界の位置から、絵の場所を計算する。
# 使い方(MCP): exec(open(paste_lib.py).read()) の後、 build_paste_material(...) を呼ぶ。
import bpy

AXES = {  # 映す向き → (絵の横に使う軸, 符号, 面の向きの軸, 符号)。カメラが居る側の面に効く
    'front': ('X', +1, 'Y', -1),   # 前(-y)から見る。絵の右 = +x
    'back':  ('X', -1, 'Y', +1),   # 後ろ(+y)から。絵の右 = -x
    'left':  ('Y', +1, 'X', +1),   # +x 側から。絵の右 = +y(後ろ)
    'right': ('Y', -1, 'X', -1),   # -x 側から。絵の右 = -y(前)
}

def lin(c):
    c = c / 255.0
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

def build_paste_material(name, base_mat_name, layers, power=2.0, shade=True):
    """layers: [dict(image=画像名, view='front', u=(a,b), v=(a,b), sharp=…)]
       u = a * (横の軸の世界座標 * 符号) + b ／ v = a * Z + b  (0〜1 が絵の端から端)"""
    src = bpy.data.materials[base_mat_name]
    m = bpy.data.materials.get(name)
    if m: bpy.data.materials.remove(m)
    m = src.copy(); m.name = name
    nt = m.node_tree
    emi = next(n for n in nt.nodes if n.type == 'EMISSION')
    ramp = next(n for n in nt.nodes if n.type == 'VALTORGB')
    base_col = tuple(ramp.color_ramp.elements[1].color)
    N = lambda t: nt.nodes.new(t)
    L = nt.links.new
    geo = N('ShaderNodeNewGeometry')
    pos = N('ShaderNodeSeparateXYZ'); L(geo.outputs['Position'], pos.inputs[0])
    nrm = N('ShaderNodeSeparateXYZ'); L(geo.outputs['True Normal'], nrm.inputs[0])
    sum_c = None; sum_w = None
    for ly in layers:
        ax, sg, nax, nsg = AXES[ly['view']]
        u = N('ShaderNodeMath'); u.operation = 'MULTIPLY_ADD'; u.inputs[1].default_value = ly['u'][0] * sg; u.inputs[2].default_value = ly['u'][1]
        v = N('ShaderNodeMath'); v.operation = 'MULTIPLY_ADD'; v.inputs[1].default_value = ly['v'][0]; v.inputs[2].default_value = ly['v'][1]
        L(pos.outputs[ax], u.inputs[0]); L(pos.outputs['Z'], v.inputs[0])
        uv = N('ShaderNodeCombineXYZ'); L(u.outputs[0], uv.inputs[0]); L(v.outputs[0], uv.inputs[1])
        tex = N('ShaderNodeTexImage'); tex.image = bpy.data.images[ly['image']]; tex.extension = 'CLIP'; tex.interpolation = 'Cubic'
        L(uv.outputs[0], tex.inputs['Vector'])
        # 面の向きの重み: (面の向き・映す向き) を 0〜1 に切って power 乗
        d = N('ShaderNodeMath'); d.operation = 'MULTIPLY'; d.inputs[1].default_value = nsg; L(nrm.outputs[nax], d.inputs[0])
        lo = ly.get('min_dot', 0.0)
        mr = N('ShaderNodeMapRange'); mr.inputs['From Min'].default_value = lo; mr.inputs['From Max'].default_value = 1.0; mr.clamp = True
        L(d.outputs[0], mr.inputs['Value'])
        pw = N('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = ly.get('power', power); L(mr.outputs['Result'], pw.inputs[0])
        w = N('ShaderNodeMath'); w.operation = 'MULTIPLY'; L(pw.outputs[0], w.inputs[0]); L(tex.outputs['Alpha'], w.inputs[1])
        if 'gain' in ly:
            g = N('ShaderNodeMath'); g.operation = 'MULTIPLY'; g.inputs[1].default_value = ly['gain']; L(w.outputs[0], g.inputs[0]); w = g
        c = N('ShaderNodeVectorMath'); c.operation = 'SCALE'; L(tex.outputs['Color'], c.inputs[0]); L(w.outputs[0], c.inputs['Scale'])
        if sum_c is None:
            sum_c, sum_w = c.outputs[0], w.outputs[0]
        else:
            a = N('ShaderNodeVectorMath'); a.operation = 'ADD'; L(sum_c, a.inputs[0]); L(c.outputs[0], a.inputs[1]); sum_c = a.outputs[0]
            b = N('ShaderNodeMath'); b.operation = 'ADD'; L(sum_w, b.inputs[0]); L(w.outputs[0], b.inputs[1]); sum_w = b.outputs[0]
    den = N('ShaderNodeMath'); den.operation = 'MAXIMUM'; den.inputs[1].default_value = 1e-4; L(sum_w, den.inputs[0])
    inv = N('ShaderNodeMath'); inv.operation = 'DIVIDE'; inv.inputs[0].default_value = 1.0; L(den.outputs[0], inv.inputs[1])
    avg = N('ShaderNodeVectorMath'); avg.operation = 'SCALE'; L(sum_c, avg.inputs[0]); L(inv.outputs[0], avg.inputs['Scale'])
    cov = N('ShaderNodeMath'); cov.operation = 'MULTIPLY'; cov.inputs[1].default_value = 4.0; cov.use_clamp = True; L(sum_w, cov.inputs[0])
    mix = N('ShaderNodeMixRGB'); mix.inputs['Color1'].default_value = base_col
    L(cov.outputs[0], mix.inputs['Fac']); L(avg.outputs[0], mix.inputs['Color2'])
    if shade:   # 影の所は、地の色と影の色の比で暗くする(絵の線や模様は残る)
        tone = N('ShaderNodeVectorMath'); tone.operation = 'DIVIDE'; tone.inputs[1].default_value = base_col[:3]
        L(ramp.outputs['Color'], tone.inputs[0])
        mul = N('ShaderNodeVectorMath'); mul.operation = 'MULTIPLY'; L(mix.outputs['Color'], mul.inputs[0]); L(tone.outputs[0], mul.inputs[1])
        L(mul.outputs[0], emi.inputs['Color'])
    else:
        L(mix.outputs['Color'], emi.inputs['Color'])
    return m

def fit_uv(lo, hi, px_lo, px_hi, size=1024.0, flip=False):
    """世界座標 lo..hi が、絵の px_lo..px_hi に当たる時の (a, b)。flip=True は縦(上が小さいpx)。"""
    if not flip:
        a = (px_hi - px_lo) / (hi - lo) / size
        b = px_lo / size - a * lo
    else:       # v = 1 - (px_top + (hi - Z)/(hi-lo)*(px_bot-px_top))/size
        a = (px_hi - px_lo) / (hi - lo) / size
        b = 1.0 - (px_lo + hi * (px_hi - px_lo) / (hi - lo)) / size
    return (a, b)

def add_overlay(mat_name, layers, color=(255, 234, 224), strength=1.0, power=4.0):
    """出来ている貼りの材質の上に、もう1段(つや等)を重ねる。絵の透明度(アルファ)を濃さに使う。"""
    m = bpy.data.materials[mat_name]; nt = m.node_tree
    emi = next(n for n in nt.nodes if n.type == 'EMISSION')
    prev = emi.inputs['Color'].links[0].from_socket
    N = lambda t: nt.nodes.new(t); L = nt.links.new
    geo = N('ShaderNodeNewGeometry')
    pos = N('ShaderNodeSeparateXYZ'); L(geo.outputs['Position'], pos.inputs[0])
    nrm = N('ShaderNodeSeparateXYZ'); L(geo.outputs['True Normal'], nrm.inputs[0])
    sa = sw = None
    for ly in layers:
        ax, sg, nax, nsg = AXES[ly['view']]
        u = N('ShaderNodeMath'); u.operation = 'MULTIPLY_ADD'; u.inputs[1].default_value = ly['u'][0] * sg; u.inputs[2].default_value = ly['u'][1]
        v = N('ShaderNodeMath'); v.operation = 'MULTIPLY_ADD'; v.inputs[1].default_value = ly['v'][0]; v.inputs[2].default_value = ly['v'][1]
        L(pos.outputs[ax], u.inputs[0]); L(pos.outputs['Z'], v.inputs[0])
        uv = N('ShaderNodeCombineXYZ'); L(u.outputs[0], uv.inputs[0]); L(v.outputs[0], uv.inputs[1])
        tex = N('ShaderNodeTexImage'); tex.image = bpy.data.images[ly['image']]; tex.extension = 'CLIP'; tex.interpolation = 'Cubic'
        L(uv.outputs[0], tex.inputs['Vector'])
        d = N('ShaderNodeMath'); d.operation = 'MULTIPLY'; d.inputs[1].default_value = nsg; d.use_clamp = True; L(nrm.outputs[nax], d.inputs[0])
        pw = N('ShaderNodeMath'); pw.operation = 'POWER'; pw.inputs[1].default_value = power; L(d.outputs[0], pw.inputs[0])
        wa = N('ShaderNodeMath'); wa.operation = 'MULTIPLY'; L(pw.outputs[0], wa.inputs[0]); L(tex.outputs['Alpha'], wa.inputs[1])
        if sa is None: sa, sw = wa.outputs[0], pw.outputs[0]
        else:
            a = N('ShaderNodeMath'); a.operation = 'ADD'; L(sa, a.inputs[0]); L(wa.outputs[0], a.inputs[1]); sa = a.outputs[0]
            b = N('ShaderNodeMath'); b.operation = 'ADD'; L(sw, b.inputs[0]); L(pw.outputs[0], b.inputs[1]); sw = b.outputs[0]
    den = N('ShaderNodeMath'); den.operation = 'MAXIMUM'; den.inputs[1].default_value = 1e-4; L(sw, den.inputs[0])
    fac = N('ShaderNodeMath'); fac.operation = 'DIVIDE'; L(sa, fac.inputs[0]); L(den.outputs[0], fac.inputs[1])
    st = N('ShaderNodeMath'); st.operation = 'MULTIPLY'; st.inputs[1].default_value = strength; st.use_clamp = True; L(fac.outputs[0], st.inputs[0])
    mix = N('ShaderNodeMixRGB'); mix.inputs['Color2'].default_value = (*[lin(c) for c in color], 1)
    L(st.outputs[0], mix.inputs['Fac']); L(prev, mix.inputs['Color1']); L(mix.outputs['Color'], emi.inputs['Color'])
    return m

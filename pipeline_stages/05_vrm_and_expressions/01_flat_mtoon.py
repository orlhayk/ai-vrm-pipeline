# 依頼116 段1: 色が1色の材質を MToon へ。線(ソリッド化)は MToon の輪郭線へ。マスクと変形は確定。
import bpy
def lin(c): return (c[0],c[1],c[2],1.0)
def ramp_colors(mat):
    r=next(n for n in mat.node_tree.nodes if n.type=='VALTORGB' and not n.name.startswith('AO'))
    e=r.color_ramp.elements; return tuple(e[0].color[:3]),tuple(e[-1].color[:3])
def line_info(o):
    sol=next((m for m in o.modifiers if m.type=='SOLIDIFY'),None)
    lm=next((m for m in o.data.materials if m and m.name.startswith('線_')),None)
    col=(0.2,0.1,0.1)
    if lm:
        for n in lm.node_tree.nodes:
            if n.type=='EMISSION': col=tuple(n.inputs[0].default_value[:3])
    return (abs(sol.thickness) if sol else 0.0), col
def to_mtoon(mat,base,shade,width,lcol,img=None,shade_img=None,alpha='OPAQUE',double=False):
    e=mat.vrm_addon_extension.mtoon1; e.enabled=True
    e.pbr_metallic_roughness.base_color_factor=lin(base)
    x=e.extensions.vrmc_materials_mtoon
    x.shade_color_factor=shade[:3]
    x.shading_shift_factor=-0.05; x.shading_toony_factor=0.95
    x.gi_equalization_factor=1.0
    if img:
        e.pbr_metallic_roughness.base_color_texture.index.source=img
        x.shade_multiply_texture.index.source=shade_img or img
    if width>0:
        x.outline_width_mode='worldCoordinates'; x.outline_width_factor=width
        x.outline_color_factor=lcol[:3]; x.outline_lighting_mix_factor=0.0
    else:
        x.outline_width_mode='none'
    e.alpha_mode=alpha; e.double_sided=double
FLAT=['色_スカート','色_ブラウス','色_肌','色_肌_手114','色_靴下','色_靴底']
def run_flat():
    done=set()
    for o in bpy.data.objects:
        if o.type!='MESH' or o.hide_render or o.name.startswith('手候補'): continue
        w,lc=line_info(o)
        for m in o.data.materials:
            if m and m.name in FLAT and m.name not in done:
                sh,ba=ramp_colors(m); to_mtoon(m,ba,sh,w,lc,double=(m.name in('色_スカート','色_ブラウス'))); done.add(m.name)
                print(m.name,[round(c,2) for c in ba],[round(c,2) for c in sh],round(w,5),[round(c,2) for c in lc])
def strip_lines_and_apply():
    for o in bpy.data.objects:
        if o.type!='MESH' or o.hide_render or o.name.startswith('手候補'): continue
        bpy.context.view_layer.objects.active=o
        for md in list(o.modifiers):
            if md.type=='SOLIDIFY': o.modifiers.remove(md)
        for md in list(o.modifiers):
            if md.type in('MASK','DISPLACE'):
                with bpy.context.temp_override(object=o,active_object=o): bpy.ops.object.modifier_apply(modifier=md.name)
        for i in reversed(range(len(o.data.materials))):
            m=o.data.materials[i]
            if m and m.name.startswith('線_'):
                used=any(p.material_index==i for p in o.data.polygons)
                if not used: o.data.materials.pop(index=i)
                else: print('線の面が残っている',o.name)
        print(o.name,[m.type for m in o.modifiers],len(o.data.vertices))

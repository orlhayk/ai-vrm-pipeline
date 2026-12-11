"""依頼89のMCP台本で使う座標・材質。"""
import json
from pathlib import Path
import runpy

ROOT=Path('./work/mcp_workspace/88_astra_main')
ASSETS=ROOT/'89_assets'
G=json.loads((ASSETS/'geometry.json').read_text())
old=runpy.run_path(str(ROOT/'88_face_common.py'))

def drive(socket, variables, expression, prop='default_value'):
    d=socket.driver_add(prop).driver
    for name,(keys,label) in variables.items():
        v=d.variables.new()
        v.name=name
        v.type='SINGLE_PROP'
        v.targets[0].id_type='KEY'
        v.targets[0].id=keys
        v.targets[0].data_path=keys.key_blocks[label].path_from_id('value')
    d.expression=expression

def texture(tree,uv,path,mask=False):
    import bpy
    im=bpy.data.images.load(str(path),check_existing=True)
    im.reload()
    if mask: im.colorspace_settings.name='Non-Color'
    n=tree.nodes.new('ShaderNodeTexImage')
    n.image=im
    n.extension='EXTEND'
    n.interpolation='Linear'
    tree.links.new(uv,n.inputs['Vector'])
    return n.outputs['Color']

def art_material(name,uv_name,styles,controller,blink=None):
    """各絵は不透明RGB＋独立した被覆率。透明な色をRGB演算へ入れない。"""
    import bpy
    m=bpy.data.materials.new(name)
    m['依頼89']=True
    m.use_nodes=True
    t=m.node_tree
    t.nodes.clear()
    out=t.nodes.new('ShaderNodeOutputMaterial')
    uv=t.nodes.new('ShaderNodeUVMap');uv.uv_map=uv_name
    back=t.nodes.new('ShaderNodeBsdfTransparent').outputs[0]
    for label,stem in styles.items():
        rgb=texture(t,uv.outputs[0],ASSETS/(stem+'_rgb.png'))
        mask=texture(t,uv.outputs[0],ASSETS/(stem+'_mask.png'),True)
        em=t.nodes.new('ShaderNodeEmission');t.links.new(rgb,em.inputs[0])
        gate=t.nodes.new('ShaderNodeMath');gate.operation='MULTIPLY'
        t.links.new(mask,gate.inputs[0])
        if controller is None:
            gate.inputs[1].default_value=1
        else:
            vv={'v':(controller,label)}
            if blink: vv['b']=(blink,'まばたき')
            drive(gate.inputs[1],vv,'min(1,3*v)*(1-b)' if blink else 'min(1,3*v)')
        mix=t.nodes.new('ShaderNodeMixShader')
        t.links.new(gate.outputs[0],mix.inputs[0]);t.links.new(back,mix.inputs[1]);t.links.new(em.outputs[0],mix.inputs[2])
        back=mix.outputs[0]
    t.links.new(back,out.inputs[0])
    m.surface_render_method='DITHERED'
    return m

def install(layers,coll):
    import bpy
    previous=[mat for name,_ in layers if (obj:=bpy.data.objects.get(name)) for mat in obj.data.materials if mat and mat.get('依頼89')]
    old['install'](layers,coll)
    for mat in previous:
        if mat.users==0:bpy.data.materials.remove(mat)

def brow_xy(kind,side,x,y,box):
    t=min(1,max(0,(x-box[0])/(box[2]-box[0])))
    inner=1-t if side=='R' else t
    shifts={'まゆ_上げ':-15,'まゆ_下げ':10,'まゆ_怒り':-8+22*inner,'まゆ_困り':9-24*inner}
    return x,y+shifts[kind]

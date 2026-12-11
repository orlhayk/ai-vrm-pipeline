# 依頼116 段2: 絵を投影で貼っている材質を、UVの絵へ焼く。光の影(トゥーン)は外して、明るい側の色だけを焼く。
import bpy,os
TEXDIR='./work/mcp_workspace/116_vrm/tex/'
def ensure_uv(o,name='vrm_uv',only=None):
    me=o.data
    if name in me.uv_layers: me.uv_layers.active=me.uv_layers[name]; return
    uv=me.uv_layers.new(name=name); me.uv_layers.active=uv; uv.active_render=True
    bpy.ops.object.select_all(action='DESELECT'); o.hide_set(False); o.select_set(True); bpy.context.view_layer.objects.active=o
    idx={k for k,sl in enumerate(o.material_slots) if only is None or (sl.material and sl.material.name in only)}
    for pl in me.polygons: pl.select=(pl.material_index in idx)
    for e in me.edges: e.select=False
    for v in me.vertices: v.select=False
    for pl in me.polygons:
        if pl.select:
            for vi in pl.vertices: me.vertices[vi].select=True
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_mode(type='FACE')
    bpy.ops.uv.smart_project(angle_limit=1.15,island_margin=0.003)
    bpy.ops.object.mode_set(mode='OBJECT')
    uvd=me.uv_layers[name].data
    for pl in me.polygons:      # 焼かない面は1点へつぶす（新しいUVは面ごとに全面へ広がっているため）
        if pl.material_index not in idx:
            for li in pl.loop_indices: uvd[li].uv=(0.0,0.0)
def flatten_toon(mat):
    """トゥーンの影を外す。戻すための情報を返す"""
    nt=mat.node_tree; undo=[]
    for n in nt.nodes:
        if n.type=='VALTORGB' and not n.name.startswith('AO'):
            for l in list(n.inputs[0].links):
                undo.append(('link',l.from_socket,n.inputs[0])); nt.links.remove(l)
            undo.append(('val',n.inputs[0],n.inputs[0].default_value)); n.inputs[0].default_value=1.0
        if n.type=='MIX_RGB' and n.name.startswith('AO'):
            undo.append(('val',n.inputs[0],n.inputs[0].default_value)); n.inputs[0].default_value=0.0
    return undo
def bake_copy(m,img):
    """材質の写しを作り、焼き先の絵の節点が「最初の絵の節点」になるように並べ直す"""
    c=m.copy(); c.name='焼き用_'+m.name; nt=c.node_tree
    old=[n for n in nt.nodes if n.type=='TEX_IMAGE']
    t=nt.nodes.new('ShaderNodeTexImage'); t.image=img; t.name='焼き先'
    for n in old:
        r=nt.nodes.new('ShaderNodeTexImage'); r.image=n.image; r.extension=n.extension; r.interpolation=n.interpolation; r.projection=n.projection
        for l in list(n.inputs[0].links): nt.links.new(l.from_socket,r.inputs[0])
        for k,so in enumerate(n.outputs):
            for l in list(so.links): nt.links.new(r.outputs[k],l.to_socket)
        nt.nodes.remove(n)
    for n in nt.nodes: n.select=False
    t.select=True; nt.nodes.active=t
    return c
def bake_obj(objname,size=2048,only=None,rest=True):
    os.makedirs(TEXDIR,exist_ok=True)
    sc=bpy.context.scene; o=bpy.data.objects[objname]; arm=bpy.data.objects['候補6_骨_106']
    ensure_uv(o,only=only)
    img=bpy.data.images.get('焼き_'+objname) or bpy.data.images.new('焼き_'+objname,size,size,alpha=False)
    orig=[sl.material for sl in o.material_slots]; cps=[]   # 物ごとの材質(OBJECT)もあるので、必ず material_slots を使う
    for k,m in enumerate(orig):
        if not m: continue
        c=bake_copy(m,img); cps.append(c)
        if only is None or m.name in only: flatten_toon(c)
        o.material_slots[k].material=c
    eng=sc.render.engine; sc.render.engine='CYCLES'; sc.cycles.samples=1; sc.cycles.use_denoising=False
    pp=arm.data.pose_position
    if rest: arm.data.pose_position='REST'
    bpy.ops.object.select_all(action='DESELECT'); o.select_set(True); bpy.context.view_layer.objects.active=o
    sc.render.bake.margin=12; sc.render.bake.use_clear=True
    try:
        bpy.ops.object.bake(type='EMIT')
        img.filepath_raw=TEXDIR+objname.replace(' ','_')+'.png'; img.file_format='PNG'; img.save()
        res=img.filepath_raw
    except Exception as e:
        res='ERR '+str(e)[-300:]
    arm.data.pose_position=pp; sc.render.engine=eng
    for k,m in enumerate(orig): o.material_slots[k].material=m
    for c in cps: bpy.data.materials.remove(c)
    return res

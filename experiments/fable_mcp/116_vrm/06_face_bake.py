# 依頼116 段4: 顔の部品を「表情ごとの絵」として正面から撮る（透明の地）。
# 方式: 目・まゆ・口は、節点とドライバーで絵を混ぜているので、そのままでは VRM へ行かない。
#       表情ごとに見た目を撮って1枚の板にし、板を肌の前後へ出し入れして切りかえる。
import bpy,os
from mathutils import Vector
exec(open('./work/mcp_workspace/111_yure/lib111.py').read())
FDIR='./work/mcp_workspace/116_vrm/face/'
EXPR=('まばたき','笑い目','じと目','おどろき','あ','い','う','え','お','にっこり','まゆ_上げ','まゆ_下げ','まゆ_怒り','まゆ_困り','視線_外','視線_内','視線_上','視線_下')
PARTS={'目R':['目84_まぶた','目84_二重','目84_白目','目84_黒目','目85_閉じ目','目89_R_表情'],
       '目L':['目87L_まぶた','目87L_二重','目87L_白目','目87L_黒目','目87L_閉じ目','目89_L_表情'],
       '口':['口86_絵'],'まゆR':['まゆ87_R'],'まゆL':['まゆ87_L']}
ALLP=[n for v in PARTS.values() for n in v]
def set_face(**kw):
    T=face_targets(EXPR)
    for n in EXPR:
        for kb in T[n]: kb.value=kw.get(n,0.0)
    bpy.context.view_layer.update()
def prep_scene():
    """動きを消して立ち姿(骨の初期の姿)へ。透明の材質を用意"""
    clear_anim()
    for pb in arm.pose.bones:
        pb.rotation_mode='QUATERNION'; pb.rotation_quaternion=(1,0,0,0); pb.location=(0,0,0); pb.scale=(1,1,1)
    set_face()
    m=bpy.data.materials.get('116_透明')
    if not m:
        m=bpy.data.materials.new('116_透明'); m.use_nodes=True; nt=m.node_tree; nt.nodes.clear()
        o=nt.nodes.new('ShaderNodeOutputMaterial'); t=nt.nodes.new('ShaderNodeBsdfTransparent'); nt.links.new(t.outputs[0],o.inputs[0]); m.blend_method='HASHED'
    return m
def region(names,margin=0.004):
    dg=bpy.context.evaluated_depsgraph_get(); xs=[];zs=[];ys=[]
    for n in names:
        o=bpy.data.objects[n]; e=o.evaluated_get(dg); me=e.data
        for v in me.vertices:
            p=e.matrix_world@v.co; xs.append(p.x); zs.append(p.z); ys.append(p.y)
    return (min(xs)-margin,max(xs)+margin,min(zs)-margin,max(zs)+margin,min(ys))
def shoot(name,show,reg,ppm=14000,samples=64):
    """show の物だけを正面から撮る。reg=(x0,x1,z0,z1,ymin)。戻り値: 絵の道"""
    os.makedirs(FDIR,exist_ok=True)
    sc=bpy.context.scene; tr=prep_scene.__globals__.get('_TR') or bpy.data.materials['116_透明']
    x0,x1,z0,z1,ymin=reg; w=x1-x0; h=z1-z0
    cd=bpy.data.cameras.get('116_cam') or bpy.data.cameras.new('116_cam'); cd.type='ORTHO'
    co=bpy.data.objects.get('116_cam') or bpy.data.objects.new('116_cam',cd)
    if co.name not in sc.collection.objects: sc.collection.objects.link(co)
    co.location=((x0+x1)/2,ymin-0.5,(z0+z1)/2); co.rotation_euler=(1.5707963,0,0); cd.ortho_scale=max(w,h); cd.clip_start=0.01; cd.clip_end=5
    saved=[]
    for o in bpy.data.objects:
        if o.type!='MESH': continue
        if o.name in show: continue
        if False and o.name=='C候補1 髪':   # 髪を透明にすると、髪ごしの半透明の描き方になる。髪はふつうに隠す
            saved.append(('mat',o,[s.material for s in o.material_slots]))
            for s in o.material_slots: s.material=tr
        else:
            saved.append(('hide',o,o.hide_render)); o.hide_render=True
    old=(sc.camera,sc.render.resolution_x,sc.render.resolution_y,sc.render.film_transparent,sc.render.image_settings.color_mode,sc.eevee.taa_render_samples,sc.render.filepath)
    sc.camera=co; sc.render.resolution_x=max(8,int(round(w*ppm))); sc.render.resolution_y=max(8,int(round(h*ppm)))
    sc.render.film_transparent=True; sc.render.image_settings.file_format='PNG'; sc.render.image_settings.color_mode='RGBA'; sc.eevee.taa_render_samples=samples
    sc.render.filepath=FDIR+name+'.png'
    try: bpy.ops.render.render(write_still=True)
    finally:
        for k,o,v in saved:
            if k=='hide': o.hide_render=v
            else:
                for s,m in zip(o.material_slots,v): s.material=m
        sc.camera,sc.render.resolution_x,sc.render.resolution_y,sc.render.film_transparent,sc.render.image_settings.color_mode,sc.eevee.taa_render_samples,sc.render.filepath=old
    return FDIR+name+'.png',(sc.render.resolution_x,sc.render.resolution_y)

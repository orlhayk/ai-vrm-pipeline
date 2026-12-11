# 依頼116: 書き出しの入口。失敗しても長い文を返さない。
import bpy,os,logging,io,contextlib,json,struct,traceback
ARMN='候補6_骨_106'
def vrm_export(out,names=None,skip=()):
    arm=bpy.data.objects[ARMN]
    bpy.ops.object.select_all(action='DESELECT'); n=0
    for o in bpy.data.objects:
        if o.type!='MESH' or o.name not in bpy.context.view_layer.objects: continue
        ok=(o.name in names) if names is not None else (not o.hide_render and not o.name.startswith('手候補'))
        if ok and o.name not in skip:
            o.hide_set(False); o.select_set(True); n+=1
    arm.select_set(True); bpy.context.view_layer.objects.active=arm
    logging.disable(logging.ERROR); buf=io.StringIO(); err=None
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            bpy.ops.export_scene.vrm(filepath=out,export_only_selections=True,armature_object_name=ARMN,ignore_warning=True)
    except Exception as e:
        s=str(e); i=s.find('Error:'); err=[l for l in s.split('\\n') if 'Error' in l or 'error' in l][-3:]
        if not err: err=s[-300:]
    finally: logging.disable(logging.NOTSET)
    if err: return {'n':n,'err':err}
    d=open(out,'rb').read(); k=struct.unpack('<I',d[12:16])[0]; j=json.loads(d[20:20+k])
    return {'n':n,'MB':round(len(d)/1e6,2),'meshes':[(m['name'],len(m['primitives']),len(m['primitives'][0].get('targets',[]))) for m in j.get('meshes',[])],
            'mats':len(j.get('materials',[])),'tex':len(j.get('textures',[])),'json':j}

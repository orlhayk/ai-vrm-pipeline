"""元の94と95の写しを同じ一時シーン・照明・正射影で撮影。保存せず復帰。"""
def shoot95():
    import bpy, math, os, runpy, shutil, subprocess, tempfile
    from pathlib import Path
    from mathutils import Vector
    root=Path('./work/mcp_workspace/92_astra_export')
    C=runpy.run_path(str(root/'95_common.py'))
    src=bpy.context.scene;win=bpy.context.window;old_layer=win.view_layer
    col=bpy.data.collections.get('95_VRM試験')
    if not col or col.get('95_所有')!='kouho6_export95_v1':raise ValueError('95_vrm_test.py を先に実行してください')
    names=runpy.run_path(str(root/'92_blend_read.py'))['PARTS']
    if not all(src.objects[f'目89_{s}_表情'].material_slots[0].material.get('94_版')=='94.1' for s in 'RL'):
        raise ValueError('撮影元が94のシーンと一致しません')
    doc,_=C['read'](C['VRM']);presets=doc['extensions']['VRMC_vrm']['expressions']['preset']
    def controls(objects):
        found=[]
        for obj in objects:
            keys=getattr(obj.data,'shape_keys',None)
            if not keys:continue
            driven={fc.data_path for fc in keys.animation_data.drivers} if keys.animation_data else set()
            for k in list(keys.key_blocks)[1:]:
                if k.path_from_id('value') not in driven:found.append((obj,k,k.value))
        return found
    a=[];b=controls(col.objects)
    def pose(lane,name,t):
        if lane=='94':
            for ob,k,_ in a:
                side='R' if ob.name.startswith(('目84_','目85_')) else 'L' if ob.name.startswith('目87L_') else ''
                active=(name=='aa' and k.name=='あ') or (k.name=='まばたき' and
                    (name=='blink' or (name=='blinkLeft' and side=='R') or (name=='blinkRight' and side=='L')))
                k.value=t if active else 0.
        else:
            for _,k,_ in b:k.value=0.
            for bind in presets[name]['morphTargetBinds']:
                ob=col.objects[doc['nodes'][bind['node']]['name']]
                k=ob.data.shape_keys.key_blocks[bind['index']+1];k.value+=bind['weight']*t
        win.view_layer.update()

    out=root/'95_shots_blender';out.mkdir(exist_ok=True)
    data=bpy.data.cameras.new('95_撮影専用')
    cam=bpy.data.objects.new('95_撮影専用',data)
    sc=None
    appended=set()
    try:
        # 94のドライバーとその参照先を保存版からローカルコピー。撮影中も元のキーは動かさない。
        before=set(bpy.data.user_map())
        try:
            # Blenderは開いているファイル自身をライブラリにできないため別パスにコピー。
            # 94の画像パスは保存版で全件確認済み（絶対パスまたはパック）。
            with tempfile.TemporaryDirectory(dir=out,prefix='95_原形_') as directory:
                library=Path(directory)/'95_参照.blend'
                shutil.copyfile(C['SOURCE'],library)
                with bpy.data.libraries.load(str(library),link=False) as (available,loaded):
                    loaded.objects=list(names)
                originals=list(loaded.objects)
        finally:
            appended=set(bpy.data.user_map()).difference(before)
        if any(ob not in appended or ob.data not in appended for ob in originals):
            raise RuntimeError('94撮影用の独立コピーを作れませんでした')
        if any(ob.data.shape_keys and ob.data.shape_keys not in appended for ob in originals):
            raise RuntimeError('94の形キーが独立していません')
        a=controls(originals)
        sc=src.copy()
        if sc.collection==src.collection:raise RuntimeError('元シーンのコレクション分離に失敗')
        sc.name='95_撮影中';win.scene=sc
        for child in list(sc.collection.children):sc.collection.children.unlink(child)
        for ob in list(sc.collection.objects):sc.collection.objects.unlink(ob)
        for ob in src.objects:
            if ob.type=='LIGHT':sc.collection.objects.link(ob)
        sc.collection.objects.link(cam);sc.camera=cam;data.type='ORTHO';data.ortho_scale=.30
        data.clip_start=.01;data.clip_end=5
        r=sc.render;r.resolution_x=r.resolution_y=440;r.resolution_percentage=100
        r.pixel_aspect_x=r.pixel_aspect_y=1;r.use_border=r.use_multiview=False
        r.use_compositing=False;r.use_sequencer=False;r.film_transparent=False;r.image_settings.file_format='PNG'
        r.use_file_extension=True;r.use_stamp=False
        # 他のビュー層の除外・材質上書きを持ち込まない。
        for vl in sc.view_layers:
            vl.use=(vl==win.view_layer)
        win.view_layer.material_override=None
        with tempfile.TemporaryDirectory(dir=out,prefix='95_撮影中_') as staging:
            stage=Path(staging)
            for lane in ('94','95'):
                (stage/lane).mkdir()
                if lane=='94':
                    for ob in originals:sc.collection.objects.link(ob)
                else:
                    for ob in originals:sc.collection.objects.unlink(ob)
                    sc.collection.children.link(col)
                for name in C['EXPRS']:
                    for pct in (0,25,50,75,100):
                        pose(lane,name,pct/100)
                        for angle in (0,45):
                            rad=math.radians(angle);d=Vector((math.sin(rad),-math.cos(rad),0))
                            cam.location=Vector((0,-.03,1.461))+d
                            cam.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler()
                            dest=stage/lane/f'{name}_{angle}_{pct:03}.png'
                            r.filepath=str(dest);bpy.ops.render.render(write_still=True,scene=sc.name)
                            if not dest.is_file():raise IOError(dest)
            for lane in ('94','95'):
                (out/lane).mkdir(exist_ok=True)
                for p in (stage/lane).glob('*.png'):p.replace(out/lane/p.name)
    finally:
        for _,k,v in b:k.value=v
        win.scene=src;win.view_layer=old_layer
        if sc:bpy.data.scenes.remove(sc)
        if appended:bpy.data.batch_remove(ids=appended)
        bpy.data.objects.remove(cam,do_unlink=True);bpy.data.cameras.remove(data)
        win.view_layer.update()
    env={k:v for k,v in os.environ.items() if k not in ('PYTHONHOME','PYTHONPATH')}
    sub=subprocess.run([str(C['PYTHON']),'-B',str(root/'95_sheets.py'),'blender'],env=env,cwd=root,capture_output=True,text=True)
    if sub.returncode:raise RuntimeError(sub.stderr)
    print('80枚、横一覧4枚、94と95の画素差',out)
try:
    shoot95()
except BaseException:
    import traceback
    traceback.print_exc()
    raise

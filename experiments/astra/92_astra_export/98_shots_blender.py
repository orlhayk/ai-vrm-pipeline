"""元の94と98の写しを同じ一時シーン・照明・正射影で撮影。保存せず復帰。"""
def shoot98(batch,out,version):
    import bpy, math, os, runpy, shutil, subprocess, tempfile
    from pathlib import Path
    from mathutils import Vector
    root=Path('./work/mcp_workspace/92_astra_export')
    C=runpy.run_path(str(root/'98_common.py'))
    src=bpy.context.scene;win=bpy.context.window;old_layer=win.view_layer
    col=bpy.data.collections.get(version+'_VRM試験')
    if not col or col.get(version+'_所有')!='kouho6_export'+version+'_v1':raise ValueError(version+'_vrm_test.py を先に実行してください')
    names=runpy.run_path(str(root/'92_blend_read.py'))['PARTS']
    if not all(src.objects[f'目89_{s}_表情'].material_slots[0].material.get('94_版')=='94.1' for s in 'RL'):
        raise ValueError('撮影元が94のシーンと一致しません')
    doc,_=C['read'](root/(version+'_試験.vrm'));eg=doc['extensions']['VRMC_vrm']['expressions'];presets={**eg['preset'],**eg.get('custom',{})}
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
    matvals={m['name']:m['pbrMetallicRoughness'].get('baseColorFactor',[1]*4)[3] for m in doc['materials'] if m['alphaMode']=='MASK' and version=='98'}
    sockets={n:bpy.data.materials[n].node_tree.nodes['98_表示係数'].inputs[1] for n in matvals}
    old_alpha={n:s.default_value for n,s in sockets.items()}
    def pose(lane,raw):
        if lane=='94':
            for ob,k,_ in a:
                side='R' if ob.name.startswith(('目84_','目85_')) else 'L' if ob.name.startswith('目87L_') else ''
                controls94={'aa':'あ','ih':'い','ou':'う','ee':'え','oh':'お','smile':'にっこり'}
                val=sum(v for n,v in raw.items() if controls94.get(n)==k.name)
                if k.name=='まばたき':
                    val+=raw.get('blink',0)+(.3*raw.get('sad',0))+raw.get({'R':'blinkLeft','L':'blinkRight'}.get(side,''),0)
                for n,(eye,mouth,w,brow) in C['EMOTIONS'].items():
                    if k.name==brow or k.name=={'happy':'笑い目','angry':'じと目','surprised':'おどろき'}.get(eye):
                        val+=raw.get(n,0)
                    if k.name=={**controls94,'smile':'にっこり'}[mouth]:val+=raw.get(n,0)*w
                k.value=min(1,val)
        else:
            weights=C['effective'](raw,presets);alpha=matvals.copy()
            for _,k,_ in b:k.value=0.
            for name,t in weights.items():
                for bind in presets[name]['morphTargetBinds']:
                    ob=col.objects[doc['nodes'][bind['node']]['name']]
                    key=ob.data.shape_keys.key_blocks[bind['index']+1];key.value+=bind['weight']*t
                for bind in presets[name].get('materialColorBinds',[]):
                    n=doc['materials'][bind['material']]['name'];alpha[n]+=t*(bind['targetValue'][3]-matvals[n])
            for n,sock in sockets.items():sock.default_value=max(0,alpha[n])
        win.view_layer.update()

    out.mkdir(exist_ok=True)
    data=bpy.data.cameras.new('98_撮影専用')
    cam=bpy.data.objects.new('98_撮影専用',data)
    sc=None
    appended=set()
    try:
        # 94のドライバーとその参照先を保存版からローカルコピー。撮影中も元のキーは動かさない。
        before=set(bpy.data.user_map())
        try:
            # Blenderは開いているファイル自身をライブラリにできないため別パスにコピー。
            # 94の画像パスは保存版で全件確認済み（絶対パスまたはパック）。
            with tempfile.TemporaryDirectory(dir=out,prefix='98_原形_') as directory:
                library=Path(directory)/'98_参照.blend'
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
        sc.name='98_撮影中';win.scene=sc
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
        with tempfile.TemporaryDirectory(dir=out,prefix='98_撮影中_') as staging:
            stage=Path(staging)
            for lane in ('94',version):
                (stage/lane).mkdir()
                if lane=='94':
                    for ob in originals:sc.collection.objects.link(ob)
                else:
                    for ob in originals:sc.collection.objects.unlink(ob)
                    sc.collection.children.link(col)
                for name,pct,raw in batch:
                    pose(lane,raw)
                    for angle in (0,45):
                        rad=math.radians(angle);d=Vector((math.sin(rad),-math.cos(rad),0))
                        cam.location=Vector((0,-.03,1.461))+d
                        cam.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler()
                        dest=stage/lane/f"{name}_{angle}_{C['label'](pct)}.png"
                        r.filepath=str(dest);bpy.ops.render.render(write_still=True,scene=sc.name)
                        if not dest.is_file():raise IOError(dest)
            for lane in ('94',version):
                (out/lane).mkdir(exist_ok=True)
                for p in (stage/lane).glob('*.png'):p.replace(out/lane/p.name)
    finally:
        for _,k,v in b:k.value=v
        for n,sock in sockets.items():sock.default_value=old_alpha[n]
        win.scene=src;win.view_layer=old_layer
        if sc:bpy.data.scenes.remove(sc)
        if appended:bpy.data.batch_remove(ids=appended)
        bpy.data.objects.remove(cam,do_unlink=True);bpy.data.cameras.remove(data)
        win.view_layer.update()

def schedule98(step,only,version,shooter):
    import bpy,hashlib,json,runpy,time,traceback
    from pathlib import Path
    root=Path('./work/mcp_workspace/92_astra_export')
    C=runpy.run_path(str(root/'98_common.py'))
    if version not in ('95','98'):raise ValueError(version)
    out=root/('98_shots_blender' if version=='98' else '98_95境界Blender');out.mkdir(exist_ok=True)
    if '98_撮影中' in bpy.app.driver_namespace:
        print('98撮影は既に進行中です');return
    if version=='98':
        col=bpy.data.collections.get('98_VRM試験')
        if not col or col.get('98_VRM_SHA256')!=hashlib.sha256(C['VRM'].read_bytes()).hexdigest():
            raise ValueError('開いている98とディスクのVRMが一致しません。98_vrm_test.pyを先に実行してください')
    cases=[row for row in C['cases'](step) if not only or row[0] in only]
    if version=='95':cases=[row for row in cases if row[0]=='blink']
    if not cases:raise ValueError('対象の表情がありません')
    def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    signature=sha(root/(version+'_試験.vrm'))+' '+sha(root/'98_shots_blender.py')
    manifest=out/'98_版.txt'
    # バージョンごとに写真を分け、更新後の97の絵と過去の写真の混在を防ぐ。
    base=out/(signature.split()[0][:12]+'_'+signature.split()[1][:8]);base.mkdir(exist_ok=True)
    manifest.write_text(base.name)
    def missing(row):
        return any(not (base/lane/f"{row[0]}_{ang}_{C['label'](row[1])}.png").is_file()
                   for lane in ('94',version) for ang in (0,45))
    pending=[row for row in cases if missing(row)]
    if not pending:print('指定範囲は全枚完了',base);return
    src=bpy.context.scene;window=bpy.context.window
    hidden=bpy.app.driver_namespace
    hidden['98_撮影中']=True
    def log(s):
        print(s,flush=True)
        with (out/'98_撮影.log').open('a') as f:f.write(time.strftime('%H:%M:%S ')+s+'\n')
    def tick():
        try:
            if window.scene!=src:raise RuntimeError('実行元の94シーンが変わりました。撮影を中断')
            job=pending[:5];log(f'残り{len(pending)}組 / 次は {job[0][0]} {job[0][1]}%')
            with bpy.context.temp_override(window=window):shooter(job,base,version)
            del pending[:len(job)]
            if pending:return .2
            log('撮影完了 '+str(base))
            if version=='95':hidden.pop('98_撮影中',None);return None
            import os,subprocess
            env={k:v for k,v in os.environ.items() if k not in ('PYTHONHOME','PYTHONPATH')}
            job=subprocess.run([str(C['PYTHON']),'-B',str(root/'98_check.py')],cwd=root,env=env,
                               capture_output=True,text=True,timeout=45)
            if job.returncode:raise RuntimeError(job.stderr)
            log('横一覧の更新完了')
        except BaseException:
            log(traceback.format_exc())
        hidden.pop('98_撮影中',None);return None
    bpy.app.timers.register(tick,first_interval=.25)
    log('予約完了。1回5組ずつ。進捗は98_撮影.log')
schedule98(float(globals().get('BLINK_STEP',2.5)),globals().get('ONLY',None),str(globals().get('MODEL_VERSION','98')),shoot98)

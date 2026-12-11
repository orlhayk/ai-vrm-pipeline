"""元の97と100の写しを同じ一時シーン・照明・正射影で撮影。保存せず復帰。"""
def shoot100(batch,out,version):
    import bpy, math, runpy, shutil, tempfile
    from pathlib import Path
    from mathutils import Vector
    root=Path('./work/mcp_workspace/92_astra_export')
    C=runpy.run_path(str(root/'100_common.py'))
    src=bpy.context.scene;win=bpy.context.window;old_layer=win.view_layer
    col=bpy.data.collections.get(version+'_VRM試験')
    if not col or col.get(version+'_所有')!='kouho6_export'+version+'_v1':raise ValueError(version+'_vrm_test.py を先に実行してください')
    names=runpy.run_path(str(root/'92_blend_read.py'))['PARTS']
    if not all(src.objects[f'目89_{s}_表情'].material_slots[0].material.get('97_段') for s in 'RL'):
        raise ValueError('撮影元が97のシーンと一致しません')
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
    matvals={i:m['pbrMetallicRoughness'].get('baseColorFactor',[1]*4)[3] for i,m in enumerate(doc['materials']) if m['alphaMode']=='MASK'}
    sockets={i:bpy.data.materials[doc['materials'][i]['name']].node_tree.nodes['100_表示係数'].inputs[1] for i in matvals}
    initial={i:sock.default_value for i,sock in sockets.items()}
    def pose(lane,raw):
        if lane=='97':
            for ob,k,_ in a:
                side='R' if ob.name.startswith(('目84_','目85_')) else 'L' if ob.name.startswith('目87L_') else ''
                controls97={'aa':'あ','ih':'い','ou':'う','ee':'え','oh':'お','smile':'にっこり'}
                val=sum(v for n,v in raw.items() if controls97.get(n)==k.name)
                if k.name=='まばたき':
                    val+=raw.get('blink',0)+(.3*raw.get('sad',0))+raw.get({'R':'blinkLeft','L':'blinkRight'}.get(side,''),0)
                for n,(eye,mouth,w,brow) in C['EMOTIONS'].items():
                    if k.name==brow or k.name=={'happy':'笑い目','angry':'じと目','surprised':'おどろき'}.get(eye):
                        val+=raw.get(n,0)
                    if k.name=={**controls97,'smile':'にっこり'}[mouth]:val+=raw.get(n,0)*w
                k.value=min(1,val)
        else:
            weights=C['effective'](raw,presets);alpha=matvals.copy()
            for _,k,_ in b:k.value=0.
            for name,t in weights.items():
                for bind in presets[name]['morphTargetBinds']:
                    ob=col.objects[doc['nodes'][bind['node']]['name']]
                    key=ob.data.shape_keys.key_blocks[bind['index']+1];key.value+=bind['weight']*t
                for bind in presets[name].get('materialColorBinds',[]):
                    i=bind['material'];alpha[i]+=t*(bind['targetValue'][3]-matvals[i])
            for i,sock in sockets.items():sock.default_value=max(0.,alpha[i])
        win.view_layer.update()

    out.mkdir(exist_ok=True)
    data=bpy.data.cameras.new('100_撮影専用')
    cam=bpy.data.objects.new('100_撮影専用',data)
    sc=None
    appended=set()
    try:
        # 97のドライバーとその参照先を保存版からローカルコピー。撮影中も元のキーは動かさない。
        before=set(bpy.data.user_map())
        try:
            # Blenderは開いているファイル自身をライブラリにできないため別パスにコピー。
            # 97の画像パスは保存版で全件確認済み（絶対パスまたはパック）。
            with tempfile.TemporaryDirectory(dir=out,prefix='100_原形_') as directory:
                library=Path(directory)/'100_参照.blend'
                shutil.copyfile(C['SOURCE'],library)
                with bpy.data.libraries.load(str(library),link=False) as (available,loaded):
                    loaded.objects=list(names)
                originals=list(loaded.objects)
        finally:
            appended=set(bpy.data.user_map()).difference(before)
        if any(ob not in appended or ob.data not in appended for ob in originals):
            raise RuntimeError('97撮影用の独立コピーを作れませんでした')
        if any(ob.data.shape_keys and ob.data.shape_keys not in appended for ob in originals):
            raise RuntimeError('97の形キーが独立していません')
        a=controls(originals)
        sc=src.copy()
        if sc.collection==src.collection:raise RuntimeError('元シーンのコレクション分離に失敗')
        sc.name='100_撮影中';win.scene=sc
        if sc.view_layers.get('ViewLayer'):win.view_layer=sc.view_layers['ViewLayer']
        win.view_layer['97_髪なし参照']=1.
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
        with tempfile.TemporaryDirectory(dir=out,prefix='100_撮影中_') as staging:
            stage=Path(staging)
            for lane in ('97',version):
                (stage/lane).mkdir()
                if lane=='97':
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
            for lane in ('97',version):
                (out/lane).mkdir(exist_ok=True)
                for p in (stage/lane).glob('*.png'):p.replace(out/lane/p.name)
    finally:
        for _,k,v in b:k.value=v
        for i,sock in sockets.items():sock.default_value=initial[i]
        win.scene=src;win.view_layer=old_layer
        if sc:bpy.data.scenes.remove(sc)
        if appended:bpy.data.batch_remove(ids=appended)
        bpy.data.objects.remove(cam,do_unlink=True);bpy.data.cameras.remove(data)
        win.view_layer.update()

def schedule100(only,shooter):
    version="100"
    import bpy,hashlib,runpy,time,traceback,os,subprocess
    from pathlib import Path
    root=Path('./work/mcp_workspace/92_astra_export')
    C=runpy.run_path(str(root/'100_common.py'))
    if bpy.context.window is None:raise RuntimeError('97を開いた後、別のexecで実行してください')
    if any(bpy.app.driver_namespace.get(k) for k in ('98_撮影中','99_撮影中','100_診断中')):raise RuntimeError('98撮影が進行中です')
    out=root/'100_shots_blender';out.mkdir(exist_ok=True)
    if '100_撮影中' in bpy.app.driver_namespace:
        print('100撮影は既に進行中です');return
    col=bpy.data.collections.get('100_VRM試験')
    if not col or col.get('100_VRM_SHA256')!=hashlib.sha256(C['VRM'].read_bytes()).hexdigest():
        raise ValueError('100_vrm_test.pyを先に実行してください')
    cases=[row for row in C['cases']() if not only or row[0] in only]
    if not cases:raise ValueError('対象の表情がありません')
    def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
    built=sha(root/'100_vrm_test.py')
    if col.get('100_組立台本')!=built:raise ValueError('100_vrm_test.pyを再実行してください')
    signature=sha(C['VRM'])+' '+hashlib.sha256((built+sha(root/'100_shots_blender.py')+sha(root/'100_98診断_blender.py')+sha(root/'98_試験.vrm')).encode()).hexdigest()
    manifest=out/'100_版.txt'
    # バージョンごとに写真を分け、更新後の97の絵と過去の写真の混在を防ぐ。
    base=out/(signature.split()[0][:12]+'_'+signature.split()[1][:8]);base.mkdir(exist_ok=True)
    manifest.write_text(base.name)
    def missing(row):
        return any(not (base/lane/f"{row[0]}_{ang}_{C['label'](row[1])}.png").is_file()
                   for lane in ('97',version) for ang in (0,45))
    pending=[row for row in cases if missing(row)]
    def log(s):
        print(s,flush=True)
        with (out/'100_撮影.log').open('a') as f:f.write(time.strftime('%H:%M:%S ')+s+'\n')
    def audit():
        env={k:v for k,v in os.environ.items() if k not in ('PYTHONHOME','PYTHONPATH')}
        stamp=root/'100_shots/100_版.txt'
        if not stamp.is_file() or stamp.read_text()!=sha(C['VRM']):
            for script in ('100_vrm_shots.py','100_98追跡.py'):
                log('現在版に合わせて基準更新 '+script)
                subprocess.run([str(C['PYTHON']),'-B',str(root/script)],cwd=root,env=env,timeout=300,check=True)
        result=subprocess.run([str(C['PYTHON']),'-B',str(root/'100_check.py')],cwd=root,env=env,
                              capture_output=True,text=True,timeout=150)
        if result.returncode:raise RuntimeError(result.stderr)
        return result.stdout.strip()
    diag=runpy.run_path(str(root/'100_98診断_blender.py'))
    controls=[(k,p) for k,p in [('happy',50),('angry',50),('angry',25)]
              if any(not (base/'98診断'/f'{k}_{p}_{v}_{a}.png').is_file() for v in diag['VARIANTS'] for a in (0,45))]
    if not pending and not controls:
        print('指定範囲は全枚完了',base,audit());return
    src=bpy.context.scene;window=bpy.context.window
    hidden=bpy.app.driver_namespace
    hidden['100_撮影中']=True
    def tick():
        try:
            if window.scene!=src:raise RuntimeError('実行元の97シーンが変わりました。撮影を中断')
            if controls:
                key,pct=controls.pop(0);log(f'98 GPU原因の切り分け {key} {pct}%')
                try:
                    with bpy.context.temp_override(window=window):diag['shoot'](key,pct,base/'98診断')
                except Exception:log('98診断失敗 '+traceback.format_exc())
                if controls or pending:return .2
            if not pending:
                log('画素検査が完了 '+audit());hidden.pop('100_撮影中',None);return None
            job=pending[:5];log(f'残り{len(pending)}組 / 次は {job[0][0]} {job[0][1]}%')
            with bpy.context.temp_override(window=window):shooter(job,base,version)
            del pending[:len(job)]
            if pending:return .2
            log('撮影完了 '+str(base))
            log('画素検査が完了 '+audit())
        except BaseException:
            log(traceback.format_exc())
        hidden.pop('100_撮影中',None);return None
    bpy.app.timers.register(tick,first_interval=.25)
    log('予約完了。1回5組ずつ。進捗は100_撮影.log')
schedule100(globals().get('ONLY100',None),shoot100)

"""司令役のMCPで exec(open(絶対パス).read())。元の97を開いた状態で実行。"""
def build101():
    import bpy, hashlib, os, runpy, subprocess, tempfile, time
    from pathlib import Path
    from array import array
    root=Path('./work/mcp_workspace/92_astra_export')
    cfg=runpy.run_path(str(root/'101_common.py'))
    trace=root/'101_MCP進行.log';start=time.monotonic()
    def log(message):
        line=f'{time.monotonic()-start:6.1f}秒 {message}'
        print(line,flush=True)
        with trace.open('a') as f:f.write(line+'\n')
    log('開始 '+time.strftime('%Y-%m-%d %H:%M:%S'))
    if bpy.context.window is None:raise RuntimeError('97を開いた操作が終わってから、別のMCP execで実行してください')
    original=Path(bpy.data.filepath)
    if not original.is_file() or hashlib.sha256(original.read_bytes()).hexdigest()!=cfg['SOURCE_SHA']:
        raise ValueError('kouho6_97.blend の指定の保存版を開いてください')
    if not hasattr(bpy.types.Armature,'vrm_addon_extension'):
        raise RuntimeError('VRM Add-on 4.10.5を有効にしてください')
    if bpy.app.driver_namespace.get('101_撮影中'):raise RuntimeError('101の撮影中です。101_撮影.logの完了を待ってください')
    source=bpy.context.scene
    if bpy.context.mode!='OBJECT':raise ValueError('オブジェクトモードで実行してください')
    if not all(source.objects[f'目89_{s}_表情'].material_slots[0].material.get('97_段') for s in 'LR'):
        raise ValueError('元の97のシーンで実行してください')
    marker='kouho6_export101_v1'
    groups=('objects','collections','scenes','meshes','shape_keys','armatures','materials','images')
    def owned():
        return [i for group in groups for i in getattr(bpy.data,group) if i.get('101_所有')==marker]
    def tag(i):
        i['101_所有']=marker
        return i
    def xyz(v):return (v[0],-v[2],v[1])
    win=bpy.context.window
    layer=win.view_layer
    if any(bpy.app.driver_namespace.get(k) for k in ('98_撮影中','99_撮影中','100_撮影中','100_診断中','101_診断中')):raise RuntimeError('98の撮影が進行中です')
    env={k:v for k,v in os.environ.items() if k not in ('PYTHONPATH','PYTHONHOME')}
    # シーンの評価処理を呼ぶ標準エクスポータを通さず、同じ候補バイト列からBlender写しを生成。
    with tempfile.TemporaryDirectory(prefix='101_組立_',dir=root) as tmp:
        stage=Path(tmp)
        log('既存VRMと参照素材の照合')
        signature=cfg['inputs_digest']()
        def ensure_model(path,variant):
            doc,raw=cfg['read'](path) if path.is_file() else ({},None)
            extra=doc.get('asset',{}).get('extras',{})
            if extra.get('buildInputsSHA256')==signature and extra.get('variant101')==variant:
                return path,doc,raw
            candidate=stage/path.name
            args=[str(cfg['PYTHON']),'-B','-u',str(root/'101_build.py'),str(candidate)]
            if variant=='切抜':args.append('--cut')
            log('再構築 '+path.name)
            with (root/'101_組立.log').open('a') as out:
                with subprocess.Popen(args,env=env,cwd=root,stdout=out,stderr=subprocess.STDOUT) as proc:
                    end=time.monotonic()+130
                    while proc.poll() is None:
                        if time.monotonic()>end:
                            proc.kill();proc.wait();raise TimeoutError('組立130秒。101_組立.log参照')
                        try:proc.wait(timeout=5)
                        except subprocess.TimeoutExpired:log('外部組立を待機中 '+variant)
                    if proc.returncode:raise RuntimeError('組立失敗。101_組立.log参照')
            doc,raw=cfg['read'](candidate)
            if doc['asset']['extras']['buildInputsSHA256']!=signature:raise RuntimeError('組立中に入力変更')
            return candidate,doc,raw
        alt=root/'101_切抜候補.vrm'
        alternative,alt_doc,alt_raw=ensure_model(alt,'切抜')
        del alt_doc,alt_raw
        candidate,doc,raw=ensure_model(cfg['VRM'],'折畳')
        log('VRM読込済み。97の頂点を照合')
        read=lambda i:cfg['access'](doc,raw,i)
        # ディスク版と実行中の主要な形の座標を照合。異なる未保存の顔から黙って出力しない。
        signature=doc['asset']['extras']['sourceKeySHA256']
        for name,expected in signature.items():
            ob=source.objects[name];keys=ob.data.shape_keys
            h=hashlib.sha256()
            blocks=[(k.name,k.data) for k in keys.key_blocks] if keys else [('position',ob.data.vertices)]
            for label,points in blocks:
                a=array('f',[0])* (3*len(points));points.foreach_get('co',a)
                h.update(label.encode());h.update(a.tobytes())
            if h.hexdigest()!=expected:raise ValueError('保存版と形状が異なります: '+name)
        names=[n['name'] for n in doc['nodes'] if 'mesh' in n]
        for group,nns in [('scenes',['101_確認シーン']),('collections',['101_VRM試験']),('objects',names+['101_試験骨']),
                          ('meshes',names),('armatures',['101_試験骨']),('materials',[m['name'] for m in doc['materials']])]:
            for name in nns:
                item=getattr(bpy.data,group).get(name)
                if item and item.get('101_所有')!=marker:raise ValueError('同名の別データ: '+name)
        stale=owned()
        if stale:bpy.data.batch_remove(ids=stale)
        try:
            sc=tag(bpy.data.scenes.new('101_確認シーン'));win.scene=sc
            col=tag(bpy.data.collections.new('101_VRM試験'));sc.collection.children.link(col)
            col['101_VRM_SHA256']=hashlib.sha256(candidate.read_bytes()).hexdigest()
            col['101_組立台本']=hashlib.sha256((root/'101_vrm_test.py').read_bytes()).hexdigest()
            arm=tag(bpy.data.armatures.new('101_試験骨'));rig=tag(bpy.data.objects.new('101_試験骨',arm))
            col.objects.link(rig);rig.select_set(True);win.view_layer.objects.active=rig
            log('骨の編集モードへ')
            bpy.ops.object.mode_set(mode='EDIT')
            try:
                for name,(parent,p) in cfg['BONES'].items():
                    bone=arm.edit_bones.new('101_'+name);bone.head=xyz(p)
                    children=[v[1] for v in cfg['BONES'].values() if v[0]==name]
                    if children:tail=xyz(children[0])
                    elif name.endswith('Hand'):tail=xyz((p[0]+(.08 if p[0]>0 else -.08),p[1],p[2]))
                    elif name.endswith('Foot'):tail=xyz((p[0],p[1],p[2]+.09))
                    else:tail=xyz((p[0],p[1]+.22,p[2]))
                    bone.tail=tail
                    if parent:bone.parent=arm.edit_bones['101_'+parent]
            finally:bpy.ops.object.mode_set(mode='OBJECT')
            ext=arm.vrm_addon_extension;ext.spec_version='1.0'
            vrm=ext.vrm1;vrm.meta.vrm_name='候補6 配信試験101';vrm.meta.version='101'
            vrm.meta.authors.add().value='候補6 制作チーム'
            for human,slot in vrm.humanoid.human_bones.human_bone_name_to_human_bone().items():
                if human.value in cfg['BONES']:
                    slot.node.bone_name='101_'+human.value
                    if slot.node.bone_name!='101_'+human.value:raise ValueError(human.value)
            log('骨15本。材質と内蔵画像を構築')
            mats=[]
            for index,desc in enumerate(doc['materials']):
                if index%101==0:log(f'材質 {index}/{len(doc["materials"])}')
                m=tag(bpy.data.materials.new(desc['name']));m.use_nodes=True
                t=m.node_tree;t.nodes.clear()
                surf=t.nodes.new('ShaderNodeOutputMaterial');em=t.nodes.new('ShaderNodeEmission')
                tex=t.nodes.new('ShaderNodeTexImage')
                tx=desc['pbrMetallicRoughness']['baseColorTexture']['index']
                im=doc['images'][doc['textures'][tx]['source']]
                fn=stage/f'101_image_{index:02}.png';fn.write_bytes(cfg['view'](doc,raw,im['bufferView']))
                pic=tag(bpy.data.images.load(str(fn),check_existing=False));pic.pack()
                pic.alpha_mode='STRAIGHT';tex.image=pic;tex.extension='EXTEND'
                t.links.new(tex.outputs['Color'],em.inputs[0]);shader=em.outputs[0]
                mode=desc.get('alphaMode','OPAQUE')
                if mode!='OPAQUE':
                    alpha=tex.outputs['Alpha']
                    if mode=='MASK':
                        gate=t.nodes.new('ShaderNodeMath');gate.name='101_表示係数';gate.operation='MULTIPLY'
                        gate.inputs[1].default_value=desc['pbrMetallicRoughness'].get('baseColorFactor',[1]*4)[3]
                        t.links.new(alpha,gate.inputs[0]);alpha=gate.outputs[0]
                    if mode=='MASK':
                        cut=t.nodes.new('ShaderNodeMath');cut.operation='GREATER_THAN';cut.inputs[1].default_value=desc['alphaCutoff']
                        t.links.new(alpha,cut.inputs[0]);alpha=cut.outputs[0]
                    mix=t.nodes.new('ShaderNodeMixShader');t.links.new(alpha,mix.inputs[0])
                    t.links.new(t.nodes.new('ShaderNodeBsdfTransparent').outputs[0],mix.inputs[1])
                    t.links.new(shader,mix.inputs[2]);shader=mix.outputs[0]
                t.links.new(shader,surf.inputs['Surface']);mats.append(m)
            nodes={}
            for ni,nd in enumerate(doc['nodes']):
                if 'mesh' not in nd:continue
                if len(nodes)%10==0:log(f'メッシュ {len(nodes)+1} / {len(names)}')
                md=doc['meshes'][nd['mesh']];p,=md['primitives']
                pts=[xyz(v) for v in read(p['attributes']['POSITION'])]
                ids=[v[0] for v in read(p['indices'])]
                mesh=tag(bpy.data.meshes.new(nd['name']))
                mesh.from_pydata(pts,[],list(zip(ids[::3],ids[1::3],ids[2::3])));mesh.update()
                obj=tag(bpy.data.objects.new(nd['name'],mesh));col.objects.link(obj);nodes[ni]=obj
                uv=mesh.uv_layers.new(name='101_UV');coords=read(p['attributes']['TEXCOORD_0'])
                uv.data.foreach_set('uv',array('f',(v for lp in mesh.loops for v in (coords[lp.vertex_index][0],1-coords[lp.vertex_index][1]))))
                mesh.materials.append(mats[p['material']])
                if p.get('targets'):
                    obj.shape_key_add(name='Basis',from_mix=False);tag(mesh.shape_keys)
                    mesh.shape_keys.name=nd['name']+'_形'
                    for key,target in zip(md['extras']['targetNames'],p['targets']):
                        kb=obj.shape_key_add(name=key,from_mix=False);delta=read(target['POSITION'])
                        kb.data.foreach_set('co',array('f',(a+b for pt,d in zip(pts,delta) for a,b in zip(pt,xyz(d)))))
                        kb.slider_max=10;kb.value=0
                obj.parent=rig
                vg=obj.vertex_groups.new(name='101_head');vg.add(list(range(len(pts))),1,'REPLACE')
                mod=obj.modifiers.new('101_頭への固定','ARMATURE');mod.object=rig
            groups101=doc['extensions']['VRMC_vrm']['expressions']
            presets={**groups101['preset'],**groups101['custom']}
            # Add-on 4.10.5 の index 更新は全表情を毎回再計算する。新規の骨だけをまとめる。
            base=next(c for c in type(vrm.expressions.preset.happy).__mro__ if 'apply_previews' in vars(c))
            descriptor=vars(base)['apply_previews'];original_apply=base.apply_previews
            skips=[0]
            def deferred(cls,context,data):
                if data==arm:
                    skips[0]+=1
                    return
                return original_apply(context,data)
            base.apply_previews=classmethod(deferred)
            try:
                for number,(key,desc) in enumerate(presets.items()):
                    if key in groups101['custom']:
                        pg=vrm.expressions.custom.add();pg['custom_name']=key;pg.name=key
                        if pg.custom_name!=key:raise ValueError(key)
                    else:pg=getattr(vrm.expressions.preset,{'blinkLeft':'blink_left','blinkRight':'blink_right'}.get(key,key))
                    if number%50==0:log(f'表情 {number}/{len(presets)}')
                    pg.is_binary=desc['isBinary']
                    pg.override_blink=desc.get('overrideBlink','none');pg.override_mouth=desc.get('overrideMouth','none')
                    for entry in desc.get('materialColorBinds',[]):
                        cb=pg.material_color_binds.add();cb.material=mats[entry['material']]
                        cb.target_value=entry['targetValue']
                        if cb.type!='color' or cb.material!=mats[entry['material']]:raise ValueError(key+' 材質割当')
                    for item in desc['morphTargetBinds']:
                        obj=nodes[item['node']]
                        bind=pg.morph_target_binds.add();bind.node.mesh_object_name=obj.name
                        bind.index=obj.data.shape_keys.key_blocks[item['index']+1].name
                        if item['weight']!=1:bind.weight=item['weight']
                        if bind.node.mesh_object_name!=obj.name or bind.index!=obj.data.shape_keys.key_blocks[item['index']+1].name or abs(bind.weight-item['weight'])>1e-6:raise ValueError(obj.name)
            finally:
                base.apply_previews=descriptor
            original_apply(bpy.context,arm)
            log(f'一括プレビュー1回、重複計算 {skips[0]}回を省略')
            if alternative!=alt:alternative.replace(alt)
            if candidate!=cfg['VRM']:candidate.replace(cfg['VRM'])
            log('確認シーンと表情登録完了')
        except BaseException:
            win.scene=source;win.view_layer=layer
            partial=owned()
            if partial:bpy.data.batch_remove(ids=partial)
            raise
        finally:
            win.scene=source;win.view_layer=layer
    print('101_VRM試験 / 101_確認シーン',cfg['VRM'])
def queue101(builder):
    import bpy,traceback,time
    from pathlib import Path
    root=Path('./work/mcp_workspace/92_astra_export')
    win=bpy.context.window
    if not win:raise RuntimeError('97を開く操作とは別のexecで実行してください')
    original=win.scene;ns=bpy.app.driver_namespace
    if ns.get('101_組立中'):print('101は構築中です。101_MCP進行.log参照');return
    if ns.get('101_撮影中'):raise RuntimeError('101は撮影中です')
    def construct():
        try:
            if win.scene!=original:raise RuntimeError('予約時のシーンが変わりました')
            with bpy.context.temp_override(window=win):builder()
        except BaseException:
            traceback.print_exc()
            with (root/'101_MCP進行.log').open('a') as out:traceback.print_exc(file=out)
        finally:ns.pop('101_組立中',None)
        return None
    ns['101_組立中']=True
    with (root/'101_MCP進行.log').open('a') as f:f.write(time.strftime('%H:%M:%S 101構築を予約\n'))
    bpy.app.timers.register(construct,first_interval=.25)
    print('101構築を予約しました。101_MCP進行.log の完了を確認してください',flush=True)
queue101(build101)

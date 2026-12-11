"""司令役のMCPで exec(open(絶対パス).read())。元の97を開いた状態で実行。"""
def build100():
    import bpy, hashlib, os, runpy, subprocess, tempfile, time
    from pathlib import Path
    from array import array
    root=Path('./work/mcp_workspace/92_astra_export')
    cfg=runpy.run_path(str(root/'100_common.py'))
    trace=root/'100_MCP進行.log';start=time.monotonic()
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
    if bpy.app.driver_namespace.get('100_撮影中'):raise RuntimeError('100の撮影中です。100_撮影.logの完了を待ってください')
    source=bpy.context.scene
    if bpy.context.mode!='OBJECT':raise ValueError('オブジェクトモードで実行してください')
    if not all(source.objects[f'目89_{s}_表情'].material_slots[0].material.get('97_段') for s in 'LR'):
        raise ValueError('元の97のシーンで実行してください')
    marker='kouho6_export100_v1'
    groups=('objects','collections','scenes','meshes','shape_keys','armatures','materials','images')
    def owned():
        return [i for group in groups for i in getattr(bpy.data,group) if i.get('100_所有')==marker]
    def tag(i):
        i['100_所有']=marker
        return i
    def xyz(v):return (v[0],-v[2],v[1])
    win=bpy.context.window
    layer=win.view_layer
    if any(bpy.app.driver_namespace.get(k) for k in ('98_撮影中','99_撮影中','100_診断中')):raise RuntimeError('98の撮影が進行中です')
    env={k:v for k,v in os.environ.items() if k not in ('PYTHONPATH','PYTHONHOME')}
    # シーンの評価処理を呼ぶ標準エクスポータを通さず、同じ候補バイト列からBlender写しを生成。
    with tempfile.TemporaryDirectory(prefix='100_組立_',dir=root) as tmp:
        stage=Path(tmp)
        log('既存VRMと参照素材の照合')
        candidate=cfg['VRM']
        doc,raw=cfg['read'](candidate) if candidate.exists() else ({},None)
        if doc.get('asset',{}).get('extras',{}).get('buildInputsSHA256')!=cfg['inputs_digest']():
            candidate=stage/'100_試験.vrm'
            log('素材更新を検出、外部組立を開始')
            with (root/'100_組立.log').open('w') as out:
                with subprocess.Popen([str(cfg['PYTHON']),'-B','-u',str(root/'100_build.py'),str(candidate)],
                                      env=env,cwd=root,stdout=out,stderr=subprocess.STDOUT) as proc:
                    end=time.monotonic()+130
                    while proc.poll() is None:
                        if time.monotonic()>end:
                            proc.kill();proc.wait();raise TimeoutError('外部組立130秒。100_組立.logを確認')
                        try:proc.wait(timeout=5)
                        except subprocess.TimeoutExpired:log('外部組立を待機中')
                    if proc.returncode:raise RuntimeError((root/'100_組立.log').read_text())
            doc,raw=cfg['read'](candidate)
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
        for group,nns in [('scenes',['100_確認シーン']),('collections',['100_VRM試験']),('objects',names+['100_試験骨']),
                          ('meshes',names),('armatures',['100_試験骨']),('materials',[m['name'] for m in doc['materials']])]:
            for name in nns:
                item=getattr(bpy.data,group).get(name)
                if item and item.get('100_所有')!=marker:raise ValueError('同名の別データ: '+name)
        stale=owned()
        if stale:bpy.data.batch_remove(ids=stale)
        try:
            sc=tag(bpy.data.scenes.new('100_確認シーン'));win.scene=sc
            col=tag(bpy.data.collections.new('100_VRM試験'));sc.collection.children.link(col)
            col['100_VRM_SHA256']=hashlib.sha256(candidate.read_bytes()).hexdigest()
            col['100_組立台本']=hashlib.sha256((root/'100_vrm_test.py').read_bytes()).hexdigest()
            arm=tag(bpy.data.armatures.new('100_試験骨'));rig=tag(bpy.data.objects.new('100_試験骨',arm))
            col.objects.link(rig);rig.select_set(True);win.view_layer.objects.active=rig
            log('骨の編集モードへ')
            bpy.ops.object.mode_set(mode='EDIT')
            try:
                for name,(parent,p) in cfg['BONES'].items():
                    bone=arm.edit_bones.new('100_'+name);bone.head=xyz(p)
                    children=[v[1] for v in cfg['BONES'].values() if v[0]==name]
                    if children:tail=xyz(children[0])
                    elif name.endswith('Hand'):tail=xyz((p[0]+(.08 if p[0]>0 else -.08),p[1],p[2]))
                    elif name.endswith('Foot'):tail=xyz((p[0],p[1],p[2]+.09))
                    else:tail=xyz((p[0],p[1]+.22,p[2]))
                    bone.tail=tail
                    if parent:bone.parent=arm.edit_bones['100_'+parent]
            finally:bpy.ops.object.mode_set(mode='OBJECT')
            ext=arm.vrm_addon_extension;ext.spec_version='1.0'
            vrm=ext.vrm1;vrm.meta.vrm_name='候補6 配信試験100';vrm.meta.version='100'
            vrm.meta.authors.add().value='候補6 制作チーム'
            for human,slot in vrm.humanoid.human_bones.human_bone_name_to_human_bone().items():
                if human.value in cfg['BONES']:
                    slot.node.bone_name='100_'+human.value
                    if slot.node.bone_name!='100_'+human.value:raise ValueError(human.value)
            log('骨15本。材質と内蔵画像を構築')
            mats=[]
            for index,desc in enumerate(doc['materials']):
                if index%100==0:log(f'材質 {index}/{len(doc["materials"])}')
                m=tag(bpy.data.materials.new(desc['name']));m.use_nodes=True
                t=m.node_tree;t.nodes.clear()
                surf=t.nodes.new('ShaderNodeOutputMaterial');em=t.nodes.new('ShaderNodeEmission')
                tex=t.nodes.new('ShaderNodeTexImage')
                tx=desc['pbrMetallicRoughness']['baseColorTexture']['index']
                im=doc['images'][doc['textures'][tx]['source']]
                fn=stage/f'100_image_{index:02}.png';fn.write_bytes(cfg['view'](doc,raw,im['bufferView']))
                pic=tag(bpy.data.images.load(str(fn),check_existing=False));pic.pack()
                pic.alpha_mode='STRAIGHT';tex.image=pic;tex.extension='EXTEND'
                t.links.new(tex.outputs['Color'],em.inputs[0]);shader=em.outputs[0]
                mode=desc.get('alphaMode','OPAQUE')
                if mode!='OPAQUE':
                    alpha=tex.outputs['Alpha']
                    if mode=='MASK':
                        gate=t.nodes.new('ShaderNodeMath');gate.name='100_表示係数';gate.operation='MULTIPLY'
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
                uv=mesh.uv_layers.new(name='100_UV');coords=read(p['attributes']['TEXCOORD_0'])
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
                vg=obj.vertex_groups.new(name='100_head');vg.add(list(range(len(pts))),1,'REPLACE')
                mod=obj.modifiers.new('100_頭への固定','ARMATURE');mod.object=rig
            groups100=doc['extensions']['VRMC_vrm']['expressions']
            presets={**groups100['preset'],**groups100['custom']}
            for key,desc in presets.items():
                if key in groups100['custom']:
                    pg=vrm.expressions.custom.add();pg.custom_name=key
                else:pg=getattr(vrm.expressions.preset,{'blinkLeft':'blink_left','blinkRight':'blink_right'}.get(key,key))
                log('表情 '+key)
                pg.is_binary=desc['isBinary']
                pg.override_blink=desc.get('overrideBlink','none');pg.override_mouth=desc.get('overrideMouth','none')
                for entry in desc.get('materialColorBinds',[]):
                    cb=pg.material_color_binds.add();cb.material=mats[entry['material']]
                    cb.target_value=entry['targetValue']
                    if cb.type!='color' or cb.material!=mats[entry['material']]:raise ValueError(key+' 材質割当')
                for item in desc['morphTargetBinds']:
                    obj=nodes[item['node']]
                    bind=pg.morph_target_binds.add();bind.node.mesh_object_name=obj.name
                    bind.index=obj.data.shape_keys.key_blocks[item['index']+1].name;bind.weight=item['weight']
                    if bind.node.mesh_object_name!=obj.name:raise ValueError(obj.name)
            if candidate!=cfg['VRM']:candidate.replace(cfg['VRM'])
            log('確認シーンと表情登録完了')
        except BaseException:
            win.scene=source;win.view_layer=layer
            partial=owned()
            if partial:bpy.data.batch_remove(ids=partial)
            raise
        finally:
            win.scene=source;win.view_layer=layer
    print('100_VRM試験 / 100_確認シーン',cfg['VRM'])
try:
    build100()
except BaseException:
    import traceback
    traceback.print_exc()
    from pathlib import Path
    with (Path('./work/mcp_workspace/92_astra_export')/'100_MCP進行.log').open('a') as out:traceback.print_exc(file=out)
    raise

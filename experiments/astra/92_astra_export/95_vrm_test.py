"""司令役のMCPで exec(open(絶対パス).read())。元の94を開いた状態で実行。"""
def build95():
    import bpy, hashlib, os, runpy, subprocess, tempfile
    from pathlib import Path
    from array import array
    root=Path('./work/mcp_workspace/92_astra_export')
    cfg=runpy.run_path(str(root/'95_common.py'))
    original=Path(bpy.data.filepath)
    if not original.is_file() or hashlib.sha256(original.read_bytes()).hexdigest()!=cfg['SOURCE_SHA']:
        raise ValueError('kouho6_94.blend の指定の保存版を開いてください')
    if not hasattr(bpy.types.Armature,'vrm_addon_extension'):
        raise RuntimeError('VRM Add-on 4.10.5を有効にしてください')
    source=bpy.context.scene
    if bpy.context.mode!='OBJECT':raise ValueError('オブジェクトモードで実行してください')
    if not all(source.objects[f'目89_{s}_表情'].material_slots[0].material.get('94_版')=='94.1' for s in 'LR'):
        raise ValueError('元の94のシーンで実行してください')
    marker='kouho6_export95_v1'
    groups=('objects','collections','scenes','meshes','shape_keys','armatures','materials','images')
    def owned():
        return [i for group in groups for i in getattr(bpy.data,group) if i.get('95_所有')==marker]
    def tag(i):
        i['95_所有']=marker
        return i
    def xyz(v):return (v[0],-v[2],v[1])
    win=bpy.context.window
    layer=win.view_layer
    env={k:v for k,v in os.environ.items() if k not in ('PYTHONPATH','PYTHONHOME')}
    # シーンの評価処理を呼ぶ標準エクスポータを通さず、同じ候補バイト列からBlender写しを生成。
    with tempfile.TemporaryDirectory(prefix='95_組立_',dir=root) as tmp:
        stage=Path(tmp)
        candidate=stage/'95_試験.vrm'
        proc=subprocess.run([str(cfg['PYTHON']),'-B',str(root/'95_build.py'),str(candidate)],env=env,
                            capture_output=True,text=True,cwd=root,timeout=180)
        if proc.returncode:raise RuntimeError(proc.stderr+'\n'+proc.stdout)
        doc,raw=cfg['read'](candidate)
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
        for group,nns in [('scenes',['95_確認シーン']),('collections',['95_VRM試験']),('objects',names+['95_試験骨']),
                          ('meshes',names),('armatures',['95_試験骨']),('materials',[m['name'] for m in doc['materials']])]:
            for name in nns:
                item=getattr(bpy.data,group).get(name)
                if item and item.get('95_所有')!=marker:raise ValueError('同名の別データ: '+name)
        stale=owned()
        if stale:bpy.data.batch_remove(ids=stale)
        try:
            sc=tag(bpy.data.scenes.new('95_確認シーン'));win.scene=sc
            col=tag(bpy.data.collections.new('95_VRM試験'));sc.collection.children.link(col)
            arm=tag(bpy.data.armatures.new('95_試験骨'));rig=tag(bpy.data.objects.new('95_試験骨',arm))
            col.objects.link(rig);rig.select_set(True);win.view_layer.objects.active=rig
            bpy.ops.object.mode_set(mode='EDIT')
            try:
                for name,(parent,p) in cfg['BONES'].items():
                    bone=arm.edit_bones.new('95_'+name);bone.head=xyz(p)
                    children=[v[1] for v in cfg['BONES'].values() if v[0]==name]
                    if children:tail=xyz(children[0])
                    elif name.endswith('Hand'):tail=xyz((p[0]+(.08 if p[0]>0 else -.08),p[1],p[2]))
                    elif name.endswith('Foot'):tail=xyz((p[0],p[1],p[2]+.09))
                    else:tail=xyz((p[0],p[1]+.22,p[2]))
                    bone.tail=tail
                    if parent:bone.parent=arm.edit_bones['95_'+parent]
            finally:bpy.ops.object.mode_set(mode='OBJECT')
            ext=arm.vrm_addon_extension;ext.spec_version='1.0'
            vrm=ext.vrm1;vrm.meta.vrm_name='候補6 配信試験95';vrm.meta.version='95'
            vrm.meta.authors.add().value='候補6 制作チーム'
            for human,slot in vrm.humanoid.human_bones.human_bone_name_to_human_bone().items():
                if human.value in cfg['BONES']:
                    slot.node.bone_name='95_'+human.value
                    if slot.node.bone_name!='95_'+human.value:raise ValueError(human.value)
            mats=[]
            for index,desc in enumerate(doc['materials']):
                m=tag(bpy.data.materials.new(desc['name']));m.use_nodes=True
                t=m.node_tree;t.nodes.clear()
                surf=t.nodes.new('ShaderNodeOutputMaterial');em=t.nodes.new('ShaderNodeEmission')
                tex=t.nodes.new('ShaderNodeTexImage')
                tx=desc['pbrMetallicRoughness']['baseColorTexture']['index']
                im=doc['images'][doc['textures'][tx]['source']]
                fn=stage/f'95_image_{index:02}.png';fn.write_bytes(cfg['view'](doc,raw,im['bufferView']))
                pic=tag(bpy.data.images.load(str(fn),check_existing=False));pic.pack()
                pic.alpha_mode='STRAIGHT';tex.image=pic;tex.extension='EXTEND'
                t.links.new(tex.outputs['Color'],em.inputs[0]);shader=em.outputs[0]
                mode=desc.get('alphaMode','OPAQUE')
                if mode!='OPAQUE':
                    alpha=tex.outputs['Alpha']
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
                md=doc['meshes'][nd['mesh']];p,=md['primitives']
                pts=[xyz(v) for v in read(p['attributes']['POSITION'])]
                ids=[v[0] for v in read(p['indices'])]
                mesh=tag(bpy.data.meshes.new(nd['name']))
                mesh.from_pydata(pts,[],list(zip(ids[::3],ids[1::3],ids[2::3])));mesh.update()
                obj=tag(bpy.data.objects.new(nd['name'],mesh));col.objects.link(obj);nodes[ni]=obj
                uv=mesh.uv_layers.new(name='95_UV');coords=read(p['attributes']['TEXCOORD_0'])
                uv.data.foreach_set('uv',array('f',(v for lp in mesh.loops for v in (coords[lp.vertex_index][0],1-coords[lp.vertex_index][1]))))
                mesh.materials.append(mats[p['material']])
                if p.get('targets'):
                    obj.shape_key_add(name='Basis',from_mix=False);tag(mesh.shape_keys)
                    mesh.shape_keys.name=nd['name']+'_形'
                    for key,target in zip(md['extras']['targetNames'],p['targets']):
                        kb=obj.shape_key_add(name=key,from_mix=False);delta=read(target['POSITION'])
                        kb.data.foreach_set('co',array('f',(a+b for pt,d in zip(pts,delta) for a,b in zip(pt,xyz(d)))))
                        kb.value=0
                obj.parent=rig
                vg=obj.vertex_groups.new(name='95_head');vg.add(list(range(len(pts))),1,'REPLACE')
                mod=obj.modifiers.new('95_頭への固定','ARMATURE');mod.object=rig
            presets=doc['extensions']['VRMC_vrm']['expressions']['preset']
            for key,desc in presets.items():
                pg=getattr(vrm.expressions.preset,{'blinkLeft':'blink_left','blinkRight':'blink_right'}.get(key,key))
                pg.is_binary=desc['isBinary']
                for item in desc['morphTargetBinds']:
                    obj=nodes[item['node']]
                    bind=pg.morph_target_binds.add();bind.node.mesh_object_name=obj.name
                    bind.index=obj.data.shape_keys.key_blocks[item['index']+1].name;bind.weight=item['weight']
                    if bind.node.mesh_object_name!=obj.name:raise ValueError(obj.name)
            candidate.replace(cfg['VRM'])
        except BaseException:
            win.scene=source;win.view_layer=layer
            partial=owned()
            if partial:bpy.data.batch_remove(ids=partial)
            raise
        finally:
            win.scene=source;win.view_layer=layer
    print('95_VRM試験 / 95_確認シーン',cfg['VRM'])
try:
    build95()
except BaseException:
    import traceback
    traceback.print_exc()
    raise

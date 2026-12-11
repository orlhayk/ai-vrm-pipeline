"""同じカメラ・EEVEE設定のコピーで98を一因子ずつ撮る。100の予約撮影から呼ぶ。"""
from pathlib import Path
import hashlib,runpy,math,tempfile
ROOT=Path('./work/mcp_workspace/92_astra_export')
VARIANTS=('all','no_cap','no_cards','no_future','no_past','drop_stage','stage_only','winner_only','drop_winner','flat_color','narrow_clip','nearest','card_ids')
def id_palette(index):
    # 11×8×7 distinct nonblack RGB values, permuted to separate adjacent cards.
    n=(index*197)%(11*8*7)
    return (20+21*(n%11),24+29*((n//11)%8),24+33*(n//88))
def write_rgb(path,rows):
    import struct,zlib
    def chunk(kind,data):
        return struct.pack('>I',len(data))+kind+data+struct.pack('>I',zlib.crc32(kind+data)&0xffffffff)
    w,h=len(rows[0]),len(rows)
    pixels=b''.join(b'\x00'+bytes(v for rgb in row for v in rgb) for row in rows)
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))+chunk(b'IDAT',zlib.compress(pixels))+chunk(b'IEND',b''))
def shoot(key,pct,out):
    import bpy
    from mathutils import Vector
    from array import array
    C=runpy.run_path(str(ROOT/'100_common.py'));d,raw=C['read'](ROOT/'98_試験.vrm')
    out.mkdir(exist_ok=True)
    def fname(v,a):return out/f'{key}_{pct}_{v}_{a}.png'
    if all(fname(v,a).exists() for v in VARIANTS for a in (0,45)):return
    src=bpy.context.scene;win=bpy.context.window;prior=win.view_layer
    if not src.objects.get('目89_R_表情'):raise ValueError('元97のシーンで実行してください')
    before=set(bpy.data.user_map());sc=None
    read=lambda i:C['access'](d,raw,i)
    prop=d['extensions']['VRMC_vrm']['expressions']['preset'][key];w=pct/100
    coeff={(b['node'],b['index']):b['weight']*w for b in prop['morphTargetBinds']}
    mfac={b['material']:b['targetValue'][3] for b in prop.get('materialColorBinds',[])}
    target=20 if pct==50 else 10;winner=5 if key=='happy' else 1
    try:
        sc=src.copy();sc.name='100_98診断中';win.scene=sc
        if sc.view_layers.get('ViewLayer'):win.view_layer=sc.view_layers['ViewLayer']
        win.view_layer['97_髪なし参照']=1.
        for c in list(sc.collection.children):sc.collection.children.unlink(c)
        for ob in list(sc.collection.objects):sc.collection.objects.unlink(ob)
        for ob in src.objects:
            if ob.type=='LIGHT':sc.collection.objects.link(ob)
        for layer in sc.view_layers:layer.use=layer==win.view_layer
        win.view_layer.material_override=None
        camdata=bpy.data.cameras.new('100_98診断');cam=bpy.data.objects.new('100_98診断',camdata)
        sc.collection.objects.link(cam);sc.camera=cam;camdata.type='ORTHO';camdata.ortho_scale=.30
        r=sc.render;r.resolution_x=r.resolution_y=440;r.resolution_percentage=100;r.pixel_aspect_x=r.pixel_aspect_y=1
        r.use_border=r.use_multiview=r.use_compositing=r.use_sequencer=r.film_transparent=r.use_stamp=False
        r.image_settings.file_format='PNG';r.use_file_extension=True
        geoms=[];switches=[];legend=[]
        import json
        metrics=json.loads((ROOT/'98_段の実測.json').read_text())
        def color_texture(tree,folder,title,rows):
            fp=Path(folder)/('100_ID_'+title+'.png');write_rgb(fp,rows)
            tx=tree.nodes.new('ShaderNodeTexImage');tx.image=bpy.data.images.load(str(fp),check_existing=False);tx.interpolation='Closest';tx.extension='EXTEND'
            return tx
        with tempfile.TemporaryDirectory(dir=out,prefix='100_一時_') as folder:
            for ni,n in enumerate(d['nodes']):
                name=n['name'];isstack='口の束_' in name
                if not isstack and name not in ('98_頭','98_口の肌'):continue
                stage=int(name.rsplit('_',1)[-1]) if isstack else -1
                md=d['meshes'][n['mesh']];p,=md['primitives'];mi=p['material'];mdesc=d['materials'][mi];pbr=mdesc['pbrMetallicRoughness']
                ti=d['textures'][pbr['baseColorTexture']['index']]['source']
                file=Path(folder)/f'100_{mi}.png';file.write_bytes(C['view'](d,raw,d['images'][ti]['bufferView']))
                mat=bpy.data.materials.new('100_検材_'+name);mat.use_nodes=True
                tree=mat.node_tree;tree.nodes.clear();new=tree.nodes.new;link=tree.links.new
                surface=new('ShaderNodeOutputMaterial');tex=new('ShaderNodeTexImage')
                pic=bpy.data.images.load(str(file),check_existing=False);pic.alpha_mode='STRAIGHT';tex.image=pic;tex.extension='EXTEND'
                em=new('ShaderNodeEmission');link(tex.outputs['Color'],em.inputs[0]);shader=em.outputs[0]
                count=sum(abs(sum(q)-metrics['percent'][stage]/100)<1e-5 for q in metrics['directions']) if isstack else 1
                cols=min(8,count);start=len(legend);legend.extend(f'{name}/{tile}' for tile in range(count))
                rows=[[id_palette(start+min(r*cols+c,count-1)) for c in range(cols)] for r in range((count+cols-1)//cols)]
                idtex=color_texture(tree,folder,str(mi),rows)
                switches.append((tree,em,tex,idtex,isstack))
                mode=mdesc['alphaMode'];base=pbr.get('baseColorFactor',[1]*4)[3]
                factor=base+(mfac.get(mi,base)-base)*w
                if mode!='OPAQUE':
                    alpha=tex.outputs['Alpha']
                    if mode=='MASK':
                        gate=new('ShaderNodeMath');gate.operation='MULTIPLY';gate.inputs[1].default_value=factor;link(alpha,gate.inputs[0])
                        cut=new('ShaderNodeMath');cut.operation='GREATER_THAN';cut.inputs[1].default_value=mdesc['alphaCutoff']
                        link(gate.outputs[0],cut.inputs[0]);alpha=cut.outputs[0]
                    mix=new('ShaderNodeMixShader');link(alpha,mix.inputs[0]);link(new('ShaderNodeBsdfTransparent').outputs[0],mix.inputs[1]);link(shader,mix.inputs[2]);shader=mix.outputs[0]
                link(shader,surface.inputs['Surface'])
                xyz=lambda pt:(pt[0],-pt[2],pt[1])
                pts=[xyz(pt) for pt in read(p['attributes']['POSITION'])];uv=read(p['attributes']['TEXCOORD_0'])
                ids=[i for i, in read(p['indices'])];tris=list(zip(ids[::3],ids[1::3],ids[2::3]))
                deltas=[(j,read(at['POSITION'])) for j,at in enumerate(p.get('targets',[])) if coeff.get((ni,j),0)]
                parts=[('main',tris)]
                if stage==target:
                    width=len(pts)//16
                    parts+= [('winner',[t for t in tris if t[0]//width==winner]),('others',[t for t in tris if t[0]//width!=winner])]
                for category,faces in parts:
                    mesh=bpy.data.meshes.new('100_検面_'+name+'_'+category);mesh.from_pydata(pts,[],faces);mesh.update()
                    ob=bpy.data.objects.new(mesh.name,mesh);sc.collection.objects.link(ob);mesh.materials.append(mat)
                    layer=mesh.uv_layers.new();layer.data.foreach_set('uv',array('f',(v for loop in mesh.loops for v in (uv[loop.vertex_index][0],1-uv[loop.vertex_index][1]))))
                    if deltas:
                        ob.shape_key_add(name='Basis',from_mix=False)
                        for j,delta in deltas:
                            block=ob.shape_key_add(name='100_'+str(j),from_mix=False)
                            block.data.foreach_set('co',array('f',(a+b for pt,dv in zip(pts,delta) for a,b in zip(pt,xyz(dv)))))
                            block.value=coeff[ni,j]
                    geoms.append((ob,name,stage,category))
            # 4×4画素の色見本。同じカメラ・色管理の実画素でID→色を校正する。
            cols=32;rows=(len(legend)+cols-1)//cols;square=4
            palette=bpy.data.materials.new('100_ID色見本');palette.use_nodes=True
            tree=palette.node_tree;tree.nodes.clear();outnode=tree.nodes.new('ShaderNodeOutputMaterial');emit=tree.nodes.new('ShaderNodeEmission')
            tx=color_texture(tree,folder,'palette',[[id_palette(min(r*cols+c,len(legend)-1)) for c in range(cols)] for r in range(rows)])
            tree.links.new(tx.outputs[0],emit.inputs[0]);tree.links.new(emit.outputs[0],outnode.inputs['Surface'])
            def corner(x,y):return ((x-220)*.30/440,(220-y)*.30/440,-.8)
            chartmesh=bpy.data.meshes.new('100_ID色見本');chartmesh.from_pydata([corner(8,8+rows*square),corner(8+cols*square,8+rows*square),corner(8+cols*square,8),corner(8,8)],[],[(0,1,2,3)])
            chartmesh.update();chartmesh.materials.append(palette);chartmesh.uv_layers.new().data.foreach_set('uv',[0.,0.,1.,0.,1.,1.,0.,1.])
            chart=bpy.data.objects.new('100_ID色見本',chartmesh);sc.collection.objects.link(chart);chart.parent=cam
            (out/'100_ID対応.json').write_text(json.dumps(legend,ensure_ascii=False))
            for variant in VARIANTS:
                if all(fname(variant,a).is_file() for a in (0,45)):continue
                for ob,name,stage,cat in geoms:
                    visible=cat=='main'
                    if stage>=0:
                        if variant=='no_cards':visible=False
                        if variant=='no_future' and stage>target:visible=False
                        if variant=='no_past' and stage<target:visible=False
                        if variant=='drop_stage' and stage==target:visible=False
                        if variant=='stage_only':visible=visible and stage==target
                        if variant=='winner_only':visible=stage==target and cat=='winner'
                        if variant=='drop_winner' and stage==target:visible=cat=='others'
                    if variant=='no_cap' and name=='98_口の肌':visible=False
                    ob.hide_render=not visible
                chart.hide_render=variant!='card_ids'
                for tree,em,tex,idtex,isstack in switches:
                    tex.interpolation='Closest' if variant=='nearest' and isstack else 'Linear'
                    if variant=='card_ids':
                        tree.links.new(idtex.outputs['Color'],em.inputs[0])
                    elif variant=='flat_color' and isstack:
                        for l in list(em.inputs[0].links):tree.links.remove(l)
                        em.inputs[0].default_value=(.982,.807,.761,1)
                    else:tree.links.new(tex.outputs['Color'],em.inputs[0])
                camdata.clip_start,camdata.clip_end=(.7,1.3) if variant=='narrow_clip' else (.01,5)
                for a in (0,45):
                    rad=math.radians(a);direction=Vector((math.sin(rad),-math.cos(rad),0))
                    cam.location=Vector((0,-.03,1.461))+direction;cam.rotation_euler=(-direction).to_track_quat('-Z','Y').to_euler()
                    dest=Path(folder)/fname(variant,a).name
                    r.filepath=str(dest);bpy.ops.render.render(write_still=True,scene=sc.name);dest.replace(fname(variant,a))
                print('100 診断',key,pct,variant,flush=True)
    finally:
        win.scene=src;win.view_layer=prior
        # 自分が作った一時シーン・画像・形キー等だけを除く。Render Resultは共有データ。
        newids=set(bpy.data.user_map())-before
        ids=[i for i in newids if isinstance(i,(bpy.types.Scene,bpy.types.Object,bpy.types.Mesh,bpy.types.Camera,bpy.types.Material,bpy.types.Key)) or isinstance(i,bpy.types.Image) and i.source=='FILE' and Path(i.filepath).name.startswith('100_')]
        if ids:bpy.data.batch_remove(ids=ids)

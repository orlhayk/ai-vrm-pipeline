"""kouho6_89.blend の口だけを86原型から再構築。exec のグローバル VARIANT='A' / 'B'。"""
def build90(variant):
    from pathlib import Path
    import runpy
    import bpy
    import bmesh
    import math
    import numpy as np
    from array import array
    from hashlib import sha256
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    root=Path('./work/mcp_workspace/88_astra_main')
    cfg=runpy.run_path(str(root/'90_mouth_settings.py'))
    cfg['checked'](variant)
    lib=runpy.run_path(str(root/'89_common.py'))
    assets=cfg['ASSETS'];meta=cfg['metadata']()
    names=cfg['NAMES'];revised=cfg['REVISED'];legacy=cfg['LEGACY']
    def box(name,t):return cfg['pose_box'](variant,name,t,meta)
    ob=bpy.data.objects['口86_絵'];base=bpy.data.meshes.get('口89_86原型')
    if base is None or not base.get('依頼89原型'):
        raise ValueError('kouho6_89.blend に保存した口86原型が必要です')
    if ob.data.users!=1:raise ValueError('口メッシュが共有されています')
    base_uv=next((u.name for u in base.uv_layers if u.active_render),base.uv_layers.active.name)
    body=lib['old']['Face']().bvh
    matrix=ob.matrix_world.copy();inverse=matrix.inverted()
    cap=BVHTree.FromPolygons([matrix@v.co for v in base.vertices],[list(p.vertices) for p in base.polygons])
    ray=Vector((0,1,0))
    def world_x(x):return (x/1024-.49996)/3.0788
    def world_z(y):return (1-y/1024+3.7467)/2.9124
    def raw(x,y):
        origin=Vector((world_x(x),-1,world_z(y)))
        hits=[b.ray_cast(origin,ray)[0] for b in (cap,body)]
        ds=[p.y for p in hits if p is not None and p.y<-.035]
        if not ds:raise ValueError(f'口の投影域外 {x},{y}')
        return min(ds)
    # 旧版は口86のふたが途切れる行で体へ直接切り替わる。改訂4口には連続な支持面を使う。
    boxes=[box(n,t) for n in revised for t in (0,1)]
    x0=math.floor(min(b[0] for b in boxes))-9;y0=math.floor(min(b[1] for b in boxes))-9
    x1=math.ceil(max(b[2] for b in boxes))+9;y1=math.ceil(max(b[3] for b in boxes))+9
    samples=np.array([[raw(x,y) for x in range(x0,x1+1)] for y in range(y0,y1+1)])
    surface=samples.copy()
    # 前へだけ補正する傾斜制限。横45度投影でも x+depth の並びが逆転しない。
    for field,step in ((surface.T,.58/(1024*3.0788)),(surface,1.15/(1024*2.9124))):
        for i in range(1,len(field)):field[i]=np.minimum(field[i],field[i-1]+step)
        for i in range(len(field)-2,-1,-1):field[i]=np.minimum(field[i],field[i+1]+step)
    weights=np.exp(-.5*(np.arange(-6,7)/2.6)**2);weights/=weights.sum()
    for axis in (0,1):
        surface=np.apply_along_axis(lambda v:np.convolve(np.pad(v,(6,6),mode='edge'),weights,mode='valid'),axis,surface)
    surface-=max(0,float(np.max(surface-samples)))+.00060
    clearance=(samples-surface)*1000
    print('口90 支持面と前面の差 mm（最小/最大）',round(float(clearance.min()),3),round(float(clearance.max()),3))
    def point(rect,u,v,keep89=False):
        x=rect[0]+u*(rect[2]-rect[0]);y=rect[1]+v*(rect[3]-rect[1])
        if keep89:depth=raw(x,y)-.00055
        else:
            ix=math.floor(x)-x0;iy=math.floor(y)-y0
            tx=x-x0-ix;ty=y-y0-iy
            a,b=surface[iy,ix:ix+2];c,d=surface[iy+1,ix:ix+2]
            depth=float((1-ty)*((1-tx)*a+tx*b)+ty*((1-tx)*c+tx*d))
        return inverse@Vector((world_x(x),depth,world_z(y)))

    mats=[]
    def material(name):
        m=bpy.data.materials.new(name);m['依頼90']=True;m.use_nodes=True
        m.surface_render_method='DITHERED';m.node_tree.nodes.clear();mats.append(m)
        return m
    def tex(tree,uv,stem,mask):
        return lib['texture'](tree,uv,assets/(stem+('_mask.png' if mask else '_rgb.png')),mask)
    def driven(socket,keys,n,expression):lib['drive'](socket,{'v':(keys,n)},expression)
    def artwork(labels,keys):
        m=material('口90_発音準備')
        tree=m.node_tree;new=tree.nodes.new;link=tree.links.new
        uv=new('ShaderNodeUVMap');uv.uv_map=base_uv
        back=new('ShaderNodeBsdfTransparent').outputs[0]
        for n in labels:
            stem=meta[n]['id']
            def layer(mask):
                end=tex(tree,uv.outputs[0],stem,mask)
                if n!='あ':return end
                start=tex(tree,uv.outputs[0],'a_early',mask)
                mix=new('ShaderNodeMixRGB');link(start,mix.inputs[1]);link(end,mix.inputs[2])
                driven(mix.inputs[0],keys,n,'min(1,max(0,(v-0.30)/0.40))')
                return mix.outputs[0]
            em=new('ShaderNodeEmission');link(layer(False),em.inputs[0])
            alpha=new('ShaderNodeMath');alpha.operation='MULTIPLY';link(layer(True),alpha.inputs[0])
            driven(alpha.inputs[1],keys,n,'min(1,3*v)' if n in legacy else 'min(1,8*v)')
            mix=new('ShaderNodeMixShader');link(alpha.outputs[0],mix.inputs[0]);link(back,mix.inputs[1]);link(em.outputs[0],mix.inputs[2])
            back=mix.outputs[0]
        out=new('ShaderNodeOutputMaterial');link(back,out.inputs[0])
        return m
    mesh=base.copy();mesh.use_fake_user=False;del mesh['依頼89原型']
    work=bpy.data.objects.new('口90_準備',mesh)
    try:
        mat=base.materials[0].copy();mat['依頼90']=True;mats.append(mat)
        mesh.materials[0]=mat;mesh.materials.append(mat);mesh.materials.append(mat)
        cols,rows=40,36
        bm=bmesh.new()
        try:
            bm.from_mesh(mesh);uv=bm.loops.layers.uv[base_uv];indices=[]
            # う・笑顔の格子は89と同じ基準位置。残り4形は小さな開始形を共有する。
            for slot,(rest,keep89) in enumerate([(cfg['LEGACY_REST'],True),(box('あ',0),False)],1):
                vs={}
                for j in range(rows+1):
                    for i in range(cols+1):vs[i,j]=bm.verts.new(point(rest,i/cols,j/rows,keep89))
                for j in range(rows):
                    for i in range(cols):
                        ij=[(i,j),(i,j+1),(i+1,j+1),(i+1,j)]
                        f=bm.faces.new([vs[k] for k in ij]);f.material_index=slot;f.smooth=True
                        for loop,(u,v) in zip(f.loops,ij):loop[uv].uv=(u/cols,1-v/rows)
                bm.verts.index_update();indices.append({k:v.index for k,v in vs.items()})
            bm.to_mesh(mesh)
        finally:bm.free()
        mesh.update()
        basis=work.shape_key_add(name='Basis',from_mix=False);basis.value=0
        for n in names:
            keep89=n in legacy;idx=indices[0 if keep89 else 1]
            end=work.shape_key_add(name=n,from_mix=False);end.value=0
            endbox=box(n,1)
            for (i,j),vi in idx.items():end.data[vi].co=point(endbox,i/cols,j/rows,keep89)
            if not keep89:
                # 途中を端点の空間直線で結ぶと元の口面に潜る。各中間形を同じ支持面へ戻す。
                for t in cfg['STEPS']:
                    k=work.shape_key_add(name=f'曲面_{n}_{round(1000*t)}',from_mix=False);k.value=0
                    rect=box(n,t)
                    for (i,j),vi in idx.items():
                        p=point(rect,i/cols,j/rows)
                        rest=basis.data[vi].co
                        k.data[vi].co=rest+p-rest.lerp(end.data[vi].co,t)
                    times=(0,*cfg['STEPS'],1);at=times.index(t);left,right=times[at-1],times[at+1]
                    expr=f'max(0,min((v-{left})/{t-left},({right}-v)/{right-t}))'
                    lib['drive'](k,{'v':(mesh.shape_keys,n)},expr,'value')
        keys=mesh.shape_keys
        mesh.materials[1]=artwork(legacy,keys);mesh.materials[2]=artwork(revised,keys)
        tree=mat.node_tree
        imgs=[n for n in tree.nodes if n.type=='TEX_IMAGE' and n.image]
        neutral=next((n for n in imgs if 'mouth86' in n.image.filepath or 'mouth86' in n.image.name),None)
        if neutral is None:neutral,=imgs
        neutral.image=bpy.data.images.load(str(assets/'mouth90_neutral.png'),check_existing=True);neutral.image.reload()
        dest=[l.to_socket for l in neutral.outputs['Color'].links]
        uv=tree.nodes.new('ShaderNodeUVMap');uv.uv_map=base_uv
        clean=lib['texture'](tree,uv.outputs[0],assets/'mouth_clean_rgb.png')
        mask=lib['texture'](tree,uv.outputs[0],assets/'mouth_erase_mask.png',True)
        new=tree.nodes.new;link=tree.links.new
        def amount(sock,labels,formula):
            vs={f'v{i}':(keys,n) for i,n in enumerate(labels)}
            lib['drive'](sock,vs,formula.replace('T','max('+','.join(vs)+')'))
        def patch(old,newcolor,labels,formula):
            gate=new('ShaderNodeMath');gate.operation='MULTIPLY';link(mask,gate.inputs[0])
            amount(gate.inputs[1],labels,formula)
            mix=new('ShaderNodeMixRGB');link(gate.outputs[0],mix.inputs[0])
            link(old,mix.inputs[1]);link(newcolor,mix.inputs[2])
            return mix.outputs[0]
        original=patch(neutral.outputs['Color'],clean,legacy,'min(1,3*T)')
        # 最初の1/8では旧線をその場で薄く残さず、口角を中央に寄せながら消す。
        # 肌の境界を動かさず、同じUVで引いた「口線ありのRGB－肌だけのRGB」の差だけを縮める。
        center=new('ShaderNodeVectorMath');center.operation='SUBTRACT'
        link(uv.outputs[0],center.inputs[0]);center.inputs[1].default_value=(.5,0,0)
        scales=new('ShaderNodeCombineXYZ');scales.inputs['Y'].default_value=1
        amount(scales.inputs['X'],revised,'1+32*min(T,0.125)')
        stretch=new('ShaderNodeVectorMath');stretch.operation='MULTIPLY'
        link(center.outputs[0],stretch.inputs[0]);link(scales.outputs[0],stretch.inputs[1])
        mapped=new('ShaderNodeVectorMath');mapped.operation='ADD';link(stretch.outputs[0],mapped.inputs[0])
        mapped.inputs[1].default_value=(.5,0,0)
        ink=lib['texture'](tree,mapped.outputs[0],assets/'mouth90_stroke_rgb.png')
        under=lib['texture'](tree,mapped.outputs[0],assets/'mouth_clean_rgb.png')
        diff=new('ShaderNodeVectorMath');diff.operation='SUBTRACT';link(ink,diff.inputs[0]);link(under,diff.inputs[1])
        strength=new('ShaderNodeVectorMath');strength.operation='SCALE';link(diff.outputs[0],strength.inputs[0])
        amount(strength.inputs['Scale'],revised,'max(0,1-8*T)')
        local=new('ShaderNodeVectorMath');local.operation='ADD';link(clean,local.inputs[0]);link(strength.outputs[0],local.inputs[1])
        result=patch(original,local.outputs[0],revised,'min(1,40*T)')
        for sock in dest:link(result,sock)
        uvs=mesh.uv_layers[base_uv].data
        assert all((mesh.vertices[i].co-v.co).length<1e-7 for i,v in enumerate(base.vertices))
        for before,after in zip(base.polygons,mesh.polygons):
            assert tuple(before.vertices)==tuple(after.vertices)
            assert all((base.uv_layers[base_uv].data[i].uv-uvs[j].uv).length<1e-6 for i,j in zip(before.loop_indices,after.loop_indices))
        assert all(sum(p.material_index==s for p in mesh.polygons)==cols*rows for s in (1,2))
        assert all(k.value==0 for k in keys.key_blocks[1:])
        digest=sha256()
        for k in keys.key_blocks:
            buf=array('f',[0])*(3*len(k.data));k.data.foreach_get('co',buf)
            digest.update(k.name.encode());digest.update(buf.tobytes())
        buf=array('f',[0])*(2*len(uvs));uvs.foreach_get('uv',buf);digest.update(buf.tobytes())
        mesh['90_VARIANT']=variant;mesh['90形状とUV_SHA256']=digest.hexdigest()
        previous=ob.data;old_mats=list(previous.materials)
        print('口90',variant,'前回',previous.get('90形状とUV_SHA256'),'今回',digest.hexdigest())
        ob.data=mesh
        if previous.users==0:bpy.data.meshes.remove(previous)
        for old in old_mats:
            if old and old.users==0 and (old.get('依頼89') or old.get('依頼90')):bpy.data.materials.remove(old)
        mesh.name='口90_中立と発音'
        for m,n in zip(mesh.materials,('口90_肌と中立','口90_うと笑顔','口90_四母音')):m.name=n
    finally:
        bpy.data.objects.remove(work,do_unlink=True)
        if mesh.users==0:bpy.data.meshes.remove(mesh)
        for m in mats:
            if m.users==0:bpy.data.materials.remove(m)

build90(locals().get('VARIANT',globals().get('VARIANT','A')))

"""88の口を86の中立面から作り直す。現在の同じオブジェクトへ完成したメッシュを交換。"""
def build():
    from pathlib import Path
    import runpy
    import bpy,bmesh
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    lib=runpy.run_path('./work/mcp_workspace/88_astra_main/89_common.py')
    A=lib['ASSETS']
    shapes=lib['G']['mouths']
    ob=bpy.data.objects['口86_絵']
    if ob.data.users!=1:raise ValueError('口メッシュが共有されています')
    def singleton_clean():
        # 同じ87/88由来の口にだけ使う中立原型。二度目以降は88/89の島・UV・キーを継ぎ足さない。
        base=bpy.data.meshes.get('口89_86原型')
        if base is not None:
            if not base.get('依頼89原型'):raise ValueError('原型名が衝突しています')
            return base
        if ob.data.shape_keys:
            extra=set(ob.data.shape_keys.key_blocks.keys())-{'Basis','あ'}
            if extra:raise ValueError(f'口に未対応のキー {extra}')
        clone=bpy.data.objects.new('口89_原型準備',ob.data.copy())
        base=clone.data
        if base.shape_keys:
            if base.shape_keys==ob.data.shape_keys:raise ValueError('キーを独立複製できません')
            coords=[v.co.copy() for v in base.shape_keys.reference_key.data]
            clone.shape_key_clear()
            for v,p in zip(base.vertices,coords):v.co=p
        olduv=base.uv_layers.get('口88_あUV')
        if olduv:base.uv_layers.remove(olduv)
        m=base.materials[0].copy()
        t=m.node_tree
        mix=t.nodes.get('口88_色の切替')
        if mix:
            src=mix.inputs[1].links[0].from_socket
            targets=[l.to_socket for l in mix.outputs[0].links]
            mix.inputs[0].driver_remove('default_value')
            alt=t.nodes['口88_あ絵']
            old_map=alt.inputs[0].links[0].from_node
            for target in targets:t.links.new(src,target)
            for node in (mix,alt,old_map):t.nodes.remove(node)
        if '口88の材質' in m:del m['口88の材質']
        m.name='口89_86原型材質'
        base.materials[0]=m
        base.name='口89_86原型';base.use_fake_user=True;base['依頼89原型']=True
        bpy.data.objects.remove(clone,do_unlink=True)
        return base

    base=singleton_clean()
    base_uv=next((u.name for u in base.uv_layers if u.active_render),base.uv_layers.active.name)
    face=lib['old']['Face']()
    face_bvh=face.bvh
    matrix=ob.matrix_world.copy(); inverse=matrix.inverted()
    cap=BVHTree.FromPolygons([matrix@v.co for v in base.vertices],[list(p.vertices) for p in base.polygons])
    ray=Vector((0,1,0))
    def point(x,y):
        wx=(x/1024-.49996)/3.0788
        wz=(1-y/1024+3.7467)/2.9124
        hits=[b.ray_cast(Vector((wx,-1,wz)),ray)[0] for b in (cap,face_bvh)]
        depths=[p.y for p in hits if p is not None and p.y<-.035]
        if not depths:raise ValueError(f'口の投影域外 {x},{y}')
        return inverse@Vector((wx,min(depths)-.00055,wz))
    mesh=base.copy();mesh.use_fake_user=False
    del mesh['依頼89原型']
    work=bpy.data.objects.new('口89_準備',mesh)
    base_mat=base.materials[0].copy();base_mat.name='口89_肌と中立';base_mat['依頼89']=True
    mesh.materials[0]=base_mat
    # 口内は独立した格子。値0で透明。中立の86面の頂点とUVは動かさない。
    bm=bmesh.new();bm.from_mesh(mesh)
    uv=bm.loops.layers.uv[base_uv]
    cols,rows=40,36
    verts={}
    def pos(box,u,v):
        return point(box[0]+u*(box[2]-box[0]),box[1]+v*(box[3]-box[1]))
    for j in range(rows+1):
        for i in range(cols+1):
            verts[i,j]=bm.verts.new(pos((466,714,558,722),i/cols,j/rows))
    for j in range(rows):
        for i in range(cols):
            ij=[(i,j),(i,j+1),(i+1,j+1),(i+1,j)]
            f=bm.faces.new([verts[k] for k in ij]);f.material_index=1;f.smooth=True
            for loop,(u,v) in zip(f.loops,ij):loop[uv].uv=(u/cols,1-v/rows)
    bm.verts.index_update()
    indices={k:v.index for k,v in verts.items()}
    # 先に2番目のスロットを確保。材質はキーがそろった時点で配線。
    mesh.materials.append(base_mat)
    bm.to_mesh(mesh);bm.free();mesh.update()
    basis=work.shape_key_add(name='Basis',from_mix=False);basis.value=0
    for name,spec in shapes.items():
        k=work.shape_key_add(name=name,from_mix=False);k.value=0
        for (i,j),n in indices.items():k.data[n].co=pos(spec['box'],i/cols,j/rows)
    keys=mesh.shape_keys
    mesh.materials[1]=lib['art_material']('口89_発音',base_uv,{n:v['id'] for n,v in shapes.items()},keys)
    # 古い弧だけを消す。外周の部分透明な86肌は両端値でも元の配線・色を通す。
    tree=base_mat.node_tree
    imgs=[n for n in tree.nodes if n.type=='TEX_IMAGE' and n.image]
    tex=next((n for n in imgs if 'mouth86' in n.image.filepath or 'mouth86' in n.image.name),None)
    if tex is None:tex,=imgs
    dest=[l.to_socket for l in tex.outputs['Color'].links]
    uvnode=tree.nodes.new('ShaderNodeUVMap');uvnode.uv_map=base_uv
    clean=lib['texture'](tree,uvnode.outputs[0],A/'mouth_clean_rgb.png')
    mask=lib['texture'](tree,uvnode.outputs[0],A/'mouth_erase_mask.png',True)
    gate=tree.nodes.new('ShaderNodeMath');gate.operation='MULTIPLY'
    tree.links.new(mask,gate.inputs[0])
    vs={f'v{i}':(keys,k) for i,k in enumerate(shapes)}
    lib['drive'](gate.inputs[1],vs,'min(1,3*max('+','.join(vs)+'))')
    mix=tree.nodes.new('ShaderNodeMixRGB')
    tree.links.new(gate.outputs[0],mix.inputs[0]);tree.links.new(tex.outputs['Color'],mix.inputs[1]);tree.links.new(clean,mix.inputs[2])
    for sock in dest:tree.links.new(mix.outputs[0],sock)
    # 元の面の頂点・UV・キー値・新しい面の材質番号は交換前に照合。
    if any((mesh.vertices[i].co-v.co).length>1e-7 for i,v in enumerate(base.vertices)):
        raise ValueError('86の中立頂点が変化しました')
    uvs=mesh.uv_layers[base_uv].data
    for before,after in zip(base.polygons,mesh.polygons):
        if tuple(before.vertices)!=tuple(after.vertices):
            raise ValueError('86の面順が変わりました')
        for u,v in zip(before.loop_indices,after.loop_indices):
            if (base.uv_layers[base_uv].data[u].uv-uvs[v].uv).length>1e-6:
                raise ValueError('86の中立UVが変化しました')
    if sum(p.material_index==1 for p in mesh.polygons)!=cols*rows:
        raise ValueError('口内の材質番号が一致しません')
    assert len(mesh.vertices)==len(base.vertices)+(rows+1)*(cols+1)
    assert all(k.value==0 for k in keys.key_blocks[1:])
    assert mesh.uv_layers.get('口88_あUV') is None
    from array import array
    from hashlib import sha256
    digest=sha256()
    for k in keys.key_blocks:
        points=array('f',[0])*(3*len(k.data))
        k.data.foreach_get('co',points)
        digest.update(k.name.encode());digest.update(points.tobytes())
    uv_values=array('f',[0])*(2*len(uvs))
    uvs.foreach_get('uv',uv_values);digest.update(uv_values.tobytes())
    mesh['89形状とUV_SHA256']=digest.hexdigest()
    previous=ob.data
    print('89口の形状・UV署名（前回、今回）',previous.get('89形状とUV_SHA256'),digest.hexdigest())
    old_mats=list(previous.materials)
    ob.data=mesh
    bpy.data.objects.remove(work,do_unlink=True)
    if previous.users==0:bpy.data.meshes.remove(previous)
    for mat in old_mats:
        if mat and mat.users==0 and (mat.get('口88の材質') or mat.get('依頼89')):bpy.data.materials.remove(mat)
    mesh.name='口89_中立と発音'
    mesh.materials[0].name='口89_肌と中立'
    mesh.materials[1].name='口89_発音'
    if '依頼88の口' in ob:del ob['依頼88の口']
    print('口89',len(mesh.vertices),list(keys.key_blocks.keys()),list(mesh.uv_layers.keys()))
build()

"""依頼87の 口86_絵 に「あ」を追加。口86のなめらかなふたの上で頂点を動かす。"""
def mouth88():
    from pathlib import Path
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    from mathutils.geometry import barycentric_transform

    root=Path('./work/mcp_workspace/88_astra_main')
    ob=bpy.data.objects['口86_絵']
    mesh=ob.data
    if mesh.users!=1:
        raise ValueError('口が他の物体とメッシュを共有しています')
    keys=mesh.shape_keys
    if keys and 'あ' in keys.key_blocks and not ob.get('依頼88の口'):
        raise ValueError('同名の「あ」があります')
    mat=mesh.materials[0]
    nodes=mat.node_tree.nodes
    textures=[n for n in nodes if n.type=='TEX_IMAGE' and n.image and n.name!='口88_あ絵']
    tex=next((n for n in textures if 'mouth86' in n.image.filepath or 'mouth86' in n.image.name),None)
    if tex is None:
        tex,=textures
    old_uv_node=tex.inputs['Vector'].links[0].from_node if tex.inputs['Vector'].is_linked else None
    old_uv_name=getattr(old_uv_node,'uv_map','')
    uv=mesh.uv_layers[old_uv_name] if old_uv_name else next((u for u in mesh.uv_layers if u.active_render),mesh.uv_layers.active)
    uv_name=uv.name
    # 画像の口箱 424,676..600,750。中央の8pxを約38pxに開き、縦横の外周は固定。
    def opened(u,v):
        x,y=u*176,(1-v)*74
        t=min(1,max(0,(68-abs(x-88))/41))
        weight=t*t*(3-2*t)
        if y<35:
            target=y*19/35
        elif y<43:
            target=19+(y-35)*38/8
        else:
            target=57+(y-43)*17/31
        return u,1-(y+(target-y)*weight)/74

    pos=[v.co.copy() for v in (keys.reference_key.data if keys else mesh.vertices)]
    mesh.calc_loop_triangles()
    tri=[tuple(t.loops) for t in mesh.loop_triangles]
    coords=[Vector((*item.uv,0)) for item in uv.data]
    orig=[pos[l.vertex_index] for l in mesh.loops]
    index=BVHTree.FromPolygons(coords,tri,all_triangles=True)
    destinations={}
    for loop in mesh.loops:
        i=loop.index
        u,v=opened(*coords[i][:2])
        # このUV位置の元のふたの3D座標を引く。体の彫り込んだ口には投影しない。
        target=Vector((u,v,0))
        hit,_,j,d=index.find_nearest(target)
        if hit is None or d>1e-4:
            raise ValueError('口UVの外へ出ました')
        a,b,c=tri[j]
        p=barycentric_transform(hit,coords[a],coords[b],coords[c],orig[a],orig[b],orig[c])
        vi=loop.vertex_index
        if vi in destinations and (destinations[vi]-p).length>.00002:
            raise ValueError('口のUVに継ぎ目があります')
        destinations[vi]=p
    if max((p-pos[vi]).length for vi,p in destinations.items())<.0002:
        raise ValueError('口86の格子では開口量が足りません')
    image=bpy.data.images.load(str(root/'mouth88_A.png'),check_existing=True)
    image.reload()
    open_uv=mesh.uv_layers.get('口88_あUV') or mesh.uv_layers.new(name='口88_あUV')
    for i,co in enumerate(coords):
        open_uv.data[i].uv=opened(*co[:2])
    mesh.uv_layers.active=mesh.uv_layers[uv_name]
    mesh.uv_layers[uv_name].active_render=True
    if not keys:
        ob.shape_key_add(name='Basis',from_mix=False).value=0.
    keys=mesh.shape_keys
    block=keys.key_blocks.get('あ') or ob.shape_key_add(name='あ',from_mix=False)
    block.value=0.
    for vi,p in destinations.items():
        block.data[vi].co=p
    # 86の既存材質をコピーして色入力だけ加える。縁のalphaは口86のまま。
    if not mat.get('口88の材質'):
        mat=mat.copy()
        mat.name='色_口88_あ'
        mesh.materials[0]=mat
        nodes=mat.node_tree.nodes
        tex=nodes[tex.name]
        links=mat.node_tree.links
        outlets=[l.to_socket for l in tex.outputs['Color'].links]
        mix=nodes.new('ShaderNodeMixRGB')
        mix.name='口88_色の切替'
        for sock in outlets:
            links.new(mix.outputs[0],sock)
        links.new(tex.outputs['Color'],mix.inputs[1])
        tex2=nodes.new('ShaderNodeTexImage')
        tex2.name='口88_あ絵'
        uvnode=nodes.new('ShaderNodeUVMap')
        uvnode.uv_map=open_uv.name
        links.new(uvnode.outputs['UV'],tex2.inputs['Vector'])
        links.new(tex2.outputs['Color'],mix.inputs[2])
        driver=mix.inputs[0].driver_add('default_value').driver
        var=driver.variables.new()
        var.name='a'
        var.targets[0].id_type='KEY'
        var.targets[0].id=keys
        var.targets[0].data_path='key_blocks["あ"].value'
        driver.expression='min(1,4*a)'
        mat['口88の材質']=True
    mat.node_tree.nodes['口88_あ絵'].image=image
    ob['依頼88の口']=True
    print('口86_絵 / あ =',block.value,'設定画: 依頼06 目標_正面・下段左')
mouth88()

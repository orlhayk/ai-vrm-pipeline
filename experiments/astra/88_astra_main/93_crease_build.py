VARIANT = locals().get('VARIANT', 'A')            # 'A' / 'B' / 'C'
BLINK_VARIANT = locals().get('BLINK_VARIANT')      # None はじと目と同じ案

def build93(variant, blink_variant):
    import bpy
    from pathlib import Path
    root=Path('./work/mcp_workspace/88_astra_main/93_素材')
    options=('A','B','C')
    if variant not in options or blink_variant not in (None,*options):
        raise ValueError('VARIANT / BLINK_VARIANT は A・B・C から指定してください')
    blink_variant=variant if blink_variant is None else blink_variant

    def image_pair(kind,choice,side):
        pair=[]
        for suffix in ('rgb','mask'):
            path=root/f'93_{kind}_{choice}_{side}_{suffix}.png'
            if not path.is_file():raise FileNotFoundError(path)
            im=bpy.data.images.load(str(path),check_existing=True)
            im.reload()
            if suffix=='mask':im.colorspace_settings.name='Non-Color'
            pair.append(im)
        return pair

    def copy_for_object(ob,role,side):
        # DATA側の92材質・ドライバーは保存し、対象オブジェクトに93の材質を割り当てる。
        name=f'93_{role}_{side}'
        current=ob.material_slots[0].material
        base=current.get('93_元材質') if current.get('93_用途') else current
        if base is None:raise ValueError(f'{ob.name}: 元材質を参照できません')
        mat=bpy.data.materials.get(name)
        if mat is None:
            mat=base.copy();mat.name=name
            mat['93_用途']=role;mat['93_元材質']=base
        elif mat.get('93_用途')!=role or mat.get('93_元材質')!=base:
            raise ValueError(f'{name}: 同名の別材質があります')
        return mat

    def node(tree,kind,name):
        name='93_'+name
        n=tree.nodes.get(name)
        if n is None:n=tree.nodes.new(kind);n.name=name;n.label=name
        return n

    def insert_mix(tree):
        out=next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output)
        port=out.inputs['Surface']
        mix=tree.nodes.get('93_二重の切替')
        if mix is None:
            old=port.links[0].from_socket
            mix=node(tree,'ShaderNodeMixShader','二重の切替')
            tree.links.new(old,mix.inputs[1]);tree.links.new(mix.outputs[0],port)
        elif port.links[0].from_node!=mix:raise ValueError('93の出力リンクが異なります')
        return mix

    def drive(socket,variables,formula):
        driver=socket.driver_add('default_value').driver
        for v in list(driver.variables):driver.variables.remove(v)
        for name,(keys,key) in variables.items():
            v=driver.variables.new();v.name=name;v.type='SINGLE_PROP'
            t=v.targets[0];t.id_type='KEY';t.id=keys;t.data_path=keys.key_blocks[key].path_from_id('value')
        driver.expression=formula
        if driver.expression!=formula:raise ValueError('ドライバー式を保存できません')

    ready=[]
    for side,prefix in [('L','目87L_'),('R','目84_')]:
        expr=bpy.data.objects['目89_'+side+'_表情'];crease=bpy.data.objects[prefix+'二重']
        lid=bpy.data.objects[prefix+'まぶた']
        ready.append((side,expr,crease,lid,image_pair('じと目',variant,side),image_pair('半目',blink_variant,side)))
    updates=[]
    for side,expr,crease,lid,jito,blink in ready:
        e=copy_for_object(expr,'表情',side);k=copy_for_object(crease,'二重',side)
        tree=e.node_tree
        for end,im in zip(('rgb','mask'),jito):
            tag='93_じと目_'+end
            n=tree.nodes.get(tag)
            if n is None:
                n,=[n for n in tree.nodes if n.type=='TEX_IMAGE' and n.image and Path(n.image.filepath).name==f'jito_{side}_{end}.png']
                n.name=tag
            n.image=im
        variables={'j':(expr.data.shape_keys,'じと目'),'s':(expr.data.shape_keys,'笑い目'),
                   'w':(expr.data.shape_keys,'おどろき'),'b':(lid.data.shape_keys,'まばたき')}
        protect='(1-min(1,3*max(s,w)))'
        rise='min(1,max(0,(b-.06)/.24))'
        fall='min(1,max(0,(.93-b)/.23))'
        # 旧線は92の閉線に受け渡されるまで抑える。Bの部分じと目では元の中立線が使える。
        native=insert_mix(k.node_tree)
        hide=node(k.node_tree,'ShaderNodeBsdfTransparent','元線を隠す')
        k.node_tree.links.new(hide.outputs[0],native.inputs[2])
        short='0' if variant=='B' else 'min(1,j/.30)*(1-b)'
        drive(native.inputs[0],variables,f'{protect}*max({rise},{short})')

        # 表情面のUVは固定。まばたきで変形する二重面に新しい線を貼らない。
        mix=insert_mix(tree);uv=node(tree,'ShaderNodeUVMap','固定の顔UV')
        uv.uv_map=expr.data.uv_layers.active.name
        tex=[]
        for suffix,im in zip(('色','被覆'),blink):
            n=node(tree,'ShaderNodeTexImage','半目_'+suffix);n.image=im;n.extension='EXTEND';n.interpolation='Linear'
            tree.links.new(uv.outputs[0],n.inputs['Vector']);tex.append(n.outputs['Color'])
        emission=node(tree,'ShaderNodeEmission','固定の二重');tree.links.new(tex[0],emission.inputs['Color'])
        gate=node(tree,'ShaderNodeMath','半目の被覆');gate.operation='MULTIPLY'
        tree.links.new(tex[1],gate.inputs[0])
        # 専用じと目に既にある被覆を除き、まばたきで見える割合だけを加える。
        drive(gate.inputs[1],variables,f'{rise}*{fall}*{protect}*(1-min(1,3*max(j,s,w))*(1-b))')
        tree.links.new(gate.outputs[0],mix.inputs[0]);tree.links.new(emission.outputs[0],mix.inputs[2])
        for mat in (k,e):
            mat['93_じと目案']=variant;mat['93_半目案']=blink_variant
        updates.extend([(expr,e),(crease,k)])
    for ob,mat in updates:
        slot=ob.material_slots[0];slot.link='OBJECT';slot.material=mat
    print('93 二重を設定　じと目',variant,'半目',blink_variant,[(ob.name,mat.name) for ob,mat in updates])
build93(VARIANT,BLINK_VARIANT)

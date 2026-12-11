"""kouho6_93・案Cに94の材質を適用。キーは従来の左右のまま。保存は呼ばない。"""
def build94():
    from pathlib import Path
    import bpy
    root = Path('./work/mcp_workspace/88_astra_main/94_素材')
    labels = ('じと目','笑い目','おどろき','まばたき')
    edition = '94.1'
    quantities = ('j','s','w','b')
    def drive(sock, keys, formula):
        d = sock.driver_add('default_value').driver
        for var,(owner,keyname) in zip(quantities,keys):
            v=d.variables.new()
            v.name=var
            v.type='SINGLE_PROP'
            target=v.targets[0]
            target.id_type='KEY'
            target.id=owner
            target.data_path=owner.key_blocks[keyname].path_from_id('value')
        d.expression=formula
        if d.expression!=formula: raise ValueError(formula)

    # 0/1 の所有権。中立・単独の完成表情・閉じ目は93の出力そのもの。
    # 元材質がまだまったく透過していない .70 までと、閉線の着地後は元のまばたき。
    active=('1 if b<1 and ((max(j,s,w)>0 and (b>0 or max(j,s,w)<1/3 '
            'or (j>0)+(s>0)+(w>0)>1)) or (max(j,s,w)==0 and .70<b<.96)) else 0')
    q='(b+(1-b)*(.52*min(1,3*j) if j>=w else -.24*min(1,3*w)))'
    smile='(s>0 and s>=max(j,w))'
    bank=f'1 if {smile} else (2 if {q}<0 else (0 if j>0 and j>=w and {q}<=.52 else 3))'
    frame_j=f'min(1,max(0,{q}/.52))'
    frame_w=f'min(1,max(0,-{q}/.24))'
    frame_s='b+(1-b)*min(1,3*s)'
    # .70で同じ開口、.96で採用済みの閉線に一致。以降は92のUVをそのまま使う。
    frame_b=f'min(1,{q}+.04*max(0,({q}-.70)/.26))'
    frames=(frame_j,frame_s,frame_w,frame_b)
    specs=[]
    images={}
    for side,prefix in [('L','目87L_'),('R','目84_')]:
        expr=bpy.data.objects[f'目89_{side}_表情']
        lid=bpy.data.objects[prefix+'まぶた']
        keys=[(expr.data.shape_keys,n) for n in labels[:3]]+[(lid.data.shape_keys,'まばたき')]
        for owner,k in keys: owner.key_blocks[k]
        for role,ob in [('表情',expr)]+[(n,bpy.data.objects[prefix+n]) for n in ('まぶた','二重','白目','黒目')]+[
                ('閉じ目',bpy.data.objects['目85_閉じ目' if side=='R' else prefix+'閉じ目'])]:
            mat=ob.material_slots[0].material
            base=mat.get('94_元材質') or mat
            if role in ('表情','二重') and (base.get('93_じと目案'),base.get('93_半目案'))!=('C','C'):
                raise ValueError(ob.name+' は案C/Cを適用してから実行してください')
            specs.append((side,role,ob,base,keys))
        for name in labels:
            stem=name+side if name=='まばたき' else name
            path=root/f'94_{stem}.png'
            if not path.is_file(): raise FileNotFoundError(path)
            if stem not in images:
                image=bpy.data.images.load(str(path),check_existing=True)
                if tuple(image.size)!=(4208,2352): raise ValueError(f'{path}: {tuple(image.size)}')
                image.alpha_mode='STRAIGHT'
                images[stem]=image

        stem='笑閉位置'+side
        path=root/f'94_{stem}.png'
        if not path.is_file(): raise FileNotFoundError(path)
        table=bpy.data.images.load(str(path),check_existing=True)
        table.colorspace_settings.name='Non-Color'
        if tuple(table.size)!=(520,64): raise ValueError(path)
        images[stem]=table

    def configure(mat,side,role,ob,keys):
        t=mat.node_tree
        def node(kind, name):
            n=t.nodes.new(kind)
            n.name=n.label='94_'+name
            return n
        def connect(value,sock):
            if isinstance(value,(float,int)):sock.default_value=value
            else:t.links.new(value,sock)
        def calc(op,a,b,name):
            n=node('ShaderNodeMath',name)
            n.operation=op
            connect(a,n.inputs[0])
            connect(b,n.inputs[1])
            return n.outputs[0]
        def value(name,formula):
            sock=node('ShaderNodeValue',name).outputs[0]
            drive(sock,keys,formula)
            return sock
        def mix(f,a,b,name):
            n=node('ShaderNodeMixShader',name)
            for i,v in enumerate((f,a,b)):connect(v,n.inputs[i])
            return n.outputs[0]
        active_socket=value('中間の所有権',active)
        tr=node('ShaderNodeBsdfTransparent','透明').outputs[0]
        result=tr
        if role=='表情':
            uv=node('ShaderNodeUVMap','顔UV')
            uv.uv_map=ob.data.uv_layers.active.name
            xy=node('ShaderNodeSeparateXYZ','UV成分')
            t.links.new(uv.outputs[0],xy.inputs[0])
            u=xy.outputs['X'] if side=='L' else calc('SUBTRACT',1,xy.outputs['X'],'左右折り返し')
            px=calc('ADD',calc('MULTIPLY',u,520,'横画素'),3,'横余白')
            py=calc('ADD',calc('MULTIPLY',xy.outputs['Y'],288,'縦画素'),3,'縦余白')
            choice=value('一つの表情',bank)
            for i,(name,formula) in enumerate(zip(labels,frames)):
                pos=value(name+'の位置',formula)
                ix=calc('ROUND',calc('MULTIPLY',pos,63,name+'の段'),0,name+'の一枚')
                col=calc('MODULO',ix,8,name+'の列')
                row=calc('FLOOR',calc('DIVIDE',ix,8,name+'の行番号'),0,name+'の行')
                def coord(p,cell,span,total,label):
                    offset=calc('MULTIPLY',cell,span,label+'の開始')
                    return calc('DIVIDE',calc('ADD',p,offset,label+'画素'),total,label+'座標')
                v=node('ShaderNodeCombineXYZ',name+'UV')
                connect(coord(px,col,526,4208,name+'横'),v.inputs[0])
                sample_y=py
                if name=='笑い目':
                    # 同時閉眼では同じ線を閉じ目の線心へ移す。別の目は描かない。
                    lookup=node('ShaderNodeTexImage','笑いと閉じ目の線心差')
                    lookup.image=images['笑閉位置'+side]
                    lookup.extension='EXTEND'
                    coord_table=node('ShaderNodeCombineXYZ','線心表の位置')
                    connect(u,coord_table.inputs[0])
                    height=calc('DIVIDE',calc('ADD',ix,.5,'表の段中心'),64,'表の高さ')
                    connect(calc('SUBTRACT',1,height,'表の上下'),coord_table.inputs[1])
                    connect(coord_table.outputs[0],lookup.inputs[0])
                    diff=calc('SUBTRACT',lookup.outputs['Color'],.5,'線心差のゼロ')
                    portion=value('笑いと閉じ目の比率','b/max(.000001,b+(1-b)*min(1,3*s))')
                    shift=calc('MULTIPLY',calc('MULTIPLY',diff,320,'線心差画素'),portion,'閉じ側への移動')
                    sample_y=calc('ADD',py,shift,'笑閉の縦位置')
                    # タイル外は余白に固定して隣の段の画素を読まない。
                    sample_y=calc('MAXIMUM',1,calc('MINIMUM',292,sample_y,'上限'),'下限')
                connect(coord(sample_y,calc('SUBTRACT',7,row,name+'上下'),294,2352,name+'縦'),v.inputs[1])
                tex=node('ShaderNodeTexImage',name+'一枚絵')
                tex.image=images[name+side if name=='まばたき' else name]
                tex.extension='EXTEND'
                tex.interpolation='Linear'
                connect(v.outputs[0],tex.inputs[0])
                em=node('ShaderNodeEmission',name+'の色')
                connect(tex.outputs['Color'],em.inputs[0])
                sheet=mix(tex.outputs['Alpha'],tr,em.outputs[0],name+'の被覆')
                result=sheet if i==0 else mix(calc('COMPARE',choice,i,name+'選択'),result,sheet,name+'選択出力')
        output=next(n for n in t.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output)
        port=output.inputs['Surface']
        original=port.links[0].from_socket
        connect(mix(active_socket,original,result,'採用絵と中間'),port)

    updates=[]
    created=[]
    try:
        for side,role,ob,base,keys in specs:
            name=f'94_{side}_{role}'
            mat=bpy.data.materials.get(name)
            if mat is None:
                mat=base.copy()
                mat.name=name
                created.append(mat)
                mat['94_元材質']=base
                configure(mat,side,role,ob,keys)
                mat['94_版']=edition
            elif mat.get('94_元材質')!=base or mat.get('94_版')!=edition:
                raise ValueError(f'{name}: 同名の別材質を確認してください')
            updates.append((ob,mat))
    except Exception:
        for m in created: bpy.data.materials.remove(m)
        raise
    for ob,mat in updates:
        slot=ob.material_slots[0]
        slot.link='OBJECT'
        slot.material=mat
    bpy.context.view_layer.update()
    print('94 案C・中間の一枚絵',len(updates),'材質 /',len(images),'画像')
build94()

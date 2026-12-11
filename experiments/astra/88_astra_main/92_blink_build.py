"""左右の虹彩・白目を開口に制限し、閉じ際は同じ線が連続して着地するようにする。"""
def build():
    import bpy
    import json
    from pathlib import Path
    from mathutils import Vector
    root=Path('./work/mcp_workspace/88_astra_main')
    assets=root/'92_ocular'
    def drive(socket, master, expression):
        key=master.key_blocks['まばたき']
        driver=socket.driver_add('default_value').driver
        var=driver.variables.new();var.name='b';var.type='SINGLE_PROP'
        var.targets[0].id_type='KEY';var.targets[0].id=master
        var.targets[0].data_path=key.path_from_id('value')
        driver.expression=expression

    def material(ob,kind,side,box,master):
        tree=ob.data.materials[0].node_tree
        expression=tree.nodes['89_表情中の元絵']
        if tree.nodes.get('92_まばたき出力'):
            if expression.inputs[1].links[0].from_node!=tree.nodes['92_まばたき出力']:
                raise ValueError(ob.name+' の表情切替を確認してください')
            return
        previous=expression.inputs[1].links[0].from_socket
        # 88左の「96%まで閉絵を隠す」旧ドライバーを解除し、既存のRGB・αは保持。
        anim=tree.animation_data
        if anim:
            for n in tree.nodes:
                if n.type!='MATH' or n.operation!='MULTIPLY':continue
                sock=n.inputs[1]
                path=sock.path_from_id('default_value')
                if any(fc.data_path==path and '0.96' in fc.driver.expression for fc in anim.drivers):
                    sock.driver_remove('default_value')
                    sock.default_value=1.
        def node(typ,label):
            n=tree.nodes.new(typ);n.name='92_'+label;n.label=label
            return n
        def arg(socket,value):
            if isinstance(value,(int,float)):socket.default_value=value
            else:tree.links.new(value,socket)
        def op(kind,a,b,label):
            n=node('ShaderNodeMath',label);n.operation=kind
            arg(n.inputs[0],a);arg(n.inputs[1],b)
            return n.outputs[0]
        def smoothmap(value,lo,hi,label):
            n=node('ShaderNodeMapRange',label);n.interpolation_type='SMOOTHSTEP';n.clamp=True
            arg(n.inputs['Value'],value);n.inputs['From Min'].default_value=lo;n.inputs['From Max'].default_value=hi
            n.inputs['To Min'].default_value=0;n.inputs['To Max'].default_value=1
            return n.outputs[0]
        def lookup(file,coords,label):
            im=bpy.data.images.load(str(assets/file),check_existing=True)
            im.colorspace_settings.name='Non-Color'
            im.reload()
            tex=node('ShaderNodeTexImage',label);tex.image=im
            tex.extension='EXTEND';tex.interpolation='Linear'
            tree.links.new(coords,tex.inputs['Vector'])
            return tex.outputs['Color']
        bv=node('ShaderNodeValue','開閉値').outputs[0]
        drive(bv,master,'b')
        arrive=smoothmap(bv,.74,.93,'閉線の被覆')
        gain=arrive if kind=='closed' else op('SUBTRACT',1,arrive,'開眼の被覆')
        left,top,right,bottom=box;w=right-left;h=bottom-top
        if kind in ('iris','white'):
            # 黒目のUVを使うと視線と一緒に開口まで動く。顔と同じ世界X/Zで眼裂を評価。
            geom=node('ShaderNodeNewGeometry','実際の画素位置')
            pos=node('ShaderNodeSeparateXYZ','世界座標');tree.links.new(geom.outputs['Position'],pos.inputs[0])
            x=op('ADD',op('MULTIPLY',pos.outputs['X'],1024*3.0788/w,'横倍率'),(1024*.49996-left)/w,'開口の横')
            y=op('ADD',op('MULTIPLY',pos.outputs['Z'],-1024*2.9124/h,'縦倍率'),(1024*(1+3.7467)-top)/h,'開口の縦')
            uv=node('ShaderNodeCombineXYZ','表の横座標');tree.links.new(x,uv.inputs['X']);uv.inputs['Y'].default_value=.5
            shape=node('ShaderNodeSeparateColor','開眼上・下・閉線')
            tree.links.new(lookup(f'{side}_開口.png',uv.outputs[0],'開口の表'),shape.inputs[0])
            bounds=[]
            for idx,label in enumerate(('上','下')):
                start=shape.outputs[idx]
                delta=op('SUBTRACT',shape.outputs[2],start,label+'の行程')
                bounds.append(op('ADD',start,op('MULTIPLY',delta,bv,label+'の移動'),label+'の現在位置'))
            gap=op('MINIMUM',op('SUBTRACT',y,bounds[0],'上からの距離'),op('SUBTRACT',bounds[1],y,'下までの距離'),'上下の狭い方')
            aperture=smoothmap(gap,-1.6/h,-.25/h,'眼裂のアンチエイリアス')
            # 通常の開眼は採用済み。初期の重なりは徐々に制限し、視線可動域を保つ。
            strength=smoothmap(bv,.025,.24,'開口制限の強さ')
            outside=op('MULTIPLY',op('SUBTRACT',1,aperture,'開口の外'),strength,'開口外を隠す')
            gain=op('MULTIPLY',gain,op('SUBTRACT',1,outside,'開口の内側'),'眼球の被覆')
        elif kind=='closed':
            image,=[n for n in tree.nodes if n.type=='TEX_IMAGE' and not n.name.startswith('92_')]
            coord=image.inputs['Vector']
            if coord.links:
                uv=coord.links[0].from_socket
            else:
                uvnode=node('ShaderNodeUVMap','閉じ目のUV')
                uvnode.uv_map=ob.data.uv_layers.active.name;uv=uvnode.outputs[0]
            data=lookup(f'{side}_閉線位置.png',uv,'閉じ目の開始位置')
            offset=op('MULTIPLY',op('SUBTRACT',data,.5,'位置差の中心'),64/h,'位置差UV')
            done=smoothmap(bv,.74,1.,'閉線の着地')
            offset=op('MULTIPLY',offset,op('SUBTRACT',1,done,'着地まで'),'残る位置差')
            vec=node('ShaderNodeCombineXYZ','縦だけ移動');tree.links.new(offset,vec.inputs['Y'])
            shifted=node('ShaderNodeVectorMath','閉線に沿ったUV');shifted.operation='ADD'
            tree.links.new(uv,shifted.inputs[0]);tree.links.new(vec.outputs[0],shifted.inputs[1])
            tree.links.new(shifted.outputs[0],coord)
        empty=node('ShaderNodeBsdfTransparent','開閉外は透明')
        gate=node('ShaderNodeMixShader','まばたき出力')
        tree.links.new(gain,gate.inputs[0]);tree.links.new(empty.outputs[0],gate.inputs[1])
        tree.links.new(previous,gate.inputs[2]);tree.links.new(gate.outputs[0],expression.inputs[1])

    for side,names,curve in [
        ('L',['目87L_'+k for k in ('まぶた','二重','白目','黒目','閉じ目')],'87_eyeL/curves.json'),
        ('R',['目84_まぶた','目84_二重','目84_白目','目84_黒目','目85_閉じ目'],'84_eye/eye84_curves.json')]:
        box=json.loads((root/'入力'/curve).read_text())['box']
        obs=[bpy.data.objects[n] for n in names]
        master=obs[0].data.shape_keys
        # 閉じ目の絵は旧キー単独だと96%近くまで顔の内側にある。
        # 新旧の線を重ねる前に、同じ最終面まで出す。始点・終点は元と同一。
        ob=obs[-1];keys=ob.data.shape_keys
        fix=keys.key_blocks.get('92_閉線の前出し')
        if fix is None:
            fix=ob.shape_key_add(name='92_閉線の前出し',from_mix=False)
            fix.value=0.
            for v,target in zip(fix.data,keys.key_blocks['まばたき'].data):v.co=target.co
            driver=fix.driver_add('value').driver
            for label,data in [('b',master),('q',keys)]:
                var=driver.variables.new();var.name=label;var.type='SINGLE_PROP'
                var.targets[0].id_type='KEY';var.targets[0].id=data
                var.targets[0].data_path=data.key_blocks['まばたき'].path_from_id('value')
            driver.expression='max(0,min(1,b/0.70)-q)'
        for ob,kind in zip(obs,('lid','crease','white','iris','closed')):
            material(ob,kind,side,box,master)
    print('92 両目の開口制限・閉線補正を設定')
build()

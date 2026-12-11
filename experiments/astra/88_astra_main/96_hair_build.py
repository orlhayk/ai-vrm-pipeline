"""HAIR_MODE='X' か 'Y'。Xは不透明な前髪、Yは髪に重なる目とまゆの暗線を14%で表示。"""
def hair96(mode):
    import bpy
    from mathutils import Matrix
    if mode not in ('X','Y'):raise ValueError(mode)
    scene=bpy.context.scene
    objects=bpy.data.objects
    hair=objects['C候補1 髪']
    body=objects['候補6 v3 段1 仕上げ直し']
    for side in 'LR':
        if not objects[f'目89_{side}_表情'].material_slots[0].material.get('96_段'):
            raise ValueError('先に96_eye_build.pyをexecしてください')
    for side,prefix in [('L','目87L_'),('R','目84_')]:
        for name in [prefix+k for k in ('黒目','白目','二重','まぶた')]+[prefix+'閉じ目' if side=='L' else '目85_閉じ目']:
            if not objects[name].material_slots[0].material.get('96_段'):raise ValueError('96材質の不足 '+name)
    scene['96_前髪Y']=int(mode=='Y')
    scene.update_tag()

    def controls(owner,prop,expr,viewport=False):
        d=owner.driver_add(prop).driver
        for v in list(d.variables):d.variables.remove(v)
        for name,kind,id_,path in [('y','SCENE',scene,'["96_前髪Y"]'),
                ('h','OBJECT',hair,'hide_viewport' if viewport else 'hide_render')]:
            v=d.variables.new();v.name=name;v.type='SINGLE_PROP'
            target=v.targets[0];target.id_type=kind;target.id=id_;target.data_path=path
        d.expression=expr

    def group(overlay):
        name='96_前髪への投影' if overlay else '96_毛先の境界'
        g=bpy.data.node_groups.get(name)
        if g and not g.get('96_所有'):raise ValueError(name)
        if g and g.get('96_済'):return g
        if not g:g=bpy.data.node_groups.new(name,'GeometryNodeTree')
        g['96_所有']=True
        g.nodes.clear();g.interface.clear()
        for io in ('INPUT','OUTPUT'):
            g.interface.new_socket(name='Geometry',in_out=io,socket_type='NodeSocketGeometry')
        def new(kind):
            node=g.nodes.new(kind);node.name='96_'+node.name
            return node
        def wire(val,sock):
            if isinstance(val,bpy.types.NodeSocket):g.links.new(val,sock)
            else:sock.default_value=val
        def vec(op,a,b=None):
            n=new('ShaderNodeVectorMath');n.operation=op;wire(a,n.inputs[0])
            if b is not None:wire(b,n.inputs['Scale'] if op=='SCALE' else n.inputs[1])
            return n.outputs[0]
        def scalar(op,a,b):
            n=new('ShaderNodeMath');n.operation=op;wire(a,n.inputs[0]);wire(b,n.inputs[1]);return n.outputs[0]
        def info(target):
            n=new('GeometryNodeObjectInfo');n.transform_space='RELATIVE';wire(target,n.inputs['Object'])
            return n
        geo=new('NodeGroupInput').outputs['Geometry'];pos=new('GeometryNodeInputPosition').outputs[0]
        cam=new('GeometryNodeInputActiveCamera').outputs[0];xf=info(cam)
        ci=new('GeometryNodeCameraInfo');wire(cam,ci.inputs['Camera'])
        def rotated(axis):
            n=new('FunctionNodeRotateVector');wire(axis,n.inputs['Vector']);wire(xf.outputs['Rotation'],n.inputs['Rotation'])
            return n.outputs['Vector']
        sw=new('GeometryNodeSwitch');sw.input_type='VECTOR'
        wire(ci.outputs['Is Orthographic'],sw.inputs['Switch'])
        wire(vec('NORMALIZE',vec('SUBTRACT',xf.outputs['Location'],pos)),sw.inputs['False'])
        wire(rotated((0,0,1)),sw.inputs['True'])
        direction=sw.outputs[0]; strands=info(hair).outputs['Geometry']
        def ray(target,source,limit,aim=None):
            n=new('GeometryNodeRaycast')
            wire(target,n.inputs['Target Geometry']);wire(source,n.inputs['Source Position'])
            wire(direction if aim is None else aim,n.inputs['Ray Direction']);wire(limit,n.inputs['Ray Length'])
            return n
        if overlay:
            # カメラ側から手前の髪表面を探す。髪裏や、目より後ろの髪へ転写しない。
            origin=vec('ADD',pos,vec('SCALE',direction,.13))
            hit=ray(strands,origin,.12999,vec('SCALE',direction,-1))
            distance=scalar('MULTIPLY',hit.outputs['Is Hit'],scalar('SUBTRACT',.13035,hit.outputs['Hit Distance']))
            # 手前の顔面や鼻に遮られた奥目を髪へ描かない。
            visible=ray(info(body).outputs['Geometry'],vec('ADD',pos,vec('SCALE',direction,.00025)),.12)
            coverage=scalar('MULTIPLY',hit.outputs['Is Hit'],scalar('SUBTRACT',1,visible.outputs['Is Hit']))
        else:
            # 毛先に隣接する半径0.55mmだけ線を弱め、束をまたぐ一本線の錯視を抑える。
            hits=[]
            for axis in ((.00055,0,0),(-.00055,0,0),(0,.00055,0),(0,-.00055,0)):
                hits.append(ray(strands,vec('ADD',pos,rotated(axis)),.10).outputs['Is Hit'])
            coverage=scalar('MULTIPLY',scalar('ADD',scalar('ADD',hits[0],hits[1]),scalar('ADD',hits[2],hits[3])),.25)
        store=new('GeometryNodeStoreNamedAttribute');store.data_type='FLOAT';store.domain='POINT'
        wire(geo,store.inputs['Geometry']);wire('96_毛束率',store.inputs['Name']);wire(coverage,store.inputs['Value'])
        geo=store.outputs['Geometry']
        if overlay:
            # 投影用の96コピーだけを髪の手前0.35mmに置く。
            move=new('GeometryNodeSetPosition');wire(geo,move.inputs['Geometry'])
            wire(vec('SCALE',direction,distance),move.inputs['Offset']);geo=move.outputs['Geometry']
        wire(geo,new('NodeGroupOutput').inputs['Geometry'])
        g['96_済']=True
        return g

    def modifier(ob,g):
        m=ob.modifiers.get(g.name) or ob.modifiers.new(g.name,'NODES')
        m.node_group=g
    def newmat(name,src):
        m=bpy.data.materials.get(name)
        if m and m.get('96_由来')!=src:raise ValueError(name)
        if not m:
            m=src.copy();m.name=name;m['96_由来']=src
        return m
    def setup(mat,role,overlay):
        t=mat.node_tree
        tag='96_線を髪に透かす' if overlay else '96_毛先との間'
        if t.nodes.get(tag):return
        def n(kind):
            node=t.nodes.new(kind);node.name='96_'+node.name
            return node
        def wire(val,sock):
            if isinstance(val,bpy.types.NodeSocket):t.links.new(val,sock)
            else:sock.default_value=val
        def mathn(op,a,b):
            k=n('ShaderNodeMath');k.operation=op;wire(a,k.inputs[0]);wire(b,k.inputs[1]);return k.outputs[0]
        def select(a,b,which):
            k=n('ShaderNodeMixRGB');wire(which,k.inputs[0]);wire(a,k.inputs[1]);wire(b,k.inputs[2]);return k.outputs[0]
        port=next(k for k in t.nodes if k.type=='OUTPUT_MATERIAL' and k.is_active_output).inputs['Surface']
        source=port.links[0].from_socket
        a=n('ShaderNodeAttribute');a.attribute_name='96_毛束率'
        tr=n('ShaderNodeBsdfTransparent').outputs[0]
        mix=n('ShaderNodeMixShader')
        if overlay:
            if role=='表情':
                choice=t.nodes['94_一つの表情'].outputs[0]
                for i,ch in enumerate(('じと目','笑い目','おどろき','まばたき')):
                    tex=t.nodes['94_'+ch+'一枚絵'].outputs
                    if i==0:color,alpha=tex['Color'],tex['Alpha']
                    else:
                        w=mathn('COMPARE',choice,i)
                        color=select(color,tex['Color'],w);alpha=select(alpha,tex['Alpha'],w)
            else:
                from pathlib import Path
                def lookup(end):
                    k,=[k for k in t.nodes if k.type=='TEX_IMAGE' and k.image and Path(k.image.filepath).stem.endswith(end)]
                    return k.outputs['Color']
                color,alpha=lookup('_rgb'),lookup('_mask')
            # 色は採用絵そのもの。肌と白目は除外して髪色を保つ。
            lum=n('ShaderNodeRGBToBW');wire(color,lum.inputs[0])
            dark=n('ShaderNodeMapRange');dark.clamp=True
            wire(lum.outputs[0],dark.inputs['Value'])
            for p,v in [('From Min',.06),('From Max',.28),('To Min',1.),('To Max',0.)]:wire(v,dark.inputs[p])
            alpha=mathn('MULTIPLY',mathn('MULTIPLY',alpha,dark.outputs[0]),mathn('MULTIPLY',a.outputs['Fac'],.14))
            em=n('ShaderNodeEmission');wire(color,em.inputs[0])
            wire(alpha,mix.inputs[0]);wire(tr,mix.inputs[1]);wire(em.outputs[0],mix.inputs[2])
        else:
            val=n('ShaderNodeValue').outputs[0];controls(val,'default_value','0.8*(1-y)*(1-h)')
            wire(mathn('MULTIPLY',val,a.outputs['Fac']),mix.inputs[0]);wire(source,mix.inputs[1]);wire(tr,mix.inputs[2])
        wire(mix.outputs[0],port);mix.name=tag
    gx,gy=group(False),group(True)
    for s,prefix in [('L','目87L_'),('R','目84_')]:
        members=[('表情',f'目89_{s}_表情'),('まゆ','まゆ87_'+s),('閉じ目',prefix+'閉じ目' if s=='L' else '目85_閉じ目')]
        members += [(k,prefix+k) for k in ('まぶた','二重','黒目','白目')]
        for role,name in members:
            ob=objects[name];slot=ob.material_slots[0];mat=slot.material
            if role=='まゆ':
                base=mat.get('96_由来') or mat
                mat=newmat('96_'+s+'_まゆ',base)
                slot.link='OBJECT';slot.material=mat
            if role in ('表情','まゆ'):
                n='96_透け_'+s+'_'+role
                ghost=objects.get(n)
                if ghost and ghost.get('96_参照')!=ob:raise ValueError(n)
                if not ghost:
                    ghost=objects.new(n,ob.data);scene.collection.objects.link(ghost)
                    ghost['96_参照']=ob;ghost.parent=ob;ghost.matrix_parent_inverse=Matrix.Identity(4)
                    ghost.visible_shadow=False
                copy=newmat(n+'_材質',mat)
                setup(copy,role,True)
                ghost.material_slots[0].link='OBJECT';ghost.material_slots[0].material=copy
                modifier(ghost,gy)
                controls(ghost,'hide_render','(not y) or h')
                controls(ghost,'hide_viewport','(not y) or h',True)
            setup(mat,role,False)
            modifier(ob,gx)
    bpy.context.view_layer.update()
    print('96 前髪',mode,'X 毛先0.55mm / Y 線14%')
hair96(locals().get('HAIR_MODE','X'))

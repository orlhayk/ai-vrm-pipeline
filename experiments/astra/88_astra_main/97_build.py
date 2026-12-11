"""kouho6_94.blend。既存キーの値で97の段を選ぶ。材質はオブジェクト側に複製。"""
def build97():
    from pathlib import Path
    import bpy
    folder=Path('./work/mcp_workspace/88_astra_main/97_素材')
    q='(b+(1-b)*(.52*j if j>=w else -.24*min(1,3*w)))'
    active=('1 if b<1 and ((max(j,s,w)>0 and (b>0 or (max(j,s)>0 and max(j,s)<1) '
            'or (w>0 and w<1/3) or (j>0)+(s>0)+(w>0)>1)) or (max(j,s,w)==0 and b>.5)) else 0')
    bank=f'1 if s>0 and s>=max(j,w) else (2 if {q}<0 else (0 if j>0 and j>=w and {q}<=.52 else 3))'
    rules={'中間の所有権':active,'一つの表情':bank,'じと目の位置':f'min(1,max(0,{q}/.52))',
           'おどろきの位置':f'min(1,max(0,-{q}/.24))','笑い目の位置':'b+(1-b)*s',
           '笑いと閉じ目の比率':'b/max(.000001,b+(1-b)*s)','まばたきの位置':f'min(1,max(0,{q}))'}
    mats=[]
    for side,prefix in [('L','目87L_'),('R','目84_')]:
        names={k:prefix+k for k in ('二重','黒目','白目','まぶた')}
        names.update(表情=f'目89_{side}_表情',閉じ目=prefix+'閉じ目' if side=='L' else '目85_閉じ目')
        for role,name in names.items():
            ob=bpy.data.objects[name]
            slot=ob.material_slots[0]
            base=bpy.data.materials.get(f'94_{side}_{role}')
            if not base or not base.get('94_版'):raise ValueError('依頼94の材質が必要 '+name)
            current=slot.material
            if current!=base and current.get('97_元材質')!=base:raise ValueError('想定外の材質 '+name)
            dest=f'97_{side}_{role}'
            mat=bpy.data.materials.get(dest)
            if mat and mat.get('97_元材質')!=base:raise ValueError(dest)
            if not mat:
                mat=base.copy();mat.name=dest;mat['97_元材質']=base
            t=mat.node_tree
            for key,formula in rules.items():
                if role!='表情' and key!='中間の所有権':continue
                path=t.nodes['94_'+key].outputs[0].path_from_id('default_value')
                fc=next(f for f in t.animation_data.drivers if f.data_path==path)
                fc.driver.expression=formula
                assert fc.driver.expression==formula
            def texture(node,file,mask=False):
                if file in ('じと目',side+'_上まぶた'):
                    path=folder.parent/'96_素材'/('96_'+file+'.png')
                else:path=folder/('97_'+file+'.png')
                if not path.is_file():raise FileNotFoundError(path)
                im=bpy.data.images.load(str(path),check_existing=True)
                if mask:im.colorspace_settings.name='Non-Color'
                node.image=im
            if role=='表情':
                for n in ('じと目','笑い目','まばたき'):
                    texture(t.nodes['94_'+n+'一枚絵'],n+side if n=='まばたき' else n)
                    t.nodes['94_'+n+'の段'].inputs[1].default_value=60.
                texture(t.nodes['94_笑いと閉じ目の線心差'],'笑閉位置'+side,True)
            if role=='まぶた':
                node,=[n for n in t.nodes if n.type=='TEX_IMAGE' and n.image and
                       Path(n.image.filepath).name in (side+'_lid_skin92.png',f'96_{side}_上まぶた.png')]
                texture(node,side+'_上まぶた')
            mat['97_段']=True
            mats.append((slot,mat))
    for slot,mat in mats:
        slot.link='OBJECT';slot.material=mat
    bpy.context.view_layer.update()
    print('97 目の途中・まぶた　左右12材質')

def install_edge(scene):
    """採用済みXの0.55mm範囲。画像参照レイヤーの眼は完全な状態で読む。"""
    import bpy
    hair=bpy.data.objects['C候補1 髪']
    name='97_Xの毛先'
    g=bpy.data.node_groups.get(name)
    if g and not g.get('97_所有'):raise ValueError(name)
    if not g:g=bpy.data.node_groups.new(name,'GeometryNodeTree');g['97_所有']=True
    if not g.get('97_完成'):
        g.nodes.clear();g.interface.clear()
        for io in ('INPUT','OUTPUT'):g.interface.new_socket(name='Geometry',in_out=io,socket_type='NodeSocketGeometry')
        def n(kind):
            k=g.nodes.new(kind);k.name='97_'+k.name;return k
        def put(a,sock):
            if isinstance(a,bpy.types.NodeSocket):g.links.new(a,sock)
            else:sock.default_value=a
        def vec(op,a,b=None):
            k=n('ShaderNodeVectorMath');k.operation=op;put(a,k.inputs[0])
            if b is not None:put(b,k.inputs[1])
            return k.outputs[0]
        def mathn(op,a,b):
            k=n('ShaderNodeMath');k.operation=op;put(a,k.inputs[0]);put(b,k.inputs[1]);return k.outputs[0]
        def obj(target):
            k=n('GeometryNodeObjectInfo');k.transform_space='RELATIVE';put(target,k.inputs['Object']);return k
        geo=n('NodeGroupInput').outputs['Geometry'];p=n('GeometryNodeInputPosition').outputs[0]
        cam=n('GeometryNodeInputActiveCamera').outputs[0];xf=obj(cam)
        ci=n('GeometryNodeCameraInfo');put(cam,ci.inputs['Camera'])
        def rotate(v):
            k=n('FunctionNodeRotateVector');put(v,k.inputs['Vector']);put(xf.outputs['Rotation'],k.inputs['Rotation']);return k.outputs[0]
        sw=n('GeometryNodeSwitch');sw.input_type='VECTOR'
        put(ci.outputs['Is Orthographic'],sw.inputs['Switch'])
        put(vec('NORMALIZE',vec('SUBTRACT',xf.outputs['Location'],p)),sw.inputs['False'])
        put(rotate((0,0,1)),sw.inputs['True'])
        h=obj(hair).outputs['Geometry'];hits=[]
        for off in ((.00055,0,0),(-.00055,0,0),(0,.00055,0),(0,-.00055,0)):
            ray=n('GeometryNodeRaycast');put(h,ray.inputs['Target Geometry'])
            put(vec('ADD',p,rotate(off)),ray.inputs['Source Position']);put(sw.outputs[0],ray.inputs['Ray Direction'])
            put(.10,ray.inputs['Ray Length']);hits.append(ray.outputs['Is Hit'])
        total=mathn('ADD',mathn('ADD',*hits[:2]),mathn('ADD',*hits[2:]))
        store=n('GeometryNodeStoreNamedAttribute');store.data_type='FLOAT';store.domain='POINT'
        put('97_毛束率',store.inputs['Name']);put(geo,store.inputs['Geometry']);put(mathn('MULTIPLY',total,.25),store.inputs['Value'])
        put(store.outputs['Geometry'],n('NodeGroupOutput').inputs['Geometry']);g['97_完成']=True
    for side,prefix in [('L','目87L_'),('R','目84_')]:
        names=[prefix+k for k in ('まぶた','二重','白目','黒目')]+['目89_'+side+'_表情',
            prefix+'閉じ目' if side=='L' else '目85_閉じ目','まゆ87_'+side]
        for label in names:
            ob=bpy.data.objects[label];slot=ob.material_slots[0];mat=slot.material
            if label.startswith('まゆ'):mat=copy_slot(slot,'97_'+label)
            elif not mat.get('97_段'):raise ValueError(label)
            t=mat.node_tree;mod=ob.modifiers.get(name) or ob.modifiers.new(name,'NODES');mod.node_group=g
            if t.nodes.get('97_Xの毛先'):continue
            out=next(k for k in t.nodes if k.type=='OUTPUT_MATERIAL' and k.is_active_output).inputs['Surface']
            original=out.links[0].from_socket
            new=t.nodes.new;link=t.links.new
            att=new('ShaderNodeAttribute');att.attribute_name='97_毛束率'
            ref=new('ShaderNodeAttribute');ref.attribute_type='VIEW_LAYER';ref.attribute_name='97_髪なし参照'
            inv=new('ShaderNodeMath');inv.operation='SUBTRACT';inv.inputs[0].default_value=1;link(ref.outputs['Fac'],inv.inputs[1])
            mask=new('ShaderNodeMath');mask.operation='MULTIPLY';link(att.outputs['Fac'],mask.inputs[0]);link(inv.outputs[0],mask.inputs[1])
            gain=new('ShaderNodeMath');gain.operation='MULTIPLY';link(mask.outputs[0],gain.inputs[0])
            d=gain.inputs[1].driver_add('default_value').driver;v=d.variables.new();v.name='h';v.type='SINGLE_PROP'
            v.targets[0].id=hair;v.targets[0].data_path='hide_render';d.expression='0.8*(1-h)'
            gate=new('ShaderNodeMixShader');link(gain.outputs[0],gate.inputs[0]);link(original,gate.inputs[1])
            link(new('ShaderNodeBsdfTransparent').outputs[0],gate.inputs[2]);link(gate.outputs[0],out);gate.name='97_Xの毛先'

def copy_slot(slot,name):
    import bpy
    cur=slot.material
    source=cur.get('97_複製元') or cur
    mat=bpy.data.materials.get(name)
    if mat and mat.get('97_複製元')!=source:raise ValueError(name)
    if not mat:mat=source.copy();mat.name=name;mat['97_複製元']=source
    slot.link='OBJECT';slot.material=mat
    return mat

def install_y(scene):
    import bpy
    title='97_前髪の比較合成'
    if scene.compositing_node_group and scene.compositing_node_group.name!=title:
        raise ValueError('正本94のコンポジター状態を確認してください')
    beauty=scene.view_layers['ViewLayer'];hair=bpy.data.objects['C候補1 髪']
    # 正本の髪はScene Collection直下。物体を同じ親の子コレクションにまとめる。
    # これで同じシーン・同じカメラで髪の有無だけを変えられる。
    hc=bpy.data.collections.get('97_前髪')
    if hc and not hc.get('97_所有'):raise ValueError(hc.name)
    if not hc:hc=bpy.data.collections.new('97_前髪');hc['97_所有']=True
    if hc.name not in scene.collection.children:scene.collection.children.link(hc)
    if any(c!=scene.collection and c!=hc for c in hair.users_collection):raise ValueError('想定外の髪所属')
    if hair.name not in hc.objects:hc.objects.link(hair)
    if hair.name in scene.collection.objects:scene.collection.objects.unlink(hair)
    aov_name='97_HairCoverage'
    aov=beauty.aovs.get(aov_name) or beauty.aovs.add();aov.name=aov_name;aov.type='VALUE'
    for i,slot in enumerate(hair.material_slots):
        m=copy_slot(slot,'97_前髪材質_'+str(i));t=m.node_tree
        if not t.nodes.get(aov_name):
            k=t.nodes.new('ShaderNodeOutputAOV');k.name=aov_name;k.aov_name=aov_name;k.inputs['Value'].default_value=1.
    collections=('目の試作_84','目の試作_87L','まゆの試作_87')
    for label,bare in [('97_髪なし',False),('97_素肌',True)]:
        vl=scene.view_layers.get(label) or scene.view_layers.new(label)
        vl['97_髪なし参照']=1.;vl.layer_collection.children[hc.name].exclude=True
        for key in collections:vl.layer_collection.children[key].exclude=bare
        vl.update_render_passes()
    beauty.update_render_passes()
    bpy.context.view_layer.update()
    t=bpy.data.node_groups.get(title)
    if t and not t.get('97_所有'):raise ValueError(title)
    if not t:t=bpy.data.node_groups.new(title,'CompositorNodeTree');t['97_所有']=True
    scene.compositing_node_group=t
    if t.get('97_完成'):return
    t.nodes.clear();t.interface.clear()
    t.interface.new_socket(name='Image',in_out='OUTPUT',socket_type='NodeSocketColor')
    def new(*kinds):
        for kind in kinds:
            try:return t.nodes.new(kind)
            except RuntimeError:pass
        raise RuntimeError(str(kinds))
    def put(a,s):
        if isinstance(a,bpy.types.NodeSocket):t.links.new(a,s)
        else:s.default_value=a
    def mathn(op,a,b,clamp=False):
        k=new('ShaderNodeMath','CompositorNodeMath');k.operation=op;k.use_clamp=clamp
        put(a,k.inputs[0]);put(b,k.inputs[1]);return k.outputs[0]
    def layer(name):
        k=new('CompositorNodeRLayers');k.scene=scene;k.layer=name;return k
    def lum(socket):
        k=new('ShaderNodeRGBToBW','CompositorNodeRGBToBW');put(socket,k.inputs[0]);return k.outputs[0]
    base=layer(beauty.name);hairless=layer('97_髪なし').outputs['Image']
    skin=layer('97_素肌').outputs['Image']
    # 各入力は同一姿勢。髪が最前の実画素、かつ髪なしで肌より暗い目眉だけ。
    f=lum(hairless)
    ink=mathn('MULTIPLY',mathn('SUBTRACT',mathn('SUBTRACT',lum(skin),f),.025),8,True)
    dark=mathn('MULTIPLY',mathn('SUBTRACT',.36,f),10,True)
    hairmask=base.outputs.get(aov_name)
    if hairmask is None:raise RuntimeError('髪AOVを取得できません '+aov_name)
    fac=mathn('MULTIPLY',mathn('MULTIPLY',ink,dark),mathn('MULTIPLY',hairmask,1,True))
    fac=mathn('MINIMUM',.14,mathn('MULTIPLY',fac,.14))
    mix=new('ShaderNodeMix','CompositorNodeMixRGB')
    if mix.bl_idname=='ShaderNodeMix':
        mix.data_type='RGBA';mix.blend_type='MIX'
        def port(name):
            return next(s for s in mix.inputs if s.enabled and s.name==name)
        put(fac,port('Factor'));put(base.outputs['Image'],port('A'));put(hairless,port('B'))
        result=next(o for o in mix.outputs if o.enabled and o.type=='RGBA')
    else:
        mix.blend_type='MIX';put(fac,mix.inputs[0]);put(base.outputs['Image'],mix.inputs[1]);put(hairless,mix.inputs[2])
        result=mix.outputs[0]
    put(result,new('NodeGroupOutput').inputs['Image']);t['97_完成']=True

def set_mode(scene,mode):
    if mode not in ('X','Y'):raise ValueError(mode)
    enable=mode=='Y'
    for name in ('97_髪なし','97_素肌'):
        layer=scene.view_layers.get(name)
        if layer:layer.use=enable
        elif enable:raise ValueError('97の参照レイヤーがありません')
    scene.render.use_compositing=enable
    scene.render.use_single_layer=False if enable else bool(scene.get('97_元の単層撮影',False))
    scene['97_前髪案']=mode;scene.update_tag()

def install97(mode):
    import bpy
    scene=bpy.context.scene
    if mode not in ('X','Y'):raise ValueError(mode)
    if '97_元の単層撮影' not in scene:scene['97_元の単層撮影']=bool(scene.render.use_single_layer)
    build97();install_edge(scene)
    try:install_y(scene)
    except (RuntimeError,KeyError,ValueError,AttributeError,TypeError,StopIteration) as e:
        set_mode(scene,'X')
        reason=f'{type(e).__name__}: {e}'
        print('97 Xを適用。Yの初期化は未成立',reason)
        return reason
    set_mode(scene,mode)
    bpy.context.view_layer.update()
    print('97 目・前髪を適用',mode)
    return ''

if globals().get('__name__')!='_97_library':install97(locals().get('HAIR_MODE','X'))

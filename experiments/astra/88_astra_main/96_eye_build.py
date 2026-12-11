"""kouho6_94.blend。既存キーの値で96の段を選ぶ。材質はオブジェクト側に複製。"""
def build96():
    from pathlib import Path
    import bpy
    folder=Path('./work/mcp_workspace/88_astra_main/96_素材')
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
            if current!=base and current.get('96_元材質')!=base:raise ValueError('想定外の材質 '+name)
            dest=f'96_{side}_{role}'
            mat=bpy.data.materials.get(dest)
            if mat and mat.get('96_元材質')!=base:raise ValueError(dest)
            if not mat:
                mat=base.copy();mat.name=dest;mat['96_元材質']=base
            t=mat.node_tree
            for key,formula in rules.items():
                if role!='表情' and key!='中間の所有権':continue
                path=t.nodes['94_'+key].outputs[0].path_from_id('default_value')
                fc=next(f for f in t.animation_data.drivers if f.data_path==path)
                fc.driver.expression=formula
                assert fc.driver.expression==formula
            def texture(node,file,mask=False):
                path=folder/('96_'+file+'.png')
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
            mat['96_段']=True
            mats.append((slot,mat))
    for slot,mat in mats:
        slot.link='OBJECT';slot.material=mat
    bpy.context.view_layer.update()
    print('96 目の途中・まぶた　左右12材質')
build96()

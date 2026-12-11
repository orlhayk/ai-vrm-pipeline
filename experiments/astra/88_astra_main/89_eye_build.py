"""採用済みの88開眼・まばたきを保ち、3表情用の曲面を片側1枚追加。"""
def build():
    import bpy,runpy
    c=runpy.run_path('./work/mcp_workspace/88_astra_main/89_common.py')
    lib=c['old'];face=lib['Face']()
    labels={'笑い目':'smileeye','じと目':'jito','おどろき':'wide'}
    for side,folder,filename,names in [
        ('R','84_eye','eye84_curves.json',['目84_まぶた','目84_白目','目84_黒目','目84_二重','目85_閉じ目']),
        ('L','87_eyeL','curves.json',['目87L_'+k for k in ('まぶた','白目','黒目','二重','閉じ目')])]:
        box=lib['data'](c['ROOT']/'入力'/folder/filename)['box']
        x0,y0,x1,y1=box
        xs=range(x0+2,x1,2) if side=='R' else range(x1-2,x0,-2)
        grid=[[(x,y) for x in xs] for y in range(y0+1,y1,2)]
        name='目89_'+side+'_表情'
        # 交差のない2つの近接曲面。表示をalphaで制御し、待機面の飛び出しを防ぐ。
        ob,idx=lib['make_layer'](face,name,grid,box,.00070,extend=True)
        for label in labels:lib['key'](face,ob,idx,label,grid,.00095)
        keys=ob.data.shape_keys
        blink=bpy.data.objects[names[0]].data.shape_keys
        art=c['art_material']('色89_'+name,ob.data.uv_layers.active.name,
                              {k:v+'_'+side for k,v in labels.items()},keys,blink)
        ob.data.materials.append(art)
        c['install']([(name,ob)],'目の試作_84' if side=='R' else '目の試作_87L')
        # 透明係数の既存リンクは丸ごと保持。再実行時は同じゲートのドライバーだけ繋ぎ直す。
        for oldname in names:
            tree=bpy.data.objects[oldname].data.materials[0].node_tree
            gate=tree.nodes.get('89_表情中の元絵')
            if gate is None:
                out=next(n for n in tree.nodes if n.type=='OUTPUT_MATERIAL' and n.is_active_output)
                sock=out.inputs['Surface'];src=sock.links[0].from_socket
                gate=tree.nodes.new('ShaderNodeMixShader');gate.name='89_表情中の元絵'
                tr=tree.nodes.new('ShaderNodeBsdfTransparent');tr.name='89_元絵を隠す'
                tree.links.new(src,gate.inputs[1]);tree.links.new(tr.outputs[0],gate.inputs[2])
                tree.links.new(gate.outputs[0],sock)
            else:gate.inputs[0].driver_remove('default_value')
            vs={f'v{i}':(keys,label) for i,label in enumerate(labels)}
            vs['b']=(blink,'まばたき')
            c['drive'](gate.inputs[0],vs,'min(1,3*max(v0,v1,v2))*(1-b)')
build()

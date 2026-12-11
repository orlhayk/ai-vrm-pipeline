"""kouho6_87.blend を開いた司令役が exec(open(path).read()) で実行する。"""
def build_left_eye88():
    from pathlib import Path
    import runpy

    root = Path('./work/mcp_workspace/88_astra_main')
    lib = runpy.run_path(str(root/'88_face_common.py'))
    work = root/'入力'/'87_eyeL'
    curve = lib['data'](work/'curves.json')
    box = curve['box']
    lid_grid,rect = lib['left_grids'](curve,lib['data'](work/'closed.json')['line'])
    yt,yb = box[1]+1,box[3]-1
    face = lib['Face']()
    layers = []
    def layer(part, filename, reference, grid, offset, extend=False):
        name = '目87L_'+part
        ob,idx = lib['make_layer'](face,name,grid,box,offset,extend=extend)
        path = root/'eye88_L_iris.png' if filename == 'iris' else work/('eye87L_'+filename+'.png')
        lib['material'](ob,path,reference,'色88_'+name)
        layers.append((name,ob))
        return ob,idx

    opened = lid_grid(0)
    lid, idx = layer('まぶた','lid','目84_まぶた',opened,0.00045,True)
    # 開・閉の端点を結ぶ直線は局所的に頬／白目の中を通り得る。
    # 中間3姿勢の実投影と直線補間の差だけを補正。主キーは従来どおり1本。
    def blink_projection(ob, indices, depth0, depth1, row_count, extend=False):
        from mathutils import Vector
        base = ob.shape_key_add(name='Basis', from_mix=False)
        base.value = 0
        main = ob.shape_key_add(name='まばたき', from_mix=False)
        main.value = 0
        misses = []
        def projected(t):
            points = {}
            missing = 0
            for j,row in enumerate(lid_grid(t)[:row_count]):
                for i,(x,y) in enumerate(row):
                    if (j,i) not in indices:
                        continue
                    v = face.point(x,y,(1-t)*depth0+t*depth1)
                    if v is None and extend and (j,i-1) in points and (j,i-3) in points:
                        b,a = points[j,i-1],points[j,i-3]
                        v = b + (b-a)*0.3
                    if v is None:
                        missing += 1
                        v = base.data[indices[j,i]].co + Vector((.004,.006,0))*t
                    points[j,i] = v
            misses.append(missing)
            return points

        for k,v in projected(1).items():
            main.data[indices[k]].co = v
        for t in (.25,.5,.75):
            block = ob.shape_key_add(name=f'曲面補正_{int(t*100)}', from_mix=False)
            block.value = 0
            for k,v in projected(t).items():
                vi = indices[k]
                rest = base.data[vi].co
                block.data[vi].co = rest + (v-rest.lerp(main.data[vi].co,t))
            drive(block,'value',ob.data.shape_keys, f'max(0,1-4*abs(b-{t}))')
        ob['曲面補正_投影補間不能頂点数_100_25_50_75'] = misses

    def drive(owner,prop,keys,expr):
        driver = owner.driver_add(prop).driver
        var = driver.variables.new()
        var.name = 'b'
        var.type = 'SINGLE_PROP'
        var.targets[0].id_type = 'KEY'
        var.targets[0].id = keys
        var.targets[0].data_path = 'key_blocks["まばたき"].value'
        driver.expression = expr

    blink_projection(lid,idx,.00045,.00045,len(opened),True)
    crease,idx = layer('二重','crease','目84_二重',opened[:19],0.00055)
    blink_projection(crease,idx,.00055,.00042,19)

    layer('白目','sclera','目84_白目',rect(572,752,500,590,3),0.00015)
    gc = rect(546,785,yt,yb,3)
    closed_ob,idx = layer('閉じ目','closed','目85_閉じ目',gc,-0.008)
    lib['key'](face,closed_ob,idx,'まばたき',gc,0.0007)

    i0,j0,i1,j1 = curve['iris']
    ir = (1023-i1-6,1023-i0+6,j0-curve['iris_ext']-4,j1+6,2.5)
    iris,idx = layer('黒目','iris','目84_黒目',rect(*ir),0.0003)
    for suffix,dx,dy in [('内',0.00192,0),('外',-0.0032,0),('上',0,-0.0015),('下',0,0.0015)]:
        grid = rect(*ir,dx=dx/lib['PXM'],dy=dy/lib['PZM'])
        lib['key'](face,iris,idx,'視線_'+suffix,grid,0.0003)

    # 旧閉じ目は全面の肌つき。頭内の待機中に一部が飛び出すと半目にも肌が乗る。
    # 完全に閉じた時は、目尻の投影外にある旧まつ毛／二重も透明にする。
    for name,ob in layers:
        tree = ob.data.materials[0].node_tree
        shader, = [n for n in tree.nodes if n.type=='MIX_SHADER']
        fac = shader.inputs[0]
        alpha = fac.links[0].from_socket
        gate = tree.nodes.new('ShaderNodeMath')
        gate.operation = 'MULTIPLY'
        tree.links.new(alpha,gate.inputs[0])
        tree.links.new(gate.outputs[0],fac)
        w = 'min(1,max(0,(b-0.96)/0.04))'
        drive(gate.inputs[1],'default_value',lid.data.shape_keys,w if ob==closed_ob else '1-'+w)

    lib['install'](layers,'目の試作_87L')
    lib['use_clean_face']()
    print([(name,len(ob.data.vertices)) for name,ob in layers])


build_left_eye88()

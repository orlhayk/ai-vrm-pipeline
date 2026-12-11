"""kouho6_91.blend に92のビルドを適用してからexec。口・全表情・まばたきを同条件撮影。"""
def shot_plan():
    mouths = ('あ','い','う','え','お','にっこり')
    amounts = (0,.1,.2,.35,.5,.75,1)
    poses = {
        '中立': {}, 'まばたき0.5': {'まばたき':.5}, '閉': {'まばたき':1},
        '喜': {'笑い目':1, 'にっこり':1, 'まゆ_上げ':1},
        '怒': {'まゆ_怒り':1, 'じと目':.5, 'い':1},
        '哀': {'まゆ_困り':1, 'まばたき':.3, 'お':.4},
        '驚': {'おどろき':1, 'まゆ_上げ':1, 'あ':1},
    }
    poses.update({name:{name:1} for name in (*mouths,'笑い目','じと目','おどろき','視線_上','視線_下')})
    # Rはワールド+X。正面カメラで同じ方向を見るように左右で内/外を組み合わせる。
    poses['視線_画面左'] = {'目84_黒目/視線_内':1,'目87L_黒目/視線_外':1}
    poses['視線_画面右'] = {'目84_黒目/視線_外':1,'目87L_黒目/視線_内':1}
    shots=[]
    def add(section,row,col,filename,frame,view,hair,pose):
        shots.append(dict(section=section,row=row,col=col,file=filename+'.png',frame=frame,
                          view=view,hair=hair,pose={n:v for n,v in pose.items() if v}))
    for view in ('正面','45度'):
        for mouth in mouths:
            for t in amounts:
                add('口の途中・'+view,mouth,f'{t:g}',f'口_{view}_{mouth}_{round(100*t):03d}',
                    '口',view,False,{mouth:t})
    for name,pose in poses.items():
        for hair in (False,True):
            for view in ('正面','45度','真横'):
                h='髪あり' if hair else '髪なし'
                add('顔全体',name,h+'・'+view,f'顔_{h}_{view}_{name}','顔',view,hair,pose)
    for label,pose in [('あ＋い',{'あ':.5,'い':.5}),('にっこり＋あ',{'にっこり':.5,'あ':.5})]:
        for view in ('正面','45度'):
            add('混合・各0.5',label,view,f'混合_{view}_{label}','口',view,False,pose)
    for eye in ('左目','右目'):
        for view in ('正面','45度'):
            for t in (.45,.96,.98,1):
                add('まばたきの寄り',eye+'・'+view,f'{t:g}',f'{eye}_{view}_閉{round(100*t):03d}',
                    eye,view,False,{'まばたき':t})
    if len(shots)!=224 or len({s['file'] for s in shots})!=len(shots):
        raise ValueError('撮影表の枚数またはファイル名が重複しています')
    return shots


def review_page(shots):
    from html import escape
    tables={}
    for shot in shots:
        table=tables.setdefault(shot['section'],{})
        table.setdefault(shot['row'],{})[shot['col']]=shot['file']
    page=['<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>候補6　依頼92の撮影</title>',
          '<style>body{max-width:1800px;margin:auto;padding:1em;font:16px/1.4 system-ui,sans-serif;background:#fffaf6;color:#302925}nav a{margin-right:1em}a{color:#704632}table{border-collapse:collapse;width:100%;table-layout:fixed}th,td{padding:3px}th:first-child{width:7em}th{background:#fffaf6}thead{position:sticky;top:0}img{width:100%;height:auto;display:block}.wrap{overflow-x:auto}table{min-width:700px}h2{margin-top:2em}</style>',
          '<h1>候補6　口の途中と顔の表情</h1><nav>']
    for i,section in enumerate(tables):
        page.append(f'<a href="#s{i}">{escape(section)}</a>')
    page.append('<a href="キー実測.json">キー実測</a></nav>')
    for i,(section,rows) in enumerate(tables.items()):
        columns=list(next(iter(rows.values())))
        page.append(f'<h2 id="s{i}">{escape(section)}</h2><div class="wrap"><table><thead><tr><th>表情</th>')
        page.extend(f'<th>{escape(c)}</th>' for c in columns)
        page.append('</tr></thead><tbody>')
        for label,cells in rows.items():
            page.append(f'<tr><th scope="row">{escape(label)}</th>')
            for c in columns:
                file=escape(cells[c],quote=True)
                alt=escape(f'{section} {label} {c}',quote=True)
                page.append(f'<td><a href="{file}"><img loading="lazy" src="{file}" alt="{alt}"></a></td>')
            page.append('</tr>')
        page.append('</tbody></table></div>')
    page.append('</html>')
    return ''.join(page)


def shoot(shots, index_html):
    import json
    from pathlib import Path
    from shutil import copyfile
    from tempfile import TemporaryDirectory
    import bpy
    import numpy as np
    from mathutils import Vector

    root=Path('./work/mcp_workspace/88_astra_main')
    out=root/'92_shots'
    objects=bpy.data.objects
    mouth=objects['口86_絵']
    if not mouth.data.get('92口_SHA256'):
        raise ValueError('92_mouth_build.py を先にexecしてください')
    face_tex=bpy.data.materials['色_肌_顔'].node_tree.nodes['貼り_tex'].image
    if face_tex is None or Path(face_tex.filepath).name!='face92_clean.png':
        raise ValueError('92_skin_build.py を先にexecしてください')
    for name in ('目85_閉じ目','目87L_閉じ目'):
        if objects[name].data.shape_keys.key_blocks.get('92_閉線の前出し') is None:
            raise ValueError('92_blink_build.py を先にexecしてください')
    brows=[objects['まゆ87_'+s] for s in 'RL']
    gain={ob.name:float(ob.get('91_BROW_GAIN',1.0)) for ob in brows}
    if any(abs(g-1)>1e-6 for g in gain.values()):
        raise ValueError(f'まゆの採用倍率は1.0です。現在 {gain}')
    face_names=['目89_R_表情','目89_L_表情','目84_まぶた','目84_黒目','目84_二重','目85_閉じ目',
                '目87L_まぶた','目87L_黒目','目87L_二重','目87L_閉じ目']
    face_parts=[mouth,*brows,*[objects[n] for n in face_names]]
    # ビルドで92の補助面を加えた版でも、その面のドリブンキーを実測に含める。
    controlled={ob.name for ob in face_parts}
    face_parts.extend(ob for ob in objects if ob.name not in controlled and ob.type=='MESH' and
                      ob.name.startswith(('口92','目92','まゆ92')) and ob.data.shape_keys)
    channels={};saved=[];field={};inventory=[]
    def coords(key):
        values=np.empty(3*len(key.data),dtype=np.float32)
        key.data.foreach_get('co',values)
        return values.reshape(-1,3)
    for ob in face_parts:
        keys=ob.data.shape_keys
        if keys is None:continue
        paths={f.data_path for f in keys.animation_data.drivers} if keys.animation_data else set()
        matrix=np.asarray(ob.matrix_world.to_3x3(),dtype=np.float32)
        for k in keys.key_blocks[1:]:
            driven=k.path_from_id('value') in paths
            delta=(coords(k)-coords(k.relative_key))@matrix.T*1000
            lengths=np.linalg.norm(delta,axis=1)
            field.setdefault(ob.name,[]).append((k,delta))
            info={'物体':ob.name,'キー':k.name,'ドライバー':driven,
                  '最大mm':round(float(lengths.max()),4),'移動頂点数':int((lengths>.001).sum())}
            inventory.append(info)
            print(info)
            if not driven:
                saved.append((k,k.value))
                channels.setdefault(k.name,[]).append(k)
                channels[ob.name+'/'+k.name]=[k]
    expected=set().union(*(shot['pose'].keys() for shot in shots))
    missing=expected-channels.keys()
    if missing:raise ValueError(f'表情キーが不足しています {sorted(missing)}')

    def measure():
        result={}
        for name,items in field.items():
            changed=[(key,delta) for key,delta in items if not key.mute and abs(key.value)>1e-6]
            if not changed:continue
            displacement=np.zeros_like(changed[0][1])
            for key,delta in changed:displacement+=key.value*delta
            lengths=np.linalg.norm(displacement,axis=1)
            result[name]={'最大mm':round(float(lengths.max()),4),'移動頂点数':int((lengths>.001).sum()),
                          'キー値':{key.name:round(float(key.value),5) for key,_ in changed}}
        return result

    sc=bpy.context.scene
    render=sc.render
    fmt=render.image_settings
    hair=objects['C候補1 髪']
    ref=objects.get('cam84')
    previous=(sc.camera,render.resolution_x,render.resolution_y,render.resolution_percentage,
              render.filepath,render.use_file_extension,render.use_border,fmt.file_format,hair.hide_render,hair.hide_viewport)
    out.mkdir(exist_ok=True)
    optical=ref.data.copy() if ref else bpy.data.cameras.new('候補6撮影92')
    cam=objects.new('候補6撮影92',optical)
    sc.collection.objects.link(cam)
    optics={'顔':((0,-.075,1.43),.26),'口':((0,-.075,(1-736/1024+3.7467)/2.9124),.085),
            '左目':((-.047,-.075,1.447),.085),'右目':((.047,-.075,1.447),.085)}
    poses={}
    report={'案':'B','眉倍率':gain,'キー':inventory,'姿勢':poses,'写真':[]}
    try:
        sc.camera=cam
        optical.type='ORTHO';optical.clip_start=.01;optical.clip_end=5
        render.resolution_x,render.resolution_y,render.resolution_percentage=760,560,100
        render.use_border=False;render.use_file_extension=True;fmt.file_format='PNG'
        rendered={}
        with TemporaryDirectory(dir=out) as folder:
            stage=Path(folder)
            for shot in shots:
                pose=shot['pose'];frame=shot['frame'];view=shot['view']
                pose_id='・'.join(f'{n}={v:g}' for n,v in sorted(pose.items())) or '中立'
                signature=(frame,view,shot['hair'],pose_id)
                path=stage/shot['file']
                if signature in rendered:
                    # 口の0は6行で同じ。比較ページでは同じ画像を同じ位置に並べる。
                    copyfile(rendered[signature],path)
                else:
                    hair.hide_render=hair.hide_viewport=not shot['hair']
                    for key,_ in saved:key.value=0
                    for channel,value in pose.items():
                        for key in channels[channel]:key.value=value
                    center,scale=optics[frame];optical.ortho_scale=scale
                    side=-1 if frame=='左目' else 1
                    angles={'正面':(0,-1,0),'45度':(side,-1,0),'真横':(side,0,0)}
                    direction=Vector(angles[view]).normalized()
                    cam.location=Vector(center)+direction
                    cam.rotation_euler=(-direction).to_track_quat('-Z','Y').to_euler()
                    bpy.context.view_layer.update()
                    if pose_id not in poses:
                        measured=measure()
                        poses[pose_id]={'指定キー':pose,'物体別':measured}
                        print(pose_id,'最大mm',{n:r['最大mm'] for n,r in measured.items()})
                    render.filepath=str(path)
                    bpy.ops.render.render(write_still=True)
                    if not path.is_file() or not path.stat().st_size:raise IOError(path)
                    rendered[signature]=path
                report['写真'].append({'ファイル':shot['file'],'姿勢':pose_id,'画角':frame,'向き':view,'髪あり':shot['hair']})
            report['枚数']=len(shots);report['レンダー回数']=len(rendered)
            (stage/'キー実測.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
            (stage/'一覧.html').write_text(index_html,encoding='utf-8')
            for name in [*[s['file'] for s in shots],'キー実測.json','一覧.html']:
                (stage/name).replace(out/name)
    finally:
        for k,value in saved:k.value=value
        (sc.camera,render.resolution_x,render.resolution_y,render.resolution_percentage,
         render.filepath,render.use_file_extension,render.use_border,fmt.file_format,hair.hide_render,hair.hide_viewport)=previous
        objects.remove(cam,do_unlink=True)
        bpy.data.cameras.remove(optical)
        bpy.context.view_layer.update()
    print('依頼92',len(shots),'枚',out/'一覧.html')

plan92=shot_plan()
shoot(plan92,review_page(plan92))

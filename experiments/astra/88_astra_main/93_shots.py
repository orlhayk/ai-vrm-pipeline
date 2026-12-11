"""現在適用された93の案を撮影。3案そろったら同条件の写真を横に並べる。"""
def shoot93(requested):
    import bpy,json
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from shutil import copyfile
    from mathutils import Vector
    root=Path('./work/mcp_workspace/88_astra_main')
    objects=bpy.data.objects
    eyes=['目89_L_表情','目89_R_表情']
    marks=[]
    for name in (*eyes,'目84_二重','目87L_二重'):
        mat=objects[name].material_slots[0].material
        marks.append((mat.get('93_じと目案'),mat.get('93_半目案')))
    variant,blink=marks[0]
    if (len(set(marks))!=1 or variant not in ('A','B','C') or blink not in ('A','B','C')
            or requested not in (None,variant)):
        raise ValueError('撮影指定と適用中の案を確認してください。先に93_crease_build.pyをexecします。')
    out=root/f'93_shots_{variant}';out.mkdir(exist_ok=True)
    poses={'中立':{},'じと目':{'じと目':1},'怒':{'じと目':.5,'まゆ_怒り':1,'い':1},
           '哀':{'まばたき':.3,'まゆ_困り':1,'お':.4}}
    for key,values in [('まばたき',(.3,.5,.7)),('じと目',(.3,.6,1.))]:
        poses.update({f'{key}{v:.1f}':{key:v} for v in values})
    names=['口86_絵','まゆ87_L','まゆ87_R',*eyes,'目84_まぶた','目84_黒目','目84_二重','目85_閉じ目',
           '目87L_まぶた','目87L_黒目','目87L_二重','目87L_閉じ目']
    saved=[];groups={}
    for name in names:
        ob=objects[name];keys=ob.data.shape_keys
        if not keys:continue
        driven={f.data_path for f in keys.animation_data.drivers} if keys.animation_data else set()
        for k in keys.key_blocks[1:]:
            if k.path_from_id('value') in driven:continue
            saved.append((k,k.value));groups.setdefault(k.name,[]).append(k)
    missing=set().union(*(p.keys() for p in poses.values()))-groups.keys()
    if missing:raise ValueError(f'表情キーが見つかりません {missing}')
    scene=bpy.context.scene;r=scene.render;fmt=r.image_settings
    hair=objects['C候補1 髪'];ref=objects.get('cam84')
    keep=(scene.camera,r.resolution_x,r.resolution_y,r.resolution_percentage,r.use_border,r.use_file_extension,
          r.filepath,fmt.file_format,hair.hide_render,hair.hide_viewport)
    dat=ref.data.copy() if ref else bpy.data.cameras.new('93_二重撮影')
    dat.name='93_二重撮影';cam=objects.new('93_二重撮影',dat);scene.collection.objects.link(cam)
    center=Vector((0,-.075,1.43))
    files=[];records={}
    try:
        scene.camera=cam;dat.type='ORTHO';dat.ortho_scale=.26;dat.clip_start=.01;dat.clip_end=5.
        r.resolution_x,r.resolution_y,r.resolution_percentage=760,560,100
        r.use_border=False;r.use_file_extension=True;fmt.file_format='PNG'
        with TemporaryDirectory(dir=out,prefix='93_撮影中_') as folder:
            stage=Path(folder)
            for hair_label in ('髪なし','髪あり'):
                hair.hide_render=hair.hide_viewport=(hair_label=='髪なし')
                for view,direction in [('正面',(0,-1,0)),('45度',(1,-1,0))]:
                    d=Vector(direction).normalized()
                    cam.location=center+d;cam.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler()
                    for label,pose in poses.items():
                        file=f'93_{hair_label}_{view}_{label}.png';path=stage/file
                        key=(hair_label,view,tuple(sorted(pose.items())))
                        if key in records:copyfile(stage/records[key],path)
                        else:
                            for k,_ in saved:k.value=0
                            for channel,value in pose.items():
                                for k in groups[channel]:k.value=value
                            bpy.context.view_layer.update()
                            r.filepath=str(path);bpy.ops.render.render(write_still=True)
                            if not path.is_file() or not path.stat().st_size:raise IOError(path)
                            records[key]=file
                        files.append(file)
            assert len(files)==len(set(files))==40 and len(records)==36
            meta={'じと目':variant,'半目':blink,'表情':poses,'出力数':len(files),'実レンダー数':len(records)}
            (stage/'93_撮影条件.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2))
            for name in (*files,'93_撮影条件.json'):(stage/name).replace(out/name)
    finally:
        for k,v in saved:k.value=v
        (scene.camera,r.resolution_x,r.resolution_y,r.resolution_percentage,r.use_border,r.use_file_extension,
         r.filepath,fmt.file_format,hair.hide_render,hair.hide_viewport)=keep
        objects.remove(cam,do_unlink=True);bpy.data.cameras.remove(dat)
        bpy.context.view_layer.update()
    folders=[root/f'93_shots_{c}' for c in 'ABC']
    metas=[p/'93_撮影条件.json' for p in folders]
    if all(p.is_file() for p in metas):
        titles=[json.loads(p.read_text()) for p in metas]
        html=['<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>候補6　二重の3案</title><style>body{max-width:1400px;margin:1em auto;padding:0 12px;font:16px system-ui;background:#faf8f4}table{width:100%;table-layout:fixed}th{position:sticky;top:0;background:#faf8f4;padding:.5em}img{width:100%;height:auto}</style><h1>じと目・半目の二重まぶた</h1>']
        for hair_label in ('髪なし','髪あり'):
            for view in ('正面','45度'):
                html.append(f'<h2>{hair_label}・{view}</h2><table><thead><tr>')
                for m in titles:html.append(f'<th>じと目 {m["じと目"]} ／ 半目 {m["半目"]}</th>')
                html.append('</tr></thead><tbody>')
                for label in poses:
                    html.append(f'<tr><td colspan="3">{label}</td></tr><tr>')
                    for folder in folders:
                        file=folder/f'93_{hair_label}_{view}_{label}.png'
                        if not file.is_file():raise FileNotFoundError(file)
                        link=f'{folder.name}/{file.name}'
                        html.append(f'<td><a href="{link}"><img loading="lazy" src="{link}" alt="{label}"></a></td>')
                    html.append('</tr>')
                html.append('</tbody></table>')
        (root/'93_撮影比較.html').write_text(''.join(html)+'</html>')
    print('93 撮影',variant,'半目',blink,len(files),'枚',out)
shoot93(locals().get('VARIANT',globals().get('VARIANT')))

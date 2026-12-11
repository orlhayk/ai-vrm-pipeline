"""90の実形状に合う案だけを撮影。A/B両方がそろえば実写比較HTMLも作る。"""
def shoot90(requested):
    import bpy
    import json
    import runpy
    import tempfile
    from pathlib import Path
    from mathutils import Vector
    root=Path('./work/mcp_workspace/88_astra_main')
    c=runpy.run_path(str(root/'90_mouth_settings.py'))
    mouth=bpy.data.objects['口86_絵']
    active=mouth.data.get('90_VARIANT')
    variant=c['checked'](requested if requested is not None else active)
    if active!=variant:raise ValueError(f'撮影指定は{variant}、実際の口は{active}。先に90_mouth_build.pyを同じ案で実行してください。')
    out=root/f'90_shots_{variant}';out.mkdir(exist_ok=True)
    sc=bpy.context.scene;r=sc.render;fmt=r.image_settings
    hair=bpy.data.objects['C候補1 髪']
    keys=mouth.data.shape_keys.key_blocks
    others=['まゆ87_R','まゆ87_L','目89_R_表情','目89_L_表情','目84_まぶた','目84_黒目',
            '目84_二重','目85_閉じ目','目87L_まぶた','目87L_黒目','目87L_二重','目87L_閉じ目']
    saved=[]
    for ob in [mouth,*[bpy.data.objects[n] for n in others]]:
        data=ob.data.shape_keys
        if data is None:
            continue
        driven={f.data_path for f in data.animation_data.drivers} if data.animation_data else set()
        saved.extend((k,k.value) for k in data.key_blocks[1:] if k.path_from_id('value') not in driven)
    inv=[]
    world=mouth.matrix_world.to_3x3()
    for k in keys[1:]:
        mm=[1000*(world@(v.co-u.co)).length for v,u in zip(k.data,k.relative_key.data)]
        row={'キー':k.name,'最大mm':round(max(mm),4),'移動頂点数':sum(v>.001 for v in mm)}
        inv.append(row);print(variant,row)
    ref=bpy.data.objects.get('cam84')
    data=ref.data.copy() if ref else bpy.data.cameras.new('口90撮影')
    cam=bpy.data.objects.new('口90撮影',data);sc.collection.objects.link(cam)
    keep=(sc.camera,r.resolution_x,r.resolution_y,r.resolution_percentage,r.use_border,r.use_file_extension,r.filepath,fmt.file_format,hair.hide_render)
    states=[('中立',None,0)]+[(n,n,1) for n in c['NAMES']]
    states += [('あ_12.5pct','あ',.125),('あ_25pct','あ',.25),('あ_40pct','あ',.4),('あ_60pct','あ',.6)]
    try:
        sc.camera=cam;cam.data.type='ORTHO';cam.data.clip_start=.01;cam.data.clip_end=5
        r.resolution_x,r.resolution_y,r.resolution_percentage=760,560,100
        r.use_border=False;r.use_file_extension=True;fmt.file_format='PNG';hair.hide_render=True
        for k,_ in saved:k.value=0
        with tempfile.TemporaryDirectory(dir=out) as stage:
            tmp=Path(stage)
            for frame,center,scale in [('顔全体',(0,-.075,1.43),.26),
                                       ('口寄り',(0,-.075,(1-736/1024+3.7467)/2.9124),.085)]:
                cam.data.ortho_scale=scale
                for view,d in [('正面',(0,-1,0)),('45度',(.707,-.707,0))]:
                    direction=Vector(d).normalized();cam.location=Vector(center)+direction
                    cam.rotation_euler=(-direction).to_track_quat('-Z','Y').to_euler()
                    for label,name,value in states:
                        for n in c['NAMES']:keys[n].value=value if n==name else 0
                        path=tmp/f'{frame}_{view}_{label}.png'
                        r.filepath=str(path);bpy.ops.render.render(write_still=True)
                        if not path.is_file():raise IOError(path)
            files=sorted(tmp.glob('*.png'))
            if len(files)!=4*len(states):raise RuntimeError('撮影枚数が一致しません')
            for p in files:p.replace(out/p.name)
            (tmp/'キー実測.json').write_text(json.dumps({'案':variant,'形状とUV':mouth.data['90形状とUV_SHA256'],'枚数':len(files),'一覧':inv},ensure_ascii=False,indent=2))
            (tmp/'キー実測.json').replace(out/'キー実測.json')
    finally:
        for k,v in saved:k.value=v
        (sc.camera,r.resolution_x,r.resolution_y,r.resolution_percentage,r.use_border,r.use_file_extension,r.filepath,fmt.file_format,hair.hide_render)=keep
        bpy.data.objects.remove(cam,do_unlink=True);bpy.data.cameras.remove(data)
    folders=[root/f'90_shots_{v}' for v in ('A','B')]
    if all((f/'キー実測.json').is_file() for f in folders):
        html=['<!doctype html><html lang="ja"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>候補6　口の案A・B</title><style>body{max-width:1040px;margin:24px auto;padding:0 12px;font:16px sans-serif;background:#fffaf7}table{width:100%;table-layout:fixed}img{width:100%;height:auto}th{position:sticky;top:0;background:#fffaf7;padding:8px}h3{margin-bottom:4px}</style><h1>候補6　口の案A・B</h1>']
        for frame in ('顔全体','口寄り'):
            for view in ('正面','45度'):
                html.append(f'<h2>{frame}・{view}</h2><table><thead><tr><th>案A</th><th>案B</th></tr></thead><tbody>')
                for label,_,_ in states:
                    fn=f'{frame}_{view}_{label}.png'
                    if not all((f/fn).is_file() for f in folders):raise IOError(fn)
                    html.append(f'<tr><td colspan="2">{label}</td></tr><tr>'+''.join(f'<td><a href="{f.name}/{fn}"><img loading="lazy" src="{f.name}/{fn}" alt="{f.name} {label}"></a></td>' for f in folders)+'</tr>')
                html.append('</tbody></table>')
        html.append('</html>')
        page=root/'90_撮影比較.html';page.write_text(''.join(html));print(page)

shoot90(locals().get('VARIANT',globals().get('VARIANT')))

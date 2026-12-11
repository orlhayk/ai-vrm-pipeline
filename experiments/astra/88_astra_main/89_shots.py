"""依頼88の顔全体正面と右45度。中立・全表情・口の寄りを撮影、キー実変位を記録。"""
def shoot():
    import bpy,json
    from mathutils import Vector
    from pathlib import Path
    root=Path('./work/mcp_workspace/88_astra_main')
    out=root/'89_shots';out.mkdir(exist_ok=True)
    sc=bpy.context.scene;r=sc.render
    hair=bpy.data.objects['C候補1 髪']
    mouth=bpy.data.objects['口86_絵']
    brows=[bpy.data.objects['まゆ87_'+side] for side in 'RL']
    eyes=[bpy.data.objects['目89_'+side+'_表情'] for side in 'RL']
    vowels=['あ','い','う','え','お','にっこり']
    bk=['まゆ_上げ','まゆ_下げ','まゆ_怒り','まゆ_困り']
    ek=['笑い目','じと目','おどろき']
    shapes={n:[mouth] for n in vowels}
    shapes.update({n:brows for n in bk});shapes.update({n:eyes for n in ek})
    old=[bpy.data.objects[n] for n in ('目84_まぶた','目84_黒目','目84_二重','目85_閉じ目','目87L_まぶた','目87L_黒目','目87L_二重','目87L_閉じ目')]
    editable=[];inventory=[]
    for ob in [mouth,*brows,*eyes,*old]:
        keys=ob.data.shape_keys
        if not keys:continue
        drv={f.data_path for f in keys.animation_data.drivers} if keys.animation_data else set()
        for k in keys.key_blocks[1:]:
            driven=k.path_from_id('value') in drv
            if not driven:editable.append((k,k.value))
            matrix=ob.matrix_world.to_3x3()
            mm=[1000*(matrix@(v.co-u.co)).length for v,u in zip(k.data,k.relative_key.data)]
            row={'object':ob.name,'key':k.name,'max_mm':round(max(mm),4),'moved_vertices':sum(x>.001 for x in mm),'driven':driven}
            inventory.append(row);print(row)
    (out/'キー実測.json').write_text(json.dumps(inventory,ensure_ascii=False,indent=2))
    ref=bpy.data.objects.get('cam84')
    data=ref.data.copy() if ref else bpy.data.cameras.new('89撮影')
    cam=bpy.data.objects.new('89撮影',data);sc.collection.objects.link(cam)
    fmt=r.image_settings
    keep=(sc.camera,r.resolution_x,r.resolution_y,r.resolution_percentage,r.use_border,r.use_file_extension,r.filepath,fmt.file_format,hair.hide_render)
    try:
        sc.camera=cam;cam.data.type='ORTHO';cam.data.clip_start=.01;cam.data.clip_end=5
        r.resolution_x,r.resolution_y,r.resolution_percentage=760,560,100
        r.use_border=False;r.use_file_extension=True;fmt.file_format='PNG';hair.hide_render=True
        for title,ctr,scale,states in [('顔全体',(0,-.075,1.43),.26,['中立',*shapes]),
                                      ('口寄り',(0,-.075,(1-736/1024+3.7467)/2.9124),.085,['中立',*vowels])]:
            cam.data.ortho_scale=scale
            for view,d in [('正面',(0,-1,0)),('45度',(.707,-.707,0))]:
                direction=Vector(d).normalized();cam.location=Vector(ctr)+direction
                cam.rotation_euler=(-direction).to_track_quat('-Z','Y').to_euler()
                for name in states:
                    for k,_ in editable:k.value=0
                    for ob in shapes.get(name,[]):ob.data.shape_keys.key_blocks[name].value=1
                    r.filepath=str(out/f'{title}_{view}_{name}.png')
                    bpy.ops.render.render(write_still=True)
    finally:
        for k,v in editable:k.value=v
        (sc.camera,r.resolution_x,r.resolution_y,r.resolution_percentage,r.use_border,r.use_file_extension,r.filepath,fmt.file_format,hair.hide_render)=keep
        bpy.data.objects.remove(cam,do_unlink=True);bpy.data.cameras.remove(data)
shoot()

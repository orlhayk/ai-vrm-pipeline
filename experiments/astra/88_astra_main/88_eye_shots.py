"""司令役用。86の cam84 で両目を同時に動かす。左目の寄りは84のカメラ位置を反転。"""
def shoot_88():
    from pathlib import Path
    import bpy
    from mathutils import Vector

    out = Path('./work/mcp_workspace/88_astra_main/88_shots')
    out.mkdir(exist_ok=True)
    sc = bpy.context.scene
    hair = bpy.data.objects['C候補1 髪']
    names = ('目84_まぶた','目84_二重','目85_閉じ目','目84_黒目',
             '目87L_まぶた','目87L_二重','目87L_閉じ目','目87L_黒目')
    keys = [key for n in names for key in bpy.data.objects[n].data.shape_keys.key_blocks[1:]]
    keys = [k for k in keys if not k.name.startswith('曲面補正_')]
    mouth = bpy.data.objects['口86_絵'].data.shape_keys
    if mouth and mouth.key_blocks.get('あ'):
        keys.append(mouth.key_blocks['あ'])
    saved_keys = [(key,key.value) for key in keys]
    cam = bpy.data.objects.get('cam84')
    temporary = cam is None
    if temporary:
        cam = bpy.data.objects.new('cam84',bpy.data.cameras.new('cam84'))
        bpy.data.collections['目の試作_87L'].objects.link(cam)
    render = sc.render
    settings = render.image_settings
    original = (sc.camera,render.resolution_x,render.resolution_y,render.filepath,settings.file_format,
                cam.matrix_world.copy(),cam.data.ortho_scale,hair.hide_render,hair.hide_viewport)
    optics = (cam.data.type,cam.data.clip_start,cam.data.clip_end)
    closeup = (-0.047,-0.075,1.447)
    extra = (render.resolution_percentage,render.use_border,render.use_file_extension)
    blink = [('開',0),('45pct',.45),('半目',.5),('55pct',.55),('96pct',.96),('閉',1)]
    gaze = [('開',0),('視線_下',1)]
    right = (.047,-.075,1.447)
    full = (0,-.075,1.43)
    views = [('顔全体',(0,-1,0),full,.26,[('開',0),('半目',.5),('閉',1)]),
             ('右正面',(0,-1,0),right,.085,gaze),('右45度',(.707,-.707,0),right,.085,gaze),
             ('左正面',(0,-1,0),closeup,.085,blink+[('視線_下',1)]),
             ('左45度',(-.707,-.707,0),closeup,.085,[('半目',.5),('視線_下',1)]),
             ('左真横',(-1,-.04,0),closeup,.085,[('96pct',.96),('閉',1)])]
    if any(k.name=='あ' for k in keys):
        views += [('口正面',(0,-1,0),full,.26,[('あ',1)]),
                  ('口45度',(.707,-.707,0),full,.26,[('あ',1)])]
    try:
        render.resolution_percentage,render.use_border,render.use_file_extension = 100,False,True
        sc.camera = cam
        cam.data.type,cam.data.clip_start,cam.data.clip_end = 'ORTHO',0.01,5
        render.resolution_x,render.resolution_y = 760,560
        settings.file_format = 'PNG'
        hair.hide_render = hair.hide_viewport = True
        for side in ('目84_黒目','目87L_黒目'):
            print(side, list(bpy.data.objects[side].data.shape_keys.key_blocks.keys()))
        for view, direction, center, scale, states in views:
            dv = Vector(direction).normalized()
            cam.location = Vector(center)+dv
            cam.rotation_euler = (-dv).to_track_quat('-Z','Y').to_euler()
            cam.data.ortho_scale = scale
            for label,value in states:
                channel = label if label.startswith('視線') or label=='あ' else 'まばたき'
                for key in keys:
                    key.value = value if key.name == channel else 0
                render.filepath = str(out/f'{view}_{label}.png')
                bpy.ops.render.render(write_still=True)
    finally:
        render.resolution_percentage,render.use_border,render.use_file_extension = extra
        (sc.camera,render.resolution_x,render.resolution_y,render.filepath,settings.file_format,
         cam.matrix_world,cam.data.ortho_scale,hair.hide_render,hair.hide_viewport) = original
        for key,value in saved_keys:
            key.value = value
        cam.data.type,cam.data.clip_start,cam.data.clip_end = optics
        if temporary:
            camera_data = cam.data
            bpy.data.objects.remove(cam,do_unlink=True)
            bpy.data.cameras.remove(camera_data)


shoot_88()

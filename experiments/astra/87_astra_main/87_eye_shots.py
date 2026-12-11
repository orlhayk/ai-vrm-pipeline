"""司令役用。86の cam84 で両目を同時に動かす。左目の寄りは84のカメラ位置を反転。"""
def shoot_87():
    from pathlib import Path
    import bpy
    from mathutils import Vector

    out = Path('./work/mcp_workspace/87_astra_main/87_shots')
    out.mkdir(exist_ok=True)
    sc = bpy.context.scene
    hair = bpy.data.objects['C候補1 髪']
    names = ('目84_まぶた','目84_二重','目85_閉じ目','目84_黒目',
             '目87L_まぶた','目87L_二重','目87L_閉じ目','目87L_黒目')
    keys = [key for n in names for key in bpy.data.objects[n].data.shape_keys.key_blocks[1:]]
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
    blink = [('開',0),('半目',0.5),('96pct',0.96),('閉',1)]
    views = [('顔全体',(0,-1,0),(0,-0.075,1.43),0.26,blink),
             ('左正面',(0,-1,0),closeup,0.085,blink+[(k,1) for k in ('視線_内','視線_外','視線_上','視線_下')]),
             ('左45度',(-0.707,-0.707,0),closeup,0.085,blink),
             ('左真横',(-1,-0.04,0),closeup,0.085,[('96pct',0.96),('閉',1)])]
    try:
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
                channel = label if label.startswith('視線') else 'まばたき'
                for key in keys:
                    key.value = value if key.name == channel else 0
                render.filepath = str(out/f'{view}_{label}.png')
                bpy.ops.render.render(write_still=True)
    finally:
        (sc.camera,render.resolution_x,render.resolution_y,render.filepath,settings.file_format,
         cam.matrix_world,cam.data.ortho_scale,hair.hide_render,hair.hide_viewport) = original
        for key,value in saved_keys:
            key.value = value
        cam.data.type,cam.data.clip_start,cam.data.clip_end = optics
        if temporary:
            camera_data = cam.data
            bpy.data.objects.remove(cam,do_unlink=True)
            bpy.data.cameras.remove(camera_data)


shoot_87()

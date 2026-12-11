"""Blender MCP の exec 用。GLBを一時シーンに読み戻し、同じ画角のPNGを撮って戻す。"""
def reimport_92():
    import math
    import tempfile
    from pathlib import Path
    import bpy
    from mathutils import Vector

    root = Path('./work/mcp_workspace/92_astra_export')
    glb = root/'92_顔と頭_試験.glb'
    if not glb.is_file():
        raise FileNotFoundError(glb)
    window = bpy.context.window
    if window is None or bpy.context.mode != 'OBJECT':
        raise RuntimeError('オブジェクトモードのウィンドウで実行してください')
    old_scene, old_layer = window.scene, window.view_layer
    # 元シーンの既存IDを保護し、今回の一時IDだけを最後に片付ける。
    before = set(bpy.data.user_map())
    scene = bpy.data.scenes.new('92_GLB読戻し_一時')
    try:
        window.scene = scene
        scene.render.engine = 'CYCLES'
        scene.cycles.device = 'CPU'
        scene.cycles.samples = 4
        scene.view_settings.view_transform = 'Standard'
        scene.render.film_transparent = False
        world = bpy.data.worlds.new('92_背景')
        scene.world = world
        world.use_nodes = True
        world.node_tree.nodes.get('Background').inputs[0].default_value = (.65,.63,.60,1)
        result = bpy.ops.import_scene.gltf(filepath=str(glb),import_scene_as_collection=True,
                                           import_select_created_objects=False)
        if 'FINISHED' not in result:
            raise RuntimeError(str(result))
        mesh_objects = [o for o in scene.objects if o.type=='MESH']
        keys = [k for o in mesh_objects if o.data.shape_keys for k in o.data.shape_keys.key_blocks[1:]]
        if len(mesh_objects)!=16 or len(keys)!=80:
            raise ValueError(f'想定外の読戻し: {len(mesh_objects)}物体、{len(keys)}キー')
        dat = bpy.data.cameras.new('92_確認カメラ')
        cam = bpy.data.objects.new('92_確認カメラ',dat)
        scene.collection.objects.link(cam)
        scene.camera = cam
        dat.type = 'ORTHO'
        dat.ortho_scale = .32
        dat.clip_start = .01
        dat.clip_end = 3
        scene.render.resolution_x,scene.render.resolution_y,scene.render.resolution_percentage = 640,640,100
        scene.render.image_settings.file_format = 'PNG'
        shots = [('中立',0,{}),('半目',0,{'まばたき':.5}),('閉眼',45,{'まばたき':1}),
                 ('あ途中',45,{'あ':.125}),('喜',45,{'にっこり':1,'笑い目':1,'まゆ_上げ':1}),('解除',0,{})]
        out = root/'92_読み戻し写真'
        out.mkdir(exist_ok=True)
        with tempfile.TemporaryDirectory(dir=out) as stage:
            for label,angle,pose in shots:
                for key in keys:
                    key.value = pose.get(key.name,0.)
                rad = math.radians(angle)
                direction = Vector((math.sin(rad),-math.cos(rad),0))
                cam.location = Vector((0,-.03,1.461))+direction
                cam.rotation_euler = (-direction).to_track_quat('-Z','Y').to_euler()
                path = Path(stage)/(label+'.png')
                scene.render.filepath = str(path)
                bpy.ops.render.render(write_still=True,scene=scene.name)
                if not path.is_file():
                    raise IOError(str(path))
            for path in Path(stage).glob('*.png'):
                path.replace(out/path.name)
        print('GLBを読み戻して撮影',out)
    finally:
        window.scene = old_scene
        window.view_layer = old_layer
        # 一時シーン自身と、そこから使われている新規IDだけを回収する。
        from collections import defaultdict
        children = defaultdict(set)
        for child, users in bpy.data.user_map().items():
            if child not in before:
                for parent in users:
                    children[parent].add(child)
        temporary_ids, pending = set(), [scene]
        while pending:
            current = pending.pop()
            if current in temporary_ids:
                continue
            temporary_ids.add(current)
            pending.extend(children[current])
        bpy.data.batch_remove(ids=temporary_ids)

reimport_92()

"""MCPはそのままexec。横一覧の組版だけを同じMacのPython/Pillowで行う。"""
def layout94(folder):
    from pathlib import Path
    from PIL import Image, ImageDraw, ImageFont
    import json
    folder=Path(folder)
    rows=json.loads((folder/'94_撮影条件.json').read_text())['行']
    font=ImageFont.truetype('/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc',20)
    for row in rows:
        n=len(row['写真'])
        page=Image.new('RGB',(268*n,158),'#fffaf5')
        draw=ImageDraw.Draw(page)
        draw.text((9,2),'　'.join((row['髪'],row['向き'],row['キー'])),font=font,fill='#322b27')
        for i,(pct,fn) in enumerate(zip(row['段'],row['写真'])):
            with Image.open(folder/fn) as pic:
                page.paste(pic.convert('RGB').resize((268,103),Image.Resampling.LANCZOS),(268*i,30))
            draw.text((268*i+105,133),f'{pct}%',font=font,fill='#322b27')
        page.save(folder/row['一覧'])


def shoot94():
    import bpy
    import json
    import os
    import subprocess
    from mathutils import Vector
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from shutil import copyfile
    root=Path('./work/mcp_workspace/88_astra_main')
    out=root/'94_shots'
    out.mkdir(exist_ok=True)
    # BlenderのPythonにはPILがない。組版の依存を撮影前に検査する。
    py='/usr/bin/python3'
    env={k:v for k,v in os.environ.items() if k not in ('PYTHONHOME','PYTHONPATH')}
    subprocess.run([py,'-c','from PIL import Image,ImageDraw,ImageFont'],env=env,check=True)
    scene=bpy.context.scene
    r=scene.render
    fmt=r.image_settings
    objects=bpy.data.objects
    names=['口86_絵','まゆ87_L','まゆ87_R']
    for side,prefix in [('L','目87L_'),('R','目84_')]:
        names+=['目89_'+side+'_表情']+[prefix+k for k in ('まぶた','二重','黒目','白目')]
        names+=['目85_閉じ目' if side=='R' else prefix+'閉じ目']
        for name in names[-6:]:
            if not objects[name].material_slots[0].material.get('94_版'):
                raise ValueError(f'{name}: 先に94_swap_build.pyをexecしてください')
    saved=[]
    groups={}
    for name in names:
        keys=objects[name].data.shape_keys
        if not keys:continue
        driven={f.data_path for f in keys.animation_data.drivers} if keys.animation_data else set()
        for k in list(keys.key_blocks)[1:]:
            if k.path_from_id('value') in driven:continue
            saved.append((k,k.value))
            groups.setdefault(k.name,[]).append(k)
    pose_steps=[0,5,10,15,20,30,40,50,100]
    rows=[(k,pose_steps) for k in ('じと目','笑い目','おどろき')]+[('まばたき',[60,70,75,80,85,90,93,96,100])]
    for label,_ in rows:
        if len(groups.get(label,()))<2:raise ValueError(f'{label}: 左右のキーを確認してください')
    hair=objects['C候補1 髪']
    save=(scene.camera,r.resolution_x,r.resolution_y,r.resolution_percentage,r.use_border,
          r.use_file_extension,r.filepath,fmt.file_format,r.pixel_aspect_x,r.pixel_aspect_y,
          r.use_multiview,hair.hide_render,hair.hide_viewport)
    data=bpy.data.cameras.new('94_両目撮影')
    cam=objects.new('94_両目撮影',data)
    scene.collection.objects.link(cam)
    try:
        scene.camera=cam
        data.type='ORTHO'
        data.ortho_scale=.202
        data.clip_start=.01
        data.clip_end=5
        r.resolution_x,r.resolution_y,r.resolution_percentage=1040,400,100
        r.pixel_aspect_x=r.pixel_aspect_y=1
        r.use_border=r.use_multiview=False
        r.use_file_extension=True
        fmt.file_format='PNG'
        center=Vector((0,-.075,1.448))
        with TemporaryDirectory(dir=out,prefix='94_撮影中_') as staging:
            stage=Path(staging)
            log=[]
            actual=0
            for hairname in ('髪なし','髪あり'):
                hair.hide_render=hair.hide_viewport=(hairname=='髪なし')
                for view,direction in [('正面',(0,-1,0)),('45度',(1,-1,0))]:
                    d=Vector(direction).normalized()
                    cam.location=center+d
                    cam.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler()
                    neutral=None
                    for name,steps in rows:
                        stem=f'94_{hairname}_{view}_{name}'
                        row={'髪':hairname,'向き':view,'キー':name,'段':steps,'写真':[],'一覧':stem+'_一覧.png'}
                        for pct in steps:
                            file=stage/f'{stem}_{pct:03d}.png'
                            if pct==0 and neutral is not None:
                                copyfile(neutral,file)
                            else:
                                for k,_ in saved:k.value=0.
                                for k in groups[name]:k.value=pct/100
                                bpy.context.view_layer.update()
                                r.filepath=str(file)
                                bpy.ops.render.render(write_still=True)
                                if not file.is_file() or not file.stat().st_size:raise IOError(file)
                                actual+=1
                                if pct==0:neutral=file
                            row['写真'].append(file.name)
                        log.append(row)
            assert len(log)==16 and actual==136
            meta=stage/'94_撮影条件.json'
            meta.write_text(json.dumps({'実レンダー数':actual,'段写真数':144,'一覧数':16,'行':log},ensure_ascii=False,indent=2))
            subprocess.run([py,str(root/'94_shots.py'),'--rows94',str(stage)],env=env,check=True)
            for row in log:
                for name in [*row['写真'],row['一覧']]:
                    if not (stage/name).is_file():raise FileNotFoundError(stage/name)
            for path in stage.iterdir(): path.replace(out/path.name)
    finally:
        for k,old in saved:k.value=old
        (scene.camera,r.resolution_x,r.resolution_y,r.resolution_percentage,r.use_border,
         r.use_file_extension,r.filepath,fmt.file_format,r.pixel_aspect_x,r.pixel_aspect_y,
         r.use_multiview,hair.hide_render,hair.hide_viewport)=save
        objects.remove(cam,do_unlink=True)
        bpy.data.cameras.remove(data)
        bpy.context.view_layer.update()
    print('94 左右の目：段写真144枚、横一覧16枚',out)

# Blenderのexecでは __name__ の値に依存しない。
import sys as _sys94
if len(_sys94.argv)==3 and _sys94.argv[1]=='--rows94':
    layout94(_sys94.argv[2])
else:
    shoot94()

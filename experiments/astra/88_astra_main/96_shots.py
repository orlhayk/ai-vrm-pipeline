"""MCPはそのままexec。横一覧の組版だけを同じMacのPython/Pillowで行う。"""
def layout96(folder):
    from pathlib import Path
    from PIL import Image, ImageDraw, ImageFont
    import json
    folder=Path(folder)
    rows=json.loads((folder/'96_撮影条件.json').read_text())['行']
    font=ImageFont.truetype('/System/Library/Fonts/ヒラギノ角ゴシック W3.ttc',20)
    for row in rows:
        n=len(row['写真'])
        tw=240 if row['構図']=='両目' else 210
        th=round(tw*(400/1040 if row['構図']=='両目' else 560/760))
        page=Image.new('RGB',(tw*n,th+60),'#fffaf5')
        draw=ImageDraw.Draw(page)
        draw.text((9,2),'　'.join((row['案'],row['髪'],row['向き'],row['キー'])),font=font,fill='#322b27')
        for i,(label,fn) in enumerate(zip(row['段'],row['写真'])):
            with Image.open(folder/fn) as pic:
                page.paste(pic.convert('RGB').resize((tw,th),Image.Resampling.LANCZOS),(tw*i,30))
            text=f'{label}%' if isinstance(label,int) else label
            draw.text((tw*i+tw/2,th+32),text,anchor='mt',font=font,fill='#322b27')
        page.save(folder/row['一覧'])
    for view in ('正面','45度'):
        pair=[next(row for row in rows if row['向き']==view and row['案']==mode and row['構図']=='顔全体') for mode in ('X','Y')]
        with Image.open(folder/pair[0]['一覧']) as a, Image.open(folder/pair[1]['一覧']) as b:
            comparison=Image.new('RGB',(a.width,a.height+b.height))
            comparison.paste(a,(0,0));comparison.paste(b,(0,a.height))
            comparison.save(folder/f'96_{view}_前後比較.png')


def shoot96():
    import bpy
    import json
    import os
    import subprocess
    from mathutils import Vector
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from shutil import copyfile
    root=Path('./work/mcp_workspace/88_astra_main')
    out=root/'96_shots'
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
            if not objects[name].material_slots[0].material.get('96_段'):
                raise ValueError(f'{name}: 先に96_eye_build.pyをexecしてください')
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
    pose_steps=[0,5,10,15,20,25,30,40,50,100]
    rows=[(k,pose_steps) for k in ('じと目','笑い目','おどろき')]+[('まばたき',[50,60,65,70,75,80,85,90,95,100])]
    for label,_ in rows:
        if len(groups.get(label,()))<2:raise ValueError(f'{label}: 左右のキーを確認してください')
    faces={'中立':{},'喜':{'笑い目':1,'にっこり':1,'まゆ_上げ':1},
           '怒':{'まゆ_怒り':1,'じと目':.5,'い':1},'哀':{'まゆ_困り':1,'まばたき':.3,'お':.4},
           '驚':{'おどろき':1,'まゆ_上げ':1,'あ':1},'閉':{'まばたき':1},'笑い目':{'笑い目':1}}
    if set().union(*(p.keys() for p in faces.values()))-groups.keys():raise ValueError('組み合わせ用のキー不足')
    if '96_前髪Y' not in scene or '96_透け_L_表情' not in objects:raise ValueError('先に96_hair_build.pyをexecしてください')
    mode_save=scene['96_前髪Y']
    hair=objects['C候補1 髪']
    save=(scene.camera,r.resolution_x,r.resolution_y,r.resolution_percentage,r.use_border,
          r.use_file_extension,r.filepath,fmt.file_format,r.pixel_aspect_x,r.pixel_aspect_y,
          r.use_multiview,hair.hide_render,hair.hide_viewport)
    data=bpy.data.cameras.new('96_両目撮影')
    cam=objects.new('96_両目撮影',data)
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
        with TemporaryDirectory(dir=out,prefix='96_撮影中_') as staging:
            stage=Path(staging)
            log=[]
            actual=0
            for mode,hairname in [('X','髪なし'),('X','髪あり'),('Y','髪あり')]:
                scene['96_前髪Y']=int(mode=='Y')
                scene.update_tag()
                hair.hide_render=hair.hide_viewport=(hairname=='髪なし')
                for view,direction in [('正面',(0,-1,0)),('45度',(1,-1,0))]:
                    d=Vector(direction).normalized()
                    cam.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler()
                    for framing in (('両目','顔全体') if hairname=='髪あり' else ('両目',)):
                        close=framing=='両目'
                        center=Vector((0,-.075,1.448 if close else 1.43))
                        cam.location=center+d
                        data.ortho_scale=.202 if close else .26
                        r.resolution_x,r.resolution_y=(1040,400) if close else (760,560)
                        tasks=[(k,steps,[{k:v/100} if v else {} for v in steps]) for k,steps in rows] if close else [('組み合わせ',list(faces),list(faces.values()))]
                        previous={}
                        for name,steps,poses in tasks:
                            stem=f'96_{mode}_{hairname}_{view}_{framing}_{name}'
                            row={'案':mode,'髪':hairname,'向き':view,'構図':framing,'キー':name,'段':steps,'写真':[],'一覧':stem+'_一覧.png'}
                            for step,pose in zip(steps,poses):
                                suffix=f'{step:03d}' if isinstance(step,int) else step
                                file=stage/f'{stem}_{suffix}.png'
                                token=tuple(sorted(pose.items()))
                                if token in previous:
                                    copyfile(previous[token],file)
                                else:
                                    for k,_ in saved:k.value=0.
                                    for ch,value in pose.items():
                                        for k in groups[ch]:k.value=value
                                    bpy.context.view_layer.update()
                                    r.filepath=str(file)
                                    bpy.ops.render.render(write_still=True)
                                    if not file.is_file() or not file.stat().st_size:raise IOError(file)
                                    actual+=1
                                    previous[token]=file
                                row['写真'].append(file.name)
                            log.append(row)
            assert len(log)==28 and sum(len(row['写真']) for row in log)==268 and actual==256
            meta=stage/'96_撮影条件.json'
            meta.write_text(json.dumps({'実レンダー数':actual,'写真数':268,'横一覧数':28,'XY比較数':2,'行':log},ensure_ascii=False,indent=2))
            subprocess.run([py,str(root/'96_shots.py'),'--rows96',str(stage)],env=env,check=True)
            for row in log:
                for name in [*row['写真'],row['一覧']]:
                    if not (stage/name).is_file():raise FileNotFoundError(stage/name)
            for view in ('正面','45度'):
                if not (stage/f'96_{view}_前後比較.png').is_file():raise IOError(view)
            for path in stage.iterdir(): path.replace(out/path.name)
    finally:
        scene['96_前髪Y']=mode_save
        scene.update_tag()
        for k,old in saved:k.value=old
        (scene.camera,r.resolution_x,r.resolution_y,r.resolution_percentage,r.use_border,
         r.use_file_extension,r.filepath,fmt.file_format,r.pixel_aspect_x,r.pixel_aspect_y,
         r.use_multiview,hair.hide_render,hair.hide_viewport)=save
        objects.remove(cam,do_unlink=True)
        bpy.data.cameras.remove(data)
        bpy.context.view_layer.update()
    print('96 両目240枚・顔28枚、横一覧28枚・案比較2枚',out)

# Blenderのexecでは __name__ の値に依存しない。
import sys as _sys96
if len(_sys96.argv)==3 and _sys96.argv[1]=='--rows96':
    layout96(_sys96.argv[2])
else:
    shoot96()

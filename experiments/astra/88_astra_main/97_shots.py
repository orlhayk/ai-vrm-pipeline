"""MCPはそのままexec。横一覧の組版だけを同じMacのPython/Pillowで行う。"""
def layout97(folder, rows, compare):
    from pathlib import Path
    from PIL import Image, ImageDraw, ImageFont
    import json
    folder=Path(folder)
    if not rows:return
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
    if not compare:return
    for view in ('正面','45度'):
        pair=[next(row for row in rows if row['向き']==view and row['案']==mode and row['構図']=='顔全体') for mode in ('X','Y')]
        with Image.open(folder/pair[0]['一覧']) as a, Image.open(folder/pair[1]['一覧']) as b:
            comparison=Image.new('RGB',(a.width,a.height+b.height))
            comparison.paste(a,(0,0));comparison.paste(b,(0,a.height))
            comparison.save(folder/f'97_{view}_前後比較.png')


def check_pair(xfile,yfile,clean=None):
    from PIL import Image,ImageChops,ImageFilter
    def rgb(path):
        with Image.open(path) as im:return im.convert('RGB')
    x,y=rgb(xfile),rgb(yfile)
    # 保存PNGの色変換とAAに余裕を持たせ、線形光14%の下限を大きく割る連続画素を拾う。
    def lower(v):
        u=v/255
        lin=u/12.92 if u<=.04045 else ((u+.055)/1.055)**2.4
        lin*=.86
        u=12.92*lin if lin<=.0031308 else 1.055*lin**(1/2.4)-.055
        return max(0,round(255*u)-7)
    diff=ImageChops.difference(x,y)
    maximum=lambda im:ImageChops.lighter(ImageChops.lighter(im.getchannel('R'),im.getchannel('G')),im.getchannel('B'))
    def count(mask):return sum(mask.histogram()[1:])
    below=maximum(ImageChops.subtract(x.point([lower(v) for v in range(256)]*3),y))
    burst=below.point(lambda v:255 if v>7 else 0)
    broad=count(burst.filter(ImageFilter.MinFilter(3)))
    black=ImageChops.multiply(x.getchannel('G').point(lambda v:255 if v>90 else 0),
                              y.getchannel('G').point(lambda v:255 if v<20 else 0))
    changed=maximum(diff).point(lambda v:255 if v>=3 else 0)
    outside=0;overlap_change=0
    if clean:
        bare=rgb(clean)
        no_hair=maximum(ImageChops.difference(x,bare)).point(lambda v:255 if v<3 else 0)
        # 96で実測した毛先の交点。別の場所のレンダーノイズだけでは合格させない。
        if x.size==(1040,400):
            overlap=ImageChops.subtract(x.getchannel('G'),bare.getchannel('G')).point(lambda v:255 if v>65 else 0)
            overlap=ImageChops.multiply(overlap,bare.getchannel('G').point(lambda v:255 if v<80 else 0))
            overlap_change=count(ImageChops.multiply(overlap,changed).crop((747,146,786,165)))
        wrong=ImageChops.multiply(no_hair,maximum(diff).point(lambda v:255 if v>10 else 0))
        outside=count(wrong.filter(ImageFilter.MinFilter(3)))
    return {'黒化':count(black),'上限を大幅に超す連続域':broad,'髪なしと同色の範囲での逸脱':outside,'変化画素':count(changed),'毛先交点の変化画素':overlap_change}

def finish97(folder):
    from pathlib import Path
    import json
    stage=Path(folder);meta=stage/'97_撮影条件.json';data=json.loads(meta.read_text())
    rows=data['行'];tested=[];issues=[];cross=0
    for row in rows:
        if row['案']!='Y':continue
        for label,fn in zip(row['段'],row['写真']):
            x=stage/fn.replace('97_Y_','97_X_',1)
            clean=stage/x.name.replace('髪あり','髪なし',1)
            m=check_pair(x,stage/fn,clean if clean.is_file() else None)
            tested.append({'写真':fn,**m})
            if m['黒化'] or m['上限を大幅に超す連続域'] or m['髪なしと同色の範囲での逸脱']:issues.append(fn)
            if row['構図']=='両目' and row['向き']=='45度' and row['キー']=='笑い目' and label==100:
                cross=m['毛先交点の変化画素']
    ok=not issues and cross>=4
    (stage/'97_Y検査.json').write_text(json.dumps({'提示可':ok,'Y実行エラー':data.get('Y実行エラー',''),'拒否写真':issues,'45度笑い目の変化画素':cross,'全検査':tested},ensure_ascii=False,indent=2))
    deliver=rows if ok else [r for r in rows if r['案']=='X']
    layout97(stage,deliver,ok)
    data.update({'検査対象の写真数':sum(len(r['写真']) for r in rows),'写真数':sum(len(r['写真']) for r in deliver),'横一覧数':len(deliver),'XY比較数':2 if ok else 0,
                 '怒のじと目':1.0,'Y提示可':ok,'行':deliver})
    meta.write_text(json.dumps(data,ensure_ascii=False,indent=2))

def shoot97(requested):
    import bpy
    import json
    import runpy
    import os
    import subprocess
    from mathutils import Vector
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from shutil import copyfile
    root=Path('./work/mcp_workspace/88_astra_main')
    out=root/'97_shots'
    out.mkdir(exist_ok=True)
    # BlenderのPythonにはPILがない。組版の依存を撮影前に検査する。
    py='/usr/bin/python3'
    env={k:v for k,v in os.environ.items() if k not in ('PYTHONHOME','PYTHONPATH')}
    subprocess.run([py,'-c','from PIL import Image,ImageDraw,ImageFont'],env=env,check=True)
    build=runpy.run_path(str(root/'97_build.py'),run_name='_97_library')
    y_error=build['install97'](requested)
    scene=bpy.context.scene
    r=scene.render
    fmt=r.image_settings
    objects=bpy.data.objects
    names=['口86_絵','まゆ87_L','まゆ87_R']
    for side,prefix in [('L','目87L_'),('R','目84_')]:
        names+=['目89_'+side+'_表情']+[prefix+k for k in ('まぶた','二重','黒目','白目')]
        names+=['目85_閉じ目' if side=='R' else prefix+'閉じ目']
        for name in names[-6:]:
            if not objects[name].material_slots[0].material.get('97_段'):
                raise ValueError(f'{name}: 97の材質準備が完了していません')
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
    rows=[(k,sorted(set(pose_steps+[60,70,80,90])) if k!='おどろき' else pose_steps) for k in ('じと目','笑い目','おどろき')]+[('まばたき',[50,60,65,70,75,80,85,90,95,100])]
    for label,_ in rows:
        if len(groups.get(label,()))<2:raise ValueError(f'{label}: 左右のキーを確認してください')
    faces={'中立':{},'喜':{'笑い目':1,'にっこり':1,'まゆ_上げ':1},
           '怒':{'まゆ_怒り':1,'じと目':1.,'い':1},'哀':{'まゆ_困り':1,'まばたき':.3,'お':.4},
           '驚':{'おどろき':1,'まゆ_上げ':1,'あ':1},'閉':{'まばたき':1},'笑い目':{'笑い目':1}}
    if set().union(*(p.keys() for p in faces.values()))-groups.keys():raise ValueError('組み合わせ用のキー不足')
    final_mode='X'  # 合格時だけ指定案へ戻す
    hair=objects['C候補1 髪']
    save=(scene.camera,r.resolution_x,r.resolution_y,r.resolution_percentage,r.use_border,
          r.use_file_extension,r.filepath,fmt.file_format,r.pixel_aspect_x,r.pixel_aspect_y,
          r.use_multiview,hair.hide_render,hair.hide_viewport)
    data=bpy.data.cameras.new('97_両目撮影')
    cam=objects.new('97_両目撮影',data)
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
        with TemporaryDirectory(dir=out,prefix='97_撮影中_') as staging:
            stage=Path(staging)
            log=[]
            actual=0
            for mode,hairname in [('X','髪なし'),('X','髪あり'),('Y','髪あり')]:
                if mode=='Y' and y_error:continue
                try:
                    build['set_mode'](scene,mode)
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
                                stem=f'97_{mode}_{hairname}_{view}_{framing}_{name}'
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
                except Exception as exc:
                    if mode!='Y':raise
                    y_error=f'{type(exc).__name__}: {exc}'
                    log=[row for row in log if row['案']!='Y']
            count=sum(len(row['写真']) for row in log)
            assert (len(log),count)==((18,206) if y_error else (28,316))
            if not y_error:assert actual==304
            meta=stage/'97_撮影条件.json'
            meta.write_text(json.dumps({'実レンダー数':actual,'写真数':count,'Y実行エラー':y_error,'横一覧数':len(log),'XY比較数':2,'行':log},ensure_ascii=False,indent=2))
            subprocess.run([py,str(root/'97_shots.py'),'--rows97',str(stage)],env=env,check=True)
            verdict=json.loads((stage/'97_Y検査.json').read_text())
            final_mode=requested if verdict['提示可'] else 'X'
            if not verdict['提示可']:
                final_mode='X'
                log=[r for r in log if r['案']=='X']
            allowed={'97_Y検査.json','97_撮影条件.json'}
            allowed.update(n for row in log for n in (*row['写真'],row['一覧']))
            if verdict['提示可']:
                allowed.update(f'97_{v}_前後比較.png' for v in ('正面','45度'))
            for row in log:
                for name in [*row['写真'],row['一覧']]:
                    if not (stage/name).is_file():raise FileNotFoundError(stage/name)
            for name in allowed:
                if not (stage/name).is_file():raise FileNotFoundError(stage/name)
            # 過去の良否を取り違えないよう、前回97の提示分だけ旧版フォルダへ退避。
            previous=out/'97_撮影条件.json'
            if previous.is_file():
                old_meta=json.loads(previous.read_text())
                stale={n for row in old_meta['行'] for n in (*row['写真'],row['一覧'])}
                stale.update(f'97_{v}_前後比較.png' for v in ('正面','45度'))
                for name in stale-allowed:
                    path=out/name
                    if path.parent==out and path.name.startswith('97_') and path.is_file():
                        archive=out/'97_前回分';archive.mkdir(exist_ok=True);path.replace(archive/path.name)
            for name in sorted(allowed-{'97_撮影条件.json'}):(stage/name).replace(out/name)
            meta.replace(previous)
    finally:
        build['set_mode'](scene,final_mode)
        for k,old in saved:k.value=old
        (scene.camera,r.resolution_x,r.resolution_y,r.resolution_percentage,r.use_border,
         r.use_file_extension,r.filepath,fmt.file_format,r.pixel_aspect_x,r.pixel_aspect_y,
         r.use_multiview,hair.hide_render,hair.hide_viewport)=save
        objects.remove(cam,do_unlink=True)
        bpy.data.cameras.remove(data)
        bpy.context.view_layer.update()
    print('97 提示',len(log),'行 / Y',verdict['提示可'],out)

# Blenderのexecでは __name__ の値に依存しない。
import sys as _sys97
if len(_sys97.argv)==3 and _sys97.argv[1]=='--rows97':
    finish97(_sys97.argv[2])
elif globals().get('__name__')!='_97_library':
    shoot97(locals().get('HAIR_MODE','X'))

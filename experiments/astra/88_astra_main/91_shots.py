"""案Bの表情7組を89/90と同一カメラで撮る。眉倍率は任意の91_brow_buildで設定。"""
def shoot():
    import bpy, json, tempfile
    import numpy as np
    from pathlib import Path
    from mathutils import Vector
    root=Path('./work/mcp_workspace/88_astra_main')
    out=root/'91_shots';out.mkdir(exist_ok=True)
    objs=bpy.data.objects
    mouth=objs['口86_絵']
    if mouth.data.get('90_VARIANT')!='B' or not mouth.data.get('91口補正_SHA256'):
        raise ValueError('91_mouth_build.py を案Bで実行してください')
    for side in ('R','L'):
        mat=objs[f'目89_{side}_表情'].data.materials[0]
        if not any(n.type=='TEX_IMAGE' and n.image and Path(bpy.path.abspath(n.image.filepath)).parent.name=='91_assets'
                   for n in mat.node_tree.nodes):raise ValueError('91_eye_build.py を先に実行してください')
    if Path(bpy.data.materials['色_肌_顔'].node_tree.nodes['貼り_tex'].image.filepath).name!='face91_clean.png':
        raise ValueError('91_skin_build.py を先に実行してください')
    eyes=[objs['目89_'+s+'_表情'] for s in 'RL']
    brows=[objs['まゆ87_'+s] for s in 'RL']
    originals=[objs[n] for n in ('目84_まぶた','目84_二重','目84_黒目','目85_閉じ目',
                                 '目87L_まぶた','目87L_二重','目87L_黒目','目87L_閉じ目')]
    saved=[];inv=[];groups={};deltas={}
    for ob in [mouth,*eyes,*brows,*originals]:
        data=ob.data.shape_keys
        if not data:continue
        driven={f.data_path for f in data.animation_data.drivers} if data.animation_data else set()
        world=np.array(ob.matrix_world.to_3x3())
        def coords(key):
            a=np.empty(3*len(key.data),np.float32);key.data.foreach_get('co',a)
            return a.reshape(-1,3)
        for key in data.key_blocks[1:]:
            delta=(coords(key)-coords(key.relative_key))@world.T*1000
            deltas.setdefault(ob.name,[]).append((key,delta))
            length=np.linalg.norm(delta,axis=1)
            inv.append({'物体':ob.name,'キー':key.name,'最大mm':round(float(length.max()),4),'移動頂点数':int((length>.001).sum())})
            print(inv[-1])
            if key.path_from_id('value') not in driven:
                saved.append((key,key.value))
                groups.setdefault(key.name,[]).append(key)
    poses={
        '中立':{},'喜':{'笑い目':1,'にっこり':1,'まゆ_上げ':1},
        '怒':{'まゆ_怒り':1,'じと目':.5,'い':1},
        '哀':{'まゆ_困り':1,'まばたき':.3,'お':.4},
        '驚':{'おどろき':1,'まゆ_上げ':1,'あ':1},
        '笑い目だけ':{'笑い目':1},'にっこりだけ':{'にっこり':1},
    }
    for pose in poses.values():
        for name in pose:
            if name not in groups:raise ValueError(f'キーがありません: {name}')
    def apply(pose):
        for key,_ in saved:key.value=0
        for name,value in pose.items():
            for key in groups[name]:key.value=value
        bpy.context.view_layer.update()
    def displacement():
        result={}
        for ob,items in deltas.items():
            fields=[d*k.value for k,d in items if abs(k.value)>.00001 and not k.mute]
            if fields:result[ob]=round(float(np.linalg.norm(sum(fields),axis=1).max()),4)
        return result
    sc=bpy.context.scene;r=sc.render;fmt=r.image_settings
    hair=objs['C候補1 髪'];ref=objs.get('cam84')
    dat=ref.data.copy() if ref else bpy.data.cameras.new('表情91撮影')
    cam=objs.new('表情91撮影',dat);sc.collection.objects.link(cam)
    kept=(sc.camera,r.resolution_x,r.resolution_y,r.resolution_percentage,r.use_border,r.use_file_extension,r.filepath,fmt.file_format,hair.hide_render)
    report={'案':'B','眉倍率':{ob.name:ob.get('91_BROW_GAIN',1.) for ob in brows},'キー':inv,'表情':poses,'姿勢別最大mm':{}}
    try:
        sc.camera=cam;dat.type='ORTHO';dat.clip_start=.01;dat.clip_end=5
        r.resolution_x,r.resolution_y,r.resolution_percentage=760,560,100
        r.use_border=False;r.use_file_extension=True;fmt.file_format='PNG';hair.hide_render=True
        with tempfile.TemporaryDirectory(dir=out) as stage:
            tmp=Path(stage)
            for frame,view in [('顔全体','正面'),('顔全体','45度'),('口寄り','45度')]:
                face=frame=='顔全体'
                ctr=(0,-.075,1.43 if face else (1-736/1024+3.7467)/2.9124)
                dat.ortho_scale=.26 if face else .085
                d=Vector((0,-1,0) if view=='正面' else (1,-1,0)).normalized()
                cam.location=Vector(ctr)+d;cam.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler()
                for label in (poses if face else ['にっこりだけ']):
                    apply(poses[label])
                    if view=='正面':
                        mm=displacement();report['姿勢別最大mm'][label]=mm
                        print(label,poses[label],'物体別最大mm',mm)
                    path=tmp/f'{frame}_{view}_{label}.png';r.filepath=str(path)
                    bpy.ops.render.render(write_still=True)
                    if not path.is_file():raise IOError(path)
            files=list(tmp.glob('*.png'))
            if len(files)!=15:raise ValueError('写真の枚数が一致しません')
            (tmp/'キー実測.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
            for path in [*files,tmp/'キー実測.json']:path.replace(out/path.name)
    finally:
        for key,value in saved:key.value=value
        (sc.camera,r.resolution_x,r.resolution_y,r.resolution_percentage,r.use_border,r.use_file_extension,r.filepath,fmt.file_format,hair.hide_render)=kept
        objs.remove(cam,do_unlink=True);bpy.data.cameras.remove(dat)
        bpy.context.view_layer.update()
    print('依頼91　15枚',out)
shoot()

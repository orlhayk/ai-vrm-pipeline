# 依頼116: 書き出した VRM を読みもどして、表情ごとに撮る。撮った後は必ず 116 のファイルを開き直す（保存しない）。
import bpy,logging,io,contextlib,os
ST={'0ふつう':{},'1まばたき':{'blink_P':1,'blink_M':1},'2笑顔':{'smile_P':1,'smile_M':1,'nikkori':1,'brow_up':0.6},'3あ':{'aa':1},'4おどろき':{'wide_P':1,'wide_M':1,'brow_up':1},
    '5左を見る':{'lookLeft':1},'6じと目':{'jito_P':1,'jito_M':1},'7怒り':{'brow_angry':1},'8う':{'ou':1},'9片目':{'blink_P':1}}
def check(vrm,out,cams=('111_cam_上半身',),states=ST,res=(720,900),hide_hair=False):
    old=bpy.context.window.scene
    sc=bpy.data.scenes.new('確認'); bpy.context.window.scene=sc
    sc.render.engine=old.render.engine; sc.view_settings.view_transform=old.view_settings.view_transform; sc.world=old.world
    logging.disable(logging.ERROR); buf=io.StringIO()
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf): bpy.ops.import_scene.vrm(filepath=vrm)
    finally: logging.disable(logging.NOTSET)
    for n in set(cams)|{'色見本の光_前','色見本の光_後ろ'}: sc.collection.objects.link(bpy.data.objects[n])
    face=next(o for o in sc.objects if o.type=='MESH' and o.data.shape_keys and 'blink_P' in o.data.shape_keys.key_blocks)
    if hide_hair:
        for o in sc.objects:
            if o.type=='MESH' and '髪' in o.name: o.hide_render=True
    kb=face.data.shape_keys.key_blocks
    sc.render.resolution_x,sc.render.resolution_y=res; os.makedirs(out,exist_ok=True); n=0
    for cam in cams:
        sc.camera=bpy.data.objects[cam]
        for nm,st in states.items():
            for k in kb[1:]: k.value=st.get(k.name,0)
            sc.render.filepath=out+cam[8:]+'_'+nm+'.png'; bpy.ops.render.render(write_still=True); n+=1
    return n

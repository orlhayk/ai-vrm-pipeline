# 依頼111: 焼いた動きを、カメラごとに連番で撮る（タイマーで20枚ずつ）
import bpy, os, time
def render_all(tag, cams, f0, f1, res=(720,900), per=20):
    sc=bpy.context.scene; root='./work/mcp_workspace/111_yure/%s/'%tag
    log=root+'log.txt'; os.makedirs(root,exist_ok=True); open(log,'w').write('開始\n')
    jobs=[(c,f) for c in cams for f in range(f0,f1+1)]
    st={'i':0}
    def tick():
        try:
            sc.render.resolution_x,sc.render.resolution_y=res; sc.render.image_settings.file_format='PNG'
            for _ in range(per):
                if st['i']>=len(jobs):
                    open(log,'a').write('撮影完了\n'); return None
                c,f=jobs[st['i']]; sc.camera=bpy.data.objects[c]; sc.frame_set(f)
                d=root+c+'/'; os.makedirs(d,exist_ok=True)
                sc.render.filepath=d+'%04d.png'%f; bpy.ops.render.render(write_still=True); st['i']+=1
            open(log,'a').write('%d/%d\n'%(st['i'],len(jobs)))
        except Exception as e:
            open(log,'a').write('失敗 %r\n'%e); return None
        return 0.05
    bpy.app.timers.register(tick,first_interval=0.1)
    return len(jobs)

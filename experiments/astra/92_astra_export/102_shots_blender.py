"""司令役のBlenderでexec。専用表示ソフト不要。GPU再開は同じ版の欠けた写真だけ。"""
def schedule():
    import bpy,runpy,time,traceback,subprocess,os
    from pathlib import Path
    root=Path('./work/mcp_workspace/92_astra_export')
    C=runpy.run_path(str(root/'102_common.py'));G=runpy.run_path(str(root/'102_capture.py'))
    win=bpy.context.window;ns=bpy.app.driver_namespace
    if not win:raise RuntimeError('97を開く操作のあと、別のexecで実行してください')
    if ns.get('102_撮影中'):print('102撮影中');return
    if any(ns.get(k) for k in ('98_撮影中','99_撮影中','100_撮影中','101_撮影中','102_構築中')):raise RuntimeError('別の撮影または構築が進行中です')
    src=win.scene;col=bpy.data.collections.get('102_VRM試験')
    if C['sha'](Path(bpy.data.filepath))!=C['SOURCE_SHA'] or not all(src.objects[f'目89_{q}_表情'].material_slots[0].material.get('97_段') for q in 'RL'):raise ValueError('元97のシーンで実行してください')
    if not col or col.get('102_VRM_SHA256')!=C['sha'](C['VRM']) or col.get('102_組立台本')!=C['sha'](root/'102_vrm_test.py'):raise ValueError('102_vrm_test.pyの構築完了を確認してください')
    out=root/'102_shots_blender';base=out/C['version']();base.mkdir(parents=True,exist_ok=True)
    (out/'102_版.txt').write_text(base.name);logfile=out/'102_撮影.log'
    def log(s):
        print(s,flush=True)
        with logfile.open('a') as f:f.write(time.strftime('%H:%M:%S ')+s+'\n')
    plan=G['plan']()
    def run():
        for ver,conditions in plan.items():
            jobs=[]
            def add(k,p,raw,a,clip):
                name=f"{k}_{a}_{C['label'](p)}.png";dest=base/ver/clip/name
                if not dest.is_file():jobs.append((raw,a,clip=='広範囲',dest))
            for k,p,w,a,clip in conditions:add(k,p,w,a,clip)
            if not jobs:continue
            stage=G['Stage'](win,src)
            try:
                stage.enter();pose=G['load_model'](stage,ver);stage.leave()
                for i,(w,a,wide,dest) in enumerate(jobs):
                    if i%20==0:log(f'{ver} {i+1}/{len(jobs)}')
                    stage.enter();pose(w);stage.photo(dest,a,wide);stage.leave()
                    yield
            finally:stage.close()
        if C['version']()!=base.name:raise ValueError('撮影中に候補または台本が変わりました')
        env={k:v for k,v in os.environ.items() if k not in ('PYTHONPATH','PYTHONHOME')};env['PYTHONDONTWRITEBYTECODE']='1'
        for script in ('102_check.py',):
            with logfile.open('a') as f,subprocess.Popen([str(C['PYTHON']),'-B',str(root/script)],cwd=root,env=env,stdout=f,stderr=f) as process:
                start=time.monotonic()
                while process.poll() is None:
                    if time.monotonic()-start>300:process.kill();process.wait();raise TimeoutError(script)
                    yield
                if process.returncode:raise RuntimeError(script+' 失敗。102_撮影.log参照')
        log('GPU撮影・検査完了 '+str(base))
    jobs=run()
    def tick():
        try:
            if win.scene!=src:raise RuntimeError('元シーンが変更されました')
            with bpy.context.temp_override(window=win):next(jobs)
            return .08
        except StopIteration:pass
        except BaseException:log(traceback.format_exc())
        try:jobs.close()
        finally:ns.pop('102_撮影中',None)
        return None
    ns['102_撮影中']=True;bpy.app.timers.register(tick,first_interval=.25);log('1,269枚以内。撮影予約完了')
schedule()

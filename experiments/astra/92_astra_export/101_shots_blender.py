"""97を開く操作・101_vrm_test.pyとは別のMCP exec。完了時に比較ページを更新。"""
def schedule101():
    import bpy,runpy,traceback,time,subprocess,os,hashlib
    from pathlib import Path
    root=Path('./work/mcp_workspace/92_astra_export')
    suite=runpy.run_path(str(root/'101_suite.py'));G=runpy.run_path(str(root/'101_gpu.py'));C=suite['C']
    win=bpy.context.window;ns=bpy.app.driver_namespace
    if not win:raise RuntimeError('97を開いた操作とは別のexecで実行してください')
    if ns.get('101_組立中'):raise RuntimeError('101は構築中です。101_MCP進行.log参照')
    if ns.get('101_撮影中'):print('101撮影中');return
    if any(ns.get(k) for k in ('98_撮影中','99_撮影中','100_撮影中','100_診断中')):raise RuntimeError('他版の撮影中')
    src=win.scene
    if C['sha'](Path(bpy.data.filepath))!=C['SOURCE_SHA'] or not all(src.objects[f'目89_{s}_表情'].material_slots[0].material.get('97_段') for s in 'RL'):
        raise ValueError('元97のシーンで実行してください')
    native=bpy.data.collections.get('101_VRM試験')
    if not native or native.get('101_VRM_SHA256')!=C['sha'](C['VRM']) or native.get('101_組立台本')!=C['sha'](root/'101_vrm_test.py'):
        raise ValueError('101_vrm_test.pyの構築完了を待ってください')
    out=root/'101_shots_blender';base=out/suite['version']();base.mkdir(parents=True,exist_ok=True)
    (out/'101_版.txt').write_text(base.name)
    logfile=out/'101_撮影.log'
    def log(s):
        with logfile.open('a') as f:f.write(time.strftime('%H:%M:%S ')+s+'\n')
        print(s,flush=True)
    def queue():
        for phase,jobs in suite['tasks']():
            missing=[job for job in jobs if any(not (base/f).is_file() for f,_,_ in job[2])]
            if not missing:continue
            s=G['CameraScene'](src,win);model=None
            try:
                s.enter()
                path=root/'100_試験.vrm' if phase=='100原因' else root/'101_切抜候補.vrm' if phase.startswith('切抜') else C['VRM']
                model=G['Model'](s,path,native if phase.startswith('折畳') else None)
                s.leave()
                for i,(raw,variant,shots) in enumerate(missing):
                    s.enter();model.pose(raw,variant)
                    for f,a,wide in shots:s.photo(base/f,a,wide)
                    s.leave()
                    if i%5==0:log(f'{phase} {i+1}/{len(missing)}')
                    yield
            finally:
                if model:model.restore()
                s.close()
        if suite['version']()!=base.name:raise ValueError('撮影中に台本またはVRMの版が変わりました。再実行してください')
        env={k:v for k,v in os.environ.items() if k not in ('PYTHONHOME','PYTHONPATH')};env['PYTHONDONTWRITEBYTECODE']='1'
        for script in ('101_vrm_shots.py','101_照合.py','101_check.py'):
            with logfile.open('a') as logs:
                with subprocess.Popen([str(C['PYTHON']),'-B',str(root/script)],cwd=root,env=env,stdout=logs,stderr=logs) as proc:
                    start=time.monotonic()
                    while proc.poll() is None:
                        if time.monotonic()-start>360:
                            proc.kill();proc.wait();raise TimeoutError(script)
                        yield
                    if proc.returncode:raise RuntimeError(script+' 失敗。撮影ログ参照')
        log('撮影・検査完了 '+str(base))
    job=queue()
    def tick():
        try:
            if win.scene!=src:raise RuntimeError('元シーン変更。写真は保持しました')
            with bpy.context.temp_override(window=win):next(job)
            return .12
        except StopIteration:pass
        except BaseException:log(traceback.format_exc())
        try:job.close()
        finally:ns.pop('101_撮影中',None)
        return None
    ns['101_撮影中']=True;bpy.app.timers.register(tick,first_interval=.25)
    log('予約完了。再実行時は同じ版の残りから撮影')
schedule101()

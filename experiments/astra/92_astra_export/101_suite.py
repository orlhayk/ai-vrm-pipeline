"""共通の撮影表と版。メイン検査には以前と同じ297条件だけを入れる。"""
import runpy,hashlib
from pathlib import Path
root=Path('./work/mcp_workspace/92_astra_export')
C=runpy.run_path(str(root/'101_common.py'))
def version():
    files=('101_折畳候補.vrm','101_切抜候補.vrm','100_試験.vrm','101_common.py','101_vrm_test.py','101_gpu.py','101_suite.py','101_shots_blender.py')
    return hashlib.sha256(''.join(C['sha'](root/f) for f in files).encode()).hexdigest()[:16]
def ab():
    selected=[(k,p,{k:p/100}) for k in ('happy','angry','smile','ih','aa','blink','sad','surprised') for p in (0,25,50,75,100)]
    manifest=C['read'](C['VRM'])[0]['asset']['extras']['selection101']
    for k in ('happy','angry','aa','blink'):
        levels=sorted({r['t'] for r in (manifest['eyes']['R'] if k!='aa' else manifest['mouth']) if r.get('group',k)==k or not r['t']})
        midpoints=[(a+b)*50 for a,b in zip(levels,levels[1:])]
        mid=min(midpoints,key=lambda p:abs(p-50))
        selected.extend((k,p,{k:p/100}) for p in (mid-.01,mid,mid+.01))
    return selected
def tasks():
    # job = raw, object ablation, unique tuple of paths/angle/clip
    for phase,rows in [('100原因',[(k,50,{k:.5}) for k in ('happy','angry')]),('折畳',C['cases']()),('折畳境界',ab()),('切抜',ab()),('切抜全域',C['cases']())]:
        jobs=[]
        for key,p,raw in rows:
            variants=('all','no_future','no_past','no_peers','stage_only','winner_only','narrow') if phase=='100原因' else ('all',)
            for variant in variants:
                shots=[]
                for wide,clip in [(False,'標準'),(True,'広範囲')]:
                    if variant=='narrow' and wide:continue
                    for a in (0,45):
                        prefix=clip if phase=='折畳' else f'{phase}/{clip}'
                        label=key if phase!='100原因' else f'{key}_{variant}'
                        shots.append((f"{prefix}/{label}_{a}_{C['label'](p)}.png",a,None if variant=='narrow' else wide))
                jobs.append((raw,variant,shots))
        if phase in ('折畳境界','切抜'):
            for key in ('aa','blink'):
                for pct in (0,25,50,75,100):
                    shots=[(f'{phase}/補間故障/{clip}/{key}_{a}_{pct}.png',a,w) for w,clip in [(False,'標準'),(True,'広範囲')] for a in (0,45)]
                    jobs.append(({key:.5},f'cross/{key}/{pct/100}',shots))
        yield phase,jobs

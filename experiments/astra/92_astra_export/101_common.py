"""101の保存版・入力変換・同条件の撮影表。Blender不要。"""
from pathlib import Path
import hashlib,runpy,math
ROOT=Path('./work/mcp_workspace/92_astra_export')
C100=runpy.run_path(str(ROOT/'100_common.py'))
SOURCE,SOURCE_SHA,PYTHON,BONES,read,view,access,write,EXPRS,VOWELS,EMOTIONS,effective,label,cases=(C100[k] for k in ('SOURCE','SOURCE_SHA','PYTHON','BONES','read','view','access','write','EXPRS','VOWELS','EMOTIONS','effective','label','cases'))
VRM=ROOT/'101_折畳候補.vrm'; OUTPUT=ROOT/'101_試験.vrm'; PARK=(0.03125, 1.5, -0.015625)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def inputs_digest():
    return hashlib.sha256(''.join(sha(ROOT/n) for n in ('101_common.py','101_build.py','100_試験.vrm','98_段の実測.json','99_目の段表.json','入力/kouho6_97.blend')).encode()).hexdigest()
def resolve(manifest,raw):
    """同点は先に登録した小さい番号。目と口の所有権をフレーム単位で一度だけ確定。"""
    w={k:min(1.,max(0.,float(v))) for k,v in raw.items() if k in EXPRS}
    controls={k:dict(overrideBlink='block',overrideMouth='blend') for k in EMOTIONS}
    w=effective(w,{k:controls.get(k,{}) for k in w})
    mouth=[w.get(k,0.) for k in VOWELS]
    for k,(_,m,z,_) in EMOTIONS.items():mouth[VOWELS.index(m)]+=z*w.get(k,0.)
    total=sum(mouth)
    if total>1:mouth=[x/total for x in mouth]
    stage=min(manifest['mouth'],key=lambda s:round(abs(s['t']-min(total,1)),12))
    owner=min(stage['cards'],key=lambda c:round(sum((a-b)**2 for a,b in zip(c['q'],mouth)),12))
    result={owner['expr']:1.} if owner['expr'] else {}
    for side,rows in manifest['eyes'].items():
        levels={'blink':min(1.,w.get('blink',0)+w.get('blinkLeft' if side=='R' else 'blinkRight',0)+.3*w.get('sad',0)),**{k:w.get(k,0) for k in ('happy','angry','surprised')}}
        group=max(levels,key=levels.get);level=levels[group]
        choices=[r for r in rows if r['group']==group or not r['t']]
        chosen=min(choices,key=lambda r:round(abs(r['t']-level),12))
        if chosen['expr']:result[chosen['expr']]=1.
    for k,(_,_,_,brow) in EMOTIONS.items():
        if w.get(k,0):result['brow_'+brow]=min(1,result.get('brow_'+brow,0)+w[k])
    return result
def depth_mm(near,far,z,bits,orthographic=False):
    levels=2**bits-1
    if orthographic:return 1000*(far-near)/levels
    # Exact distance to the next code at this z, ordinary fixed-point perspective Z.
    return 1000*(1/(1/z-(far-near)/(far*near*levels))-z)

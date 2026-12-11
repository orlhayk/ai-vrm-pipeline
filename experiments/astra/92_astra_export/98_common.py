from pathlib import Path
import runpy
_base=runpy.run_path(str(Path('./work/mcp_workspace/92_astra_export/95_common.py')))
ROOT=_base['ROOT'];SOURCE=_base['SOURCE'];SOURCE_SHA=_base['SOURCE_SHA'];BONES=_base['BONES']
read,view,access,write=(_base[k] for k in ('read','view','access','write'))
PYTHON=Path.home()/'Studio/projects/line-stamp/.venv/bin/python'
VRM=ROOT/'98_試験.vrm'
VOWELS=('aa','ih','ou','ee','oh','smile')
EMOTIONS={'happy':('happy','smile',1,'まゆ_上げ'),'angry':('angry','ih',1,'まゆ_怒り'),
          'sad':('blink','oh',.4,'まゆ_困り'),'surprised':('surprised','aa',1,'まゆ_上げ')}
EXPRS=('blink','blinkLeft','blinkRight',*VOWELS,*EMOTIONS)
MIX={'aa35_ih35':{'aa':.35,'ih':.35},'aa100_ih100':{'aa':1,'ih':1},'aa50_ih50':{'aa':.5,'ih':.5},'aa75_ih25':{'aa':.75,'ih':.25},
     'aa25_ih75':{'aa':.25,'ih':.75},'ou50_oh50':{'ou':.5,'oh':.5},
     'happy50_blink100':{'happy':.5,'blink':1},'happy100_blink100':{'happy':1,'blink':1}}
def cases(blink_step=2.5):
    if not .1<=blink_step<=100:raise ValueError('0.1〜100%を指定してください')
    def steps(step):return sorted({0.,100.,*(round(i*step,4) for i in range(int(100/step)+1))})
    ret=[]
    for name in EXPRS:
        vals=steps(blink_step) if name=='blink' else steps(2.5 if name=='aa' else 25)
        if name=='blink':vals=sorted({*vals,*(6.25+12.5*i+d for i in range(8) for d in (-.1,0,.1))})
        ret.extend((name,p,{name:p/100}) for p in vals)
    ret.extend((n,100,v) for n,v in MIX.items())
    return ret
def label(p):return ('%06.2f'%p).replace('.','p')
def effective(raw,presets):
    weights=dict(raw)
    for group,field in [(('blink','blinkLeft','blinkRight'),'overrideBlink'),(VOWELS[:5],'overrideMouth')]:
        overrides=[(v,presets[k].get(field)) for k,v in raw.items() if k not in group]
        factor=0 if any(v>0 and s=='block' for v,s in overrides) else max(0,1-sum(v for v,s in overrides if s=='blend'))
        for k in group:
            if k in weights:weights[k]*=factor
    return weights
def inputs_digest():
    import hashlib,json
    art=ROOT.parent/'88_astra_main'
    rows=json.loads((ROOT/'98_目の段表.json').read_text())
    paths=[SOURCE,ROOT/'95_試験.vrm',*(ROOT/n for n in ('98_common.py','98_build.py','98_mouth.py','95_build.py','95_common.py','92_glb_writer.py','92_blend_read.py','入力/92_mouth_build.py','98_目の段表.json')),
           art/'92_ocular/face92_clean.png',art/'入力/84_eye/eye84_curves.json',art/'入力/87_eyeL/curves.json',
           *(art/'90_assets'/n for n in ('mouth90_neutral.png','mouth_erase_mask.png','mouth_clean_rgb.png')),
           *(art/'92_mouth'/(n+'_'+s+'.png') for n in ('omega','pen','a','i','u','e','o') for s in ('rgb','mask')),
           *(art/'89_assets'/('brow_'+side+'_'+s+'.png') for side in 'LR' for s in ('rgb','mask')),
           *(ROOT/row['file'] for group in rows.values() for row in group)]
    h=hashlib.sha256()
    for p in sorted(set(paths)):
        h.update(str(p).encode());h.update(hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()

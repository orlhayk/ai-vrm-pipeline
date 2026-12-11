"""99専用。97保存版、撮影条件、表情が動かす絵の座標。"""
from pathlib import Path
import hashlib,json,runpy
root=Path('./work/mcp_workspace/92_astra_export')
old=runpy.run_path(str(root/'98_common.py'))
ROOT=root;SOURCE=root/'入力/kouho6_97.blend'
SOURCE_SHA='e2101b66c219952eb6ebece6db7b397cb4a2aaca3082a790a081c5183723a72f'
VRM=root/'99_試験.vrm'
read,view,access,write,BONES,PYTHON,VOWELS,EMOTIONS,EXPRS,effective,label=(old[k] for k in ('read','view','access','write','BONES','PYTHON','VOWELS','EMOTIONS','EXPRS','effective','label'))
ART=ROOT.parent/'88_astra_main'
RING={'aa':(20,0),'ih':(20,20),'ee':(0,20),'ou':(-20,0),'oh':(-20,-20),'smile':(0,-20)}
def mouth_vectors():
    return {**RING,**{k:tuple(w*v for v in RING[m]) for k,(_,m,w,_) in EMOTIONS.items()}}
def eye_vectors(side):
    return {'blink':(0,20),('blinkLeft' if side=='R' else 'blinkRight'):(0,20),'happy':(20,0),'angry':(-20,0),'sad':(0,6),'surprised':(0,-20)}
def cases():
    rows=[(k,p,{k:p/100}) for k in EXPRS for p in range(0,101,5)]
    for a,b in [('aa','ih'),('aa','happy'),('blink','happy'),('angry','ih')]:
        for x,y in [(25,75),(50,50),(75,25),(100,50),(50,100),(100,100)]:
            rows.append((f'{a}{x}_{b}{y}',100,{a:x/100,b:y/100}))
    return rows
def inputs_digest():
    table=json.loads((root/'99_目の段表.json').read_text())
    paths=[SOURCE,root/'95_試験.vrm',*(root/n for n in ('99_common.py','99_build.py','99_surface.py','99_目の段表.json','98_common.py','98_mouth.py','95_build.py','95_common.py','92_glb_writer.py','92_blend_read.py','入力/92_mouth_build.py','入力/97_build.py','入力/97_eye_art.py')),
           ART/'92_ocular/face92_clean.png',*(ART/'90_assets'/n for n in ('mouth90_neutral.png','mouth_clean_rgb.png','mouth_erase_mask.png')),
           *(ART/'92_mouth'/(n+'_'+s+'.png') for n in ('omega','pen','a','i','u','e','o') for s in ('rgb','mask')),
           *(ART/'89_assets'/('brow_'+side+'_'+s+'.png') for side in 'LR' for s in ('rgb','mask')),
           *(root/r['file'] for rows in table.values() for r in rows)]
    h=hashlib.sha256()
    for p in sorted(set(paths)):h.update(str(p).encode());h.update(hashlib.sha256(p.read_bytes()).digest())
    return h.hexdigest()

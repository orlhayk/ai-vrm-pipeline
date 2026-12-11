"""102の入力と撮影表。司令役のMCPからも同じ表を使う。"""
from pathlib import Path
import hashlib,runpy
ROOT=Path('./work/mcp_workspace/92_astra_export')
old=runpy.run_path(str(ROOT/'99_common.py'))
SOURCE,SOURCE_SHA,PYTHON,BONES,VOWELS,EMOTIONS,EXPRS,read,view,access,write,cases,label,effective=(old[k] for k in ('SOURCE','SOURCE_SHA','PYTHON','BONES','VOWELS','EMOTIONS','EXPRS','read','view','access','write','cases','label','effective'))
VRM=ROOT/'102_試験.vrm'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def inputs_digest():
    return hashlib.sha256(''.join(sha(ROOT/f) for f in ('99_試験.vrm','100_試験.vrm','102_common.py','102_build.py','102_eye_surface.py','102_eyes.py','99_構造.json','99_目の段表.json','入力/kouho6_97.blend')).encode()).hexdigest()
def gallery():return [(k,p,{k:p/100}) for k in ('happy','angry','smile','ih') for p in (25,50,75)]+[('aa',p,{'aa':p/100}) for p in (0,50,100)]
def version():
    files=['102_試験.vrm','102_vrm_test.py','102_shots_blender.py','102_capture.py','99_shots_blender.py','100_shots_blender.py','99_試験.vrm','100_試験.vrm','102_common.py']
    return hashlib.sha256(''.join(sha(ROOT/f) for f in files).encode()).hexdigest()[:16]

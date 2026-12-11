"""100の入力・撮影条件。各試験の正本は書き換えない。"""
from pathlib import Path
import hashlib,runpy
ROOT=Path('./work/mcp_workspace/92_astra_export')
base=runpy.run_path(str(ROOT/'99_common.py'))
SOURCE,SOURCE_SHA,PYTHON,BONES,read,view,access,write,EXPRS,VOWELS,EMOTIONS,effective,label,cases=(base[k] for k in ('SOURCE','SOURCE_SHA','PYTHON','BONES','read','view','access','write','EXPRS','VOWELS','EMOTIONS','effective','label','cases'))
VRM=ROOT/'100_試験.vrm'
def inputs_digest():
    h=hashlib.sha256(base['inputs_digest']().encode())
    for n in ('100_common.py','100_build.py','98_試験.vrm','98_段の実測.json','98_build.py','99_試験.vrm'):
        h.update(hashlib.sha256((ROOT/n).read_bytes()).digest())
    return h.hexdigest()

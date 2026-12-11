"""101の実ファイルを読み、99と同じ594枚の基準写真を生成する。"""
from importlib import import_module
from pathlib import Path
import hashlib,json
C=import_module('101_common');R=import_module('98_vrm_shots')
def shots(model,out):
    out.mkdir(exist_ok=True)
    ptr=out/'101_版.txt'
    digest=hashlib.sha256(model.read_bytes()).hexdigest()
    if ptr.is_file() and ptr.read_text()==digest and all((out/f'{k}_{a}_{C.label(p)}.png').is_file() for k,p,_ in C.cases() for a in (0,45)):return
    ptr.unlink(missing_ok=True)
    reader=R.Reader(model)
    manifest=C.read(model)[0]["asset"]["extras"]["selection101"]
    for i,(key,p,w) in enumerate(C.cases()):
        parts=[part for part in reader.pose(C.resolve(manifest,w)) if (part[0].max(0)-part[0].min(0)).max()>1e-6]
        for a in (0,45):reader.photo(parts,a).save(out/f'{key}_{a}_{C.label(p)}.png')
        if i%50==0:print('CPU',i+1,flush=True)
    if digest!=hashlib.sha256(model.read_bytes()).hexdigest():raise RuntimeError('撮影中にVRMが変わった')
    ptr.write_text(digest)
    (out/'101_撮影条件.json').write_text(json.dumps(C.cases()))
if __name__=='__main__':
    shots(C.VRM,C.ROOT/'101_shots')
    shots(C.ROOT/'101_切抜候補.vrm',C.ROOT/'101_切抜CPU')

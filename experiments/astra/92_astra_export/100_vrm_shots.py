"""100の実ファイルを読み、99と同じ594枚の基準写真を生成する。"""
from importlib import import_module
from pathlib import Path
import hashlib,json
C=import_module('100_common');R=import_module('98_vrm_shots')
def main():
    out=C.ROOT/'100_shots';out.mkdir(exist_ok=True)
    ptr=out/'100_版.txt';ptr.unlink(missing_ok=True)
    digest=hashlib.sha256(C.VRM.read_bytes()).hexdigest()
    reader=R.Reader(C.VRM)
    for i,(key,p,w) in enumerate(C.cases()):
        parts=reader.pose(w)
        for a in (0,45):reader.photo(parts,a).save(out/f'{key}_{a}_{C.label(p)}.png')
        if i%50==0:print('CPU',i+1,flush=True)
    if digest!=hashlib.sha256(C.VRM.read_bytes()).hexdigest():raise RuntimeError('撮影中にVRMが変わった')
    ptr.write_text(digest)
    (out/'100_撮影条件.json').write_text(json.dumps(C.cases()))
if __name__=='__main__':main()

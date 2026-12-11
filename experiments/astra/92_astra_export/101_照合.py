from importlib import import_module
import json,random
C=import_module('101_common')
m=C.read(C.VRM)[0]['asset']['extras']['selection101']
tests=[w for k,p,w in C.cases()]
for k in C.EXPRS:
    for name,rows in [('mouth',m['mouth']),*m['eyes'].items()]:
        levels=sorted({r['t'] for r in rows if name=='mouth' or r['group']==k or r['group']=='blink' and k.startswith('blink')})
        for a,b in zip(levels,levels[1:]):
            tests.extend({k:(a+b)/2+x} for x in (-.000001,0,.000001))
rng=random.Random(101)
tests.extend({k:rng.random() for k in rng.sample(C.EXPRS,rng.randint(2,5))} for i in range(1000))
(C.ROOT/'101_照合条件.json').write_text(json.dumps([(w,C.resolve(m,w)) for w in tests],ensure_ascii=False))

# Blender の PATH に nvm が無くても、導入済みの Node を使う。
import os,shutil,subprocess
from pathlib import Path
node=shutil.which('node')
if not node:
    installs=list((Path.home()/'.nvm/versions/node').glob('v*/bin/node'))
    if not installs:raise FileNotFoundError('既設のNodeを見つけられません')
    node=str(max(installs,key=lambda p:tuple(map(int,p.parents[1].name[1:].split('.')))))
for args in ([],['--cut']):
    subprocess.run([node,str(C.ROOT/'101_読戻し.mjs'),*args],cwd=C.ROOT,check=True,timeout=90)

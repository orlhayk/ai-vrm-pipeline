"""Blenderを経由せず、VRMの画像、骨、表情束、MASKを使って撮影する。"""
from importlib import import_module
from pathlib import Path
import argparse,ctypes,hashlib,io,json,math,os,subprocess,tempfile
import numpy as np
from PIL import Image
C=import_module('98_common');M=import_module('98_mouth')
OUT=C.ROOT/'98_shots'
def raster():
    source=C.ROOT/'98_raster.cpp'
    lib=C.ROOT/('98_raster_'+hashlib.sha256(source.read_bytes()).hexdigest()[:12]+'.dylib')
    if not lib.exists():
        with tempfile.TemporaryDirectory(prefix='98_コンパイル_',dir=C.ROOT) as tmp:
            fn=Path(tmp)/lib.name
            subprocess.run(['/usr/bin/clang++','-std=c++17','-O3','-dynamiclib',str(source),'-o',str(fn)],check=True,
                      env={**os.environ,'TMPDIR':tmp,'CLANG_MODULE_CACHE_PATH':tmp})
            fn.replace(lib)
    f=ctypes.CDLL(str(lib)).draw98
    ptr=ctypes.c_void_p;integer=ctypes.c_int;real=ctypes.c_double
    f.argtypes=[integer,integer,ptr,ptr,ptr,ptr,integer,ptr,integer,integer,ptr,integer,real,real];f.restype=None
    return f
class Reader:
    def __init__(self,model):
        self.f=raster();doc,buf=C.read(model)
        ext=doc['extensions']['VRMC_vrm'];assert ext['specVersion']=='1.0'
        self.exp={**ext['expressions']['preset'],**ext['expressions'].get('custom',{})}
        def acc(i):
            a=doc['accessors'][i];n={'VEC3':3,'VEC2':2,'SCALAR':1,'VEC4':4,'MAT4':16}[a['type']]
            return np.frombuffer(C.view(doc,buf,a['bufferView']),dtype={5126:'<f4',5125:'<u4',5121:'u1',5123:'<u2'}[a['componentType']]).reshape(a['count'],n)
        self.mat=[];self.parts=[]
        for m in doc['materials']:
            p=m['pbrMetallicRoughness'];im=doc['images'][doc['textures'][p['baseColorTexture']['index']]['source']]
            self.mat.append((np.asarray(Image.open(io.BytesIO(C.view(doc,buf,im['bufferView']))).convert('RGBA')),
                             ['OPAQUE','MASK','BLEND'].index(m.get('alphaMode','OPAQUE')),p.get('baseColorFactor',[1]*4)[3],m.get('alphaCutoff',.5)))
        world={}
        def visit(i,parent):
            n=doc['nodes'][i];t=np.eye(4);t[:3,3]=n.get('translation',[0]*3)
            if any(k in n for k in ('rotation','scale','matrix')):raise ValueError('未対応の姿勢')
            world[i]=parent@t
            for kid in n.get('children',[]):visit(kid,world[i])
        for i in doc['scenes'][0]['nodes']:visit(i,np.eye(4))
        for ni,node in enumerate(doc['nodes']):
            if 'mesh' not in node:continue
            prim,=doc['meshes'][node['mesh']]['primitives'];a=prim['attributes']
            skin=doc['skins'][node['skin']];inverse=acc(skin['inverseBindMatrices']).reshape(-1,4,4).transpose(0,2,1)
            assert np.allclose([world[j]@im for j,im in zip(skin['joints'],inverse)],np.eye(4),atol=1e-6)
            assert np.allclose(acc(a['WEIGHTS_0']).sum(1),1) and acc(a['JOINTS_0']).max()<len(skin['joints'])
            self.parts.append((ni,prim['material'],acc(a['POSITION']).astype('d'),acc(a['TEXCOORD_0']),acc(prim['indices']).ravel(),[acc(t['POSITION']) for t in prim.get('targets',[])]))
        self.parts.sort(key=lambda p:self.mat[p[1]][1])
    def pose(self,raw):
        w=C.effective(raw,self.exp);morph={};opacity=[v[2] for v in self.mat]
        for k,v in w.items():
            e=self.exp[k]
            for b in e['morphTargetBinds']:
                key=(b['node'],b['index']);morph[key]=morph.get(key,0)+v*b['weight']
            for b in e.get('materialColorBinds',[]):
                m=b['material'];opacity[m]+=v*(b['targetValue'][3]-self.mat[m][2])
        parts=[]
        for n,m,pos,uv,ix,keys in self.parts:
            alpha=max(0,opacity[m]);pic,mode,_,cut=self.mat[m]
            if mode==1 and alpha<cut:continue
            xyz=pos.copy()
            for j,delta in enumerate(keys):
                if (v:=morph.get((n,j),0)):xyz+=v*delta
            parts.append((xyz,uv,ix,pic,mode,cut,alpha))
        return parts
    def photo(self,parts,angle,close=False):
        w,h,span,cy,cz=(M.W,M.H,M.SPAN,M.CY,M.CZ) if close else (440,440,.30,1.461,.03)
        rgb=np.empty((h,w,3),dtype='f');rgb[:]=M.LINEAR[[223,218,213]];depth=np.full((h,w),-np.inf)
        s,c=math.sin(math.radians(angle)),math.cos(math.radians(angle))
        for xyz,uv,ix,tex,mode,cut,alpha in parts:
            x,y,z=xyz.T;cam=np.column_stack((w/2+(x*c-(z-cz)*s)*w/span,h/2-(y-cy)*w/span,x*s+(z-cz)*c,uv))
            self.f(w,h,rgb.ctypes.data,depth.ctypes.data,cam.ctypes.data,ix.ctypes.data,len(ix),tex.ctypes.data,
                   tex.shape[1],tex.shape[0],M.LINEAR.ctypes.data,mode,alpha,cut)
        return M.encode(rgb)
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--blink-step',type=float,default=2.5);ap.add_argument('--version',choices=('95','98'),default='98');args=ap.parse_args()
    out=OUT if args.version=='98' else C.ROOT/'98_95境界CPU';out.mkdir(exist_ok=True)
    viewer=Reader(C.ROOT/f'{args.version}_試験.vrm');cases=C.cases(args.blink_step)
    if args.version=='95':cases=[v for v in cases if v[0]=='blink']
    for i,(name,p,weights) in enumerate(cases):
        pose=viewer.pose(weights)
        for a in (0,45):
            stem=f'{name}_{a}_{C.label(p)}.png';viewer.photo(pose,a).save(out/stem)
            if name in (*C.VOWELS,*C.MIX,'happy'):
                viewer.photo(pose,a,True).save(out/('口_'+stem))
        if i%20==0:print('VRM撮影',i+1,'/',len(cases),flush=True)
    (out/'98_撮影条件.json').write_text(json.dumps(cases,ensure_ascii=False))
    print('VRM撮影完了',2*len(cases),flush=True)
if __name__=='__main__':main()

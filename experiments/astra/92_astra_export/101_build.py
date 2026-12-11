"""100の書き出した位置・絵を用い、選ばれた1枚だけを表示位置へ移すVRM。"""
from importlib import import_module
from pathlib import Path
from copy import deepcopy
import sys,json,hashlib
import numpy as np
C=import_module('101_common');W=import_module('98_build').B.W
def clearance(p,tri):
    a,b,c=tri.transpose(1,0,2);u=b-a;v=c-a;n=np.cross(u,v);norm=(n*n).sum(1)
    signed=((p-a)*n).sum(1);plane=a+(p-a)-n*(signed/np.maximum(norm,1e-30))[:,None]
    valid=norm>1e-24
    dist=np.full(len(a),np.inf)
    for x,y in ((a,b),(b,c),(c,a)):
        e=y-x;f=((p-x)*e).sum(1)/np.maximum((e*e).sum(1),1e-30)
        closest=x+e*np.clip(f,0,1)[:,None]
        dist=np.minimum(dist,np.linalg.norm(p-closest,axis=1))
        valid &= (np.cross(e,plane-x)*n).sum(1)>=-1e-22
    dist[valid]=np.minimum(dist[valid],abs(signed[valid])/np.sqrt(norm[valid]))
    hits=[]
    for direction in np.vstack((np.eye(3),-np.eye(3))):
        normal=np.cross(direction,v);det=(u*normal).sum(1);nz=abs(det)>1e-12;inv=1/np.where(nz,det,1)
        s=p-a;h=(s*normal).sum(1)*inv;q=np.cross(s,u);j=(q*direction).sum(1)*inv;t=(v*q).sum(1)*inv
        hits.append(len(np.unique(np.round(t[nz&(h>=0)&(j>=0)&(h+j<=1)&(t>0)],7))))
    return float(dist.min()),hits
def make(path,cutout=False):
    signature=C.inputs_digest();old,raw=C.read(C.ROOT/'100_試験.vrm');d=W['Document']()
    if old['asset']['extras']['source97SHA256']!=C.SOURCE_SHA:raise ValueError('100の元97が不一致')
    pos=lambda i:np.asarray(C.access(old,raw,i),dtype=float)
    oldex=old['extensions']['VRMC_vrm']['expressions'];oldex={**oldex['preset'],**oldex['custom']}
    stages=json.loads((C.ROOT/'98_段の実測.json').read_text())
    manifest=dict(mouth=[dict(t=t/100,cards=[]) for t in stages['percent']],eyes={'L':[],'R':[]})
    d.data=deepcopy(old);d.data['asset']['extras']['buildInputsSHA256']=signature
    d.data['asset']['generator']='候補6 101 single-frame selection'
    # Repack only referenced accessors and views so obsolete morph targets aren't shipped.
    for name in ('accessors','bufferViews'):d.data[name]=[]
    def copy_view(i):
        v=old['bufferViews'][i];return d.view(bytes(C.view(old,raw,i)),v.get('target'))
    def copy_acc(i):
        a=dict(old['accessors'][i]);a['bufferView']=copy_view(a['bufferView']);return d.add('accessors',a)
    for skin in d.data['skins']:
        skin['inverseBindMatrices']=copy_acc(skin['inverseBindMatrices']);skin['name']='101_試験骨'
    for im in d.data['images']:
        im['bufferView']=copy_view(im['bufferView']);im['name']=im['name'].replace('100_','101_').replace('95_','101_')
    for m in d.data['materials']:m['name']=m['name'].replace('100_','101_')
    ext=d.data['extensions']['VRMC_vrm'];ext['meta'].update(name='候補6 配信試験101',version='101')
    groups=ext['expressions']={'preset':{},'custom':{}};custom=groups['custom']
    ref=lambda ni:dict(node=ni,index=0,weight=1)
    standby={};neutral={};roles={};parent={};park=np.array(C.PARK);headtri=None
    for ni,node in enumerate(d.data['nodes']):
        node['name']=node['name'].replace('100_','101_')
        if 'mesh' not in node:continue
        name=node['name'][4:];md=d.data['meshes'][node['mesh']];md['name']=node['name']
        p,=md['primitives'];org=old['meshes'][node['mesh']]['primitives'][0]
        p['attributes']={k:copy_acc(i) for k,i in org['attributes'].items() if k!='POSITION'};p['indices']=copy_acc(org['indices'])
        xyz=pos(org['attributes']['POSITION']);mat=d.data['materials'][p['material']]
        if name=='頭':headtri=xyz[pos(org['indices']).astype(int).ravel().reshape(-1,3)]
        if not name.startswith(('口_','眼_')):
            p['attributes']['POSITION']=copy_acc(org['attributes']['POSITION'])
            for target in p.get('targets',[]):target['POSITION']=copy_acc(target['POSITION'])
            continue
        if name.startswith('口_'):
            _,s,i=name.split('_');s,i=int(s),int(i);role='mouth'
            t=stages['percent'][s]/100
            q=[v for v in stages['directions'] if abs(sum(v)-t)<1e-6][i]
            expr=f'm{s:02}_{i:02}' if s else ''
            # Re-evaluate at the recorded weights, preserving the approved support depth.
            coeff=np.zeros(len(org.get('targets',[])))
            for k,w in zip(C.VOWELS,q):
                for bind in oldex[k]['morphTargetBinds']:
                    if bind['node']==ni:coeff[bind['index']]+=w*bind['weight']
            manifest['mouth'][s]['cards'].append(dict(q=q,expr=expr,node=ni))
            # Mouth tiles in 100 are RGB. Cutout to hide future stages is no longer needed.
            mat['alphaMode']='OPAQUE';mat.pop('alphaCutoff',None)
        else:
            _,side,g,s=name.split('_');t=int(s)/100;role=side
            expr=f'e{side}_{g}{int(s):03}' if t else ''
            manifest['eyes'][side].append(dict(group=g,t=t,expr=expr,node=ni))
            coeff=[t]*len(org.get('targets',[]))
        for w,target in zip(coeff,org.get('targets',[])):
            if w:xyz+=w*pos(target['POSITION'])
        mat['pbrMetallicRoughness'].pop('baseColorFactor',None)
        # Shared binary grid makes the neutral card plus its float32 delta collapse exactly.
        # Rounding error below 0.00012 mm per axis in display position.
        xyz=np.rint(xyz*2**22)/2**22
        parked=np.broadcast_to(park,xyz.shape)
        if cutout:
            parked=park+xyz-(xyz.max(0)+xyz.min(0))/2
            if role=='mouth':
                import io
                from PIL import Image
                from scipy.ndimage import binary_dilation,binary_fill_holes
                ti=mat['pbrMetallicRoughness']['baseColorTexture']['index']
                ii=old['textures'][ti]['source'];src=old['images'][ii]
                pic=Image.open(io.BytesIO(C.view(old,raw,src['bufferView']))).convert('RGB')
                rgb=np.asarray(pic,dtype=float)
                # Dark/red lip outline, retained antialiasing margin, enclosed tooth and tongue.
                ink=(rgb[:,:,1]<183)|((rgb[:,:,0]-rgb[:,:,1])>38)
                mask=binary_dilation(binary_fill_holes(ink),iterations=2)
                pic.putalpha(Image.fromarray((mask*255).astype('uint8')))
                stream=io.BytesIO();pic.save(stream,format='PNG')
                d.data['images'][ii]['bufferView']=d.view(stream.getvalue())
                mat.update(alphaMode='MASK',alphaCutoff=.5)
        basis,delta=(parked,xyz-parked) if expr else (xyz,parked-xyz)
        if not cutout:
            storage=(basis.astype('f')+delta.astype('f')) if not expr else basis.astype('f')
            if not np.all(storage==park):raise ValueError('収納点の丸め誤差 '+name)
        if not expr:neutral[role]=ni
        else:roles[expr]=(role,ni)
        p['attributes']['POSITION']=d.attr(basis,'VEC3',bounds=True)
        p['targets']=[{'POSITION':d.attr(delta,'VEC3',bounds=True)}];md.update(weights=[0.],extras=dict(targetNames=['表示' if expr else '収納']))
        standby[node['name']]=float(np.linalg.norm(xyz-(xyz.max(0)+xyz.min(0))/2,axis=1).max())
    for expr,(role,ni) in roles.items():
        custom[expr]=dict(isBinary=True,morphTargetBinds=[ref(ni),ref(neutral[role])])
    for k,(_,_,_,brow) in C.EMOTIONS.items():
        binds=[b for b in oldex[k]['morphTargetBinds'] if 'まゆ' in d.data['nodes'][b['node']]['name']]
        custom['brow_'+brow]=dict(isBinary=False,morphTargetBinds=binds)
    for key in C.EXPRS:
        resolved=C.resolve(manifest,{key:1});binds=[]
        for expr,w in resolved.items():binds.extend(dict(b,weight=b['weight']*w) for b in custom[expr]['morphTargetBinds'])
        pg=dict(isBinary=True,morphTargetBinds=binds)
        if key in C.EMOTIONS:pg.update(overrideBlink='block',overrideMouth='block')
        groups['custom' if key=='smile' else 'preset'][key]=pg
    distance,hits=clearance(park,headtri)
    radius=max(standby.values())
    if not all(h%2 for h in hits) or distance-radius<.012:raise ValueError(('収納域',distance,radius,hits))
    manifest['neutral']=neutral
    info=dict(center=C.PARK,nearest_skin_mm=1000*distance,spread_radius_mm=1000*radius,
              spread_clearance_mm=1000*(distance-radius),axis_ray_hits=hits)
    d.data['asset']['extras'].update(selection101=manifest,storage101=info,variant101='切抜' if cutout else '折畳')
    if C.inputs_digest()!=signature:raise RuntimeError('入力が変わりました')
    C.write(path,d.data,d.bin)
    print('101 VRM',path.stat().st_size,info,flush=True)
if __name__=='__main__':make(Path(sys.argv[1]) if len(sys.argv)>1 else C.VRM,cutout='--cut' in sys.argv[2:])

"""97の頭・眉・目、97と保存頂点が一致する98の口を使用。段ごとの面積と画像を切り詰める。"""
from importlib import import_module
import sys,hashlib,json,io
from pathlib import Path
from copy import deepcopy
import numpy as np
from PIL import Image,ImageChops,ImageFilter
from scipy.ndimage import binary_dilation
from scipy.spatial import ConvexHull
C=import_module('100_common');H=import_module('98_build');M=H.M;B=M.B;ROOT=C.ROOT
def add(d,name,xyz,uv,ix,pic,mode,keys=None):
    mat=B.png(d,name,pic,mode);d.data['materials'][mat]['name']=name
    n=B.attach(d,name,xyz,uv,ix,mat);md=d.data['meshes'][d.data['nodes'][n]['mesh']]
    if keys:
        md.update(weights=[0.]*len(keys),extras=dict(targetNames=list(keys)))
        md['primitives'][0]['targets']=[dict(POSITION=d.attr(v,'VEC3',bounds=True)) for v in keys.values()]
    return n,mat
def gate(d,ex,mat,threshold,weights):
    base=.5-.45*threshold
    d.data['materials'][mat]['pbrMetallicRoughness']['baseColorFactor']=[1,1,1,base]
    for k,w in weights.items():
        ex[k].setdefault('materialColorBinds',[]).append(dict(material=mat,type='color',targetValue=[1,1,1,base+.45*w]))
def build_eyes(d,ex,obs,skin):
    table=json.loads((ROOT/'99_目の段表.json').read_text());cache={}
    for side,rows in table.items():
        _,pos,uv,_,_=next(B.get_geom(obs[f'目89_{side}_表情'],'目89_'+side+'_表情'))
        u,ix=H.grid(33,17);p=H.density(uv,pos,u)
        box=json.loads((B.A/'入力'/('84_eye/eye84_curves.json' if side=='R' else '87_eyeL/curves.json')).read_text())['box']
        under=skin.crop(box).resize((520,288),Image.Resampling.BICUBIC);frames=[];seen=set()
        for row in rows:
            k=row['control'];t=row['percent']
            if not t and k!='blink':continue
            pair=k,row['tile']
            if pair in seen:continue
            seen.add(pair);path=ROOT/row['file']
            if path not in cache:cache[path]=Image.open(path).convert('RGBA')
            frames.append((row,B.tile(cache[path],row['tile'],'R' if row['mirror'] else 'L')))
        matte=frames[0][1].getchannel('A')
        for row,pic in frames[1:]:matte=ImageChops.lighter(matte,pic.getchannel('A'))
        matte=matte.point(lambda x:255 if x>2 else 0).filter(ImageFilter.MaxFilter(3))
        prev={}
        for i,(row,pic) in enumerate(frames):
            k=row['control'];pct=row['percent'];f=pct/100;tex=under.copy();tex.alpha_composite(pic);tex.putalpha(matte)
            xyz=p.copy();xyz[:,2]+=i*.000030;delta=np.zeros_like(xyz);delta[:,2]=.000004
            n,mat=add(d,f'100_眼_{side}_{k}_{pct:03}',xyz,u,ix,tex,'MASK',{'前へ':delta} if f else None)
            if pct:
                w=H.eye_inputs(k,side);gate(d,ex,mat,(prev.get(k,0)+f)/2-.00025,w)
                for key,v in w.items():ex[key]['morphTargetBinds'].append(dict(node=n,index=0,weight=v))
            prev[k]=f
def clipped_surface(first,px,box,active):
    left,top,right,bottom=box
    records=[];indices=[];lookup={}
    ys,xs=np.where(binary_dilation(active,iterations=2))
    hull=ConvexHull(np.column_stack((xs+.5,ys+.5))).equations
    def clip(poly,plane):
        out=[]
        for j,b in enumerate(poly):
            a=poly[j-1];da=-(a[:2]@plane[:2]+plane[2]);db=-(b[:2]@plane[:2]+plane[2])
            if da*db<0:
                out.append(a+(b-a)*da/(da-db))
            if db>=0:out.append(b)
        return out
    for abc in first:
        poly=list(np.column_stack((px[abc],np.eye(3))))
        for plane in hull:
            poly=clip(poly,plane)
            if not poly:break
        if len(poly)<3:continue
        ids=[]
        for v in poly:
            key=tuple(np.round(v[:2],4))
            if key not in lookup:lookup[key]=len(records);records.append((abc,v[2:],v[:2]))
            ids.append(lookup[key])
        for j in range(1,len(ids)-1):
            if len({ids[0],ids[j],ids[j+1]})==3:indices.extend((ids[0],ids[j],ids[j+1]))
    vv=np.array([a for a,w,uvpt in records]);ww=np.array([w for a,w,uvpt in records])
    u=(np.array([v for a,w,v in records])-[left,top])/[right-left,bottom-top]
    return vv,ww,u,indices

def build(path):
    fingerprint=C.inputs_digest();old,raw=C.read(ROOT/'98_試験.vrm');doc99,_=C.read(ROOT/'99_試験.vrm')
    if hashlib.sha256(C.SOURCE.read_bytes()).hexdigest()!=C.SOURCE_SHA:raise ValueError('97の指紋不一致')
    signatures=doc99['asset']['extras']['sourceKeySHA256']
    for k in ('口86_絵',B.L['BODY'],'まゆ87_L','まゆ87_R'):
        if signatures[k]!=old['asset']['extras']['sourceKeySHA256'][k]:raise ValueError(k+' 97と98の形状が異なる')
    B.L['Blend'].__init__.__globals__['SOURCE']=C.SOURCE;obs=B.L['Blend']().ids(b'OB')
    read=lambda i:np.array(C.access(old,raw,i))
    d=B.W['Document']();ext=deepcopy(doc99['extensions']['VRMC_vrm']);ex={k:dict(isBinary=False,morphTargetBinds=[]) for k in C.EXPRS}
    for k in C.EMOTIONS:ex[k].update(overrideBlink='block',overrideMouth='blend')
    ext['expressions']={'preset':{k:v for k,v in ex.items() if k!='smile'},'custom':{'smile':ex['smile']}}
    ext['meta'].update(name='候補6 配信試験100',version='100');d.data.update(extensions={'VRMC_vrm':ext})
    d.data['extensionsUsed'].append('VRMC_vrm')
    d.data['nodes']=[dict(n,name=n['name'].replace('98_','100_')) for n in old['nodes'][:len(C.BONES)]]
    sk=old['skins'][0];ib=old['accessors'][sk['inverseBindMatrices']]
    d.data['skins']=[dict(sk,name='100_試験骨',inverseBindMatrices=d.add('accessors',dict(ib,bufferView=d.view(bytes(C.view(old,raw,ib['bufferView']))))))]
    d.data['scenes'][0]['nodes']=[sk['joints'][0]]
    d.data['asset'].update(generator='候補6 100 / trimmed frame stacks',extras=dict(sourceKeySHA256=signatures,source97SHA256=C.SOURCE_SHA,buildInputsSHA256=fingerprint))
    skin=Image.new('RGBA',(1024,1024),B.SKIN);skin.alpha_composite(Image.open(B.A/'92_ocular/face92_clean.png').convert('RGBA'))
    renderer=M.Mouth(obs,skin);bg=np.asarray(M.encode(renderer.base(0,True)[0].reshape(M.H,M.W,3)),dtype='i2')
    metrics=json.loads((ROOT/'98_段の実測.json').read_text());stats=[]
    for node in old['nodes']:
        name=node['name']
        if 'mesh' not in node or '98_眼' in name:continue
        md=old['meshes'][node['mesh']];prim,=md['primitives'];m=old['materials'][prim['material']]
        pos=read(prim['attributes']['POSITION']);uv=read(prim['attributes']['TEXCOORD_0']);ix=read(prim['indices']).ravel()
        keys={k:read(a['POSITION']) for k,a in zip(md.get('extras',{}).get('targetNames',[]),prim.get('targets',[]))}
        tex=old['textures'][m['pbrMetallicRoughness']['baseColorTexture']['index']]
        img=Image.open(io.BytesIO(C.view(old,raw,old['images'][tex['source']]['bufferView']))).convert('RGBA')
        if '口の束' not in name:
            n,mat=add(d,name.replace('98_','100_'),pos,uv,ix,img,m['alphaMode'],keys)
            if 'まゆ' in name:
                for k,(_,_,_,brow) in C.EMOTIONS.items():ex[k]['morphTargetBinds'].append(dict(node=n,index=list(keys).index(brow),weight=1))
            continue
        step=int(name.split('_')[-1]);t=metrics['percent'][step]/100
        directions=[q for q in metrics['directions'] if abs(sum(q)-t)<1e-5];count=len(directions)
        # 全33段共通だった開口最大範囲を廃止。現在段の各口と中立線だけの外接範囲を使う。
        cols=min(8,count);tiles=[]
        for i in range(count):
            x,y=(i%cols)*356+2,(i//cols)*260+2
            tiles.append(np.asarray(img.crop((x,y,x+M.W,y+M.H)).convert('RGB')))
        active=np.max(abs(np.array(tiles,dtype='i2')-bg),axis=(0,3))>7
        neutral=np.asarray(renderer.render(np.zeros(6),0),dtype='i2')
        active|=abs(neutral-bg).max(2)>7
        ys,xs=np.where(binary_dilation(active,iterations=4));box=(int(xs.min()),int(ys.min()),int(xs.max()+1),int(ys.max()+1))
        per=len(pos)//count;tri=ix.reshape(-1,3);first=tri[(tri<per).all(1)];px=uv[:per]*img.size-[2,2]
        meshes={}
        # 一段の絵を色ごとに別マテリアル・別メッシュへ。口の系統が違う段には材質でも抑制をかける。
        for i,q in enumerate(directions):
            region=box;outline=active
            if i==5 and t:
                # 笑顔入力は他系統の面を開けない。笑顔で必要な肌の余白だけ残す。
                own=(abs(tiles[i].astype('i2')-bg).max(2)>7)|(abs(neutral-bg).max(2)>7)
                outline=own
                ys,xs=np.where(binary_dilation(own,iterations=4))
                region=(int(xs.min()),int(ys.min()),int(xs.max()+1),int(ys.max()+1))
            bank=(region,i==5 and bool(t))
            if bank not in meshes:meshes[bank]=clipped_surface(first,px,region,outline)
            vv,ww,u,indices=meshes[bank];left,top,right,bottom=region
            def interp(arr,i):return (arr[vv+i*per]*ww[:,:,None]).sum(1)
            picture=Image.fromarray(tiles[i][top:bottom,left:right])
            xyz=interp(pos,i)
            vectors=np.array([interp(v,i) for v in keys.values()])
            if np.max(abs(vectors-vectors[:,:1]))>1e-7 or np.max(abs(vectors[:,:,:2]))>1e-8:
                raise ValueError('口の移動方向が想定と異なる')
            z=vectors[:,0,2];ks={};drives={}
            for sign,tag in [(1,'前へ'),(-1,'奥へ')]:
                amplitude=max(0,float((sign*z).max()))
                if amplitude<1e-8:continue
                delta=np.zeros_like(xyz);delta[:,2]=sign*amplitude
                for j in np.flatnonzero(sign*z>1e-8):drives[j]=(len(ks),float(sign*z[j]/amplitude))
                ks[tag]=delta
            n,mat=add(d,f'100_口_{step:02}_{i:02}',xyz,u,indices,picture,'MASK' if step else 'OPAQUE',ks)
            supported=np.array(q)>0
            weights={}
            for key,(j,w) in H.mouth_inputs().items():
                if j in drives:
                    ki,ratio=drives[j];ex[key]['morphTargetBinds'].append(dict(node=n,index=ki,weight=w*ratio))
                weights[key]=w*(1 if supported[j] else 0)
            if step:gate(d,ex,mat,(t+metrics['percent'][step-1]/100)/2-.00025,weights)
        stats.append(dict(step=step,percent=round(t*100,2),cards=count,box=box))
    build_eyes(d,ex,obs,skin)
    if C.inputs_digest()!=fingerprint:raise RuntimeError('組立中に素材が更新された')
    C.write(path,d.data,d.bin)
    (ROOT/'100_口の段.json').write_text(json.dumps(stats,ensure_ascii=False))
    print('100 VRM',path.stat().st_size,flush=True)
if __name__=='__main__':build(Path(sys.argv[1]) if len(sys.argv)>1 else C.VRM)

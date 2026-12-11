"""97の肌面を分割し、表情を標準VRM1のUVオフセットで読む。深さで絵を選ばない。"""
from importlib import import_module
from itertools import product
from pathlib import Path
import hashlib,io,json,sys
import numpy as np
from PIL import Image,ImageOps
from scipy.interpolate import LinearNDInterpolator
from scipy.ndimage import map_coordinates
from scipy.spatial import cKDTree
C=import_module('99_common');M=import_module('98_mouth');B=M.B;S=import_module('99_surface')
ROOT=C.ROOT
def chart(name,lo,hi,w,h,vectors):
    lo=np.array(lo);hi=np.array(hi);pitch=(hi-lo)/[w,h]
    x,y=np.meshgrid(lo[0]+(np.arange(w)+.5)*pitch[0],hi[1]-(np.arange(h)+.5)*pitch[1])
    return dict(name=name,lo=lo,hi=hi,w=w,h=h,x=x,y=y,vectors=vectors,addr={})
def sample(img,u,v):
    a=np.asarray(img);coords=[v*a.shape[0]-.5,u*a.shape[1]-.5]
    return np.stack([map_coordinates(a[:,:,j],coords,order=1,mode='nearest',prefilter=False) for j in range(a.shape[2])],axis=2)
def background(ch,skin):
    return sample(skin,3.0788*ch['x']+.49996,1-(2.9124*ch['y']-3.7467))[:,:,:3]
def eye(ch,obs,skin,side):
    name=f'目89_{side}_表情';_,p,u,_,_=next(B.get_geom(obs[name],name))
    xy,i=np.unique(np.asarray(p)[:,:2],axis=0,return_index=True)
    uv=LinearNDInterpolator(xy,np.asarray(u)[i])(ch['x'],ch['y']);valid=np.isfinite(uv[:,:,0])
    uv=np.nan_to_num(uv);bg=background(ch,skin)
    table=json.loads((ROOT/'99_目の段表.json').read_text())[side]
    frames=[];cache={};names={}
    for row in table:
        path=ROOT/row['file']
        if path not in cache:cache[path]=Image.open(path).convert('RGBA')
        art=B.tile(cache[path],row['tile'],'R' if row['mirror'] else 'L')
        tex=sample(art,uv[:,:,0],uv[:,:,1]);alpha=tex[:,:,3:4]/255*valid[:,:,None]
        names[row['control'],row['percent']]=len(frames)
        frames.append(np.rint(tex[:,:,:3]*alpha+bg*(1-alpha)).astype('B'))
    def which(X,Y):
        key=('happy' if X>0 else 'angry') if abs(X)>abs(Y) else ('blink' if Y>=0 else 'surprised')
        return names[key,min(100,5*int(max(abs(X),abs(Y))))]
    return np.asarray(frames),np.any(np.max(abs(np.asarray(frames,dtype='i2')-bg),axis=-1)>3,axis=0),which
def mouth(ch,obs,skin):
    r=M.Mouth(obs,skin);frames=[];addresses=[];weights_list=[]
    ring=list(C.RING);bg=background(ch,skin)
    # 2次元の六角形。隣り合う母音・笑顔は中間の形を97の式で焼く。
    for i,k in enumerate(ring):
        other=ring[(i+1)%6]
        for step in range(21):
            for f in ((0.,.25,.5,.75) if step else (0.,)):
                if step==0 and i:continue
                w=np.zeros(6);w[C.VOWELS.index(k)]=step/20*(1-f);w[C.VOWELS.index(other)]=step/20*f
                source=r.render(w,0).resize((ch['w'],ch['h']),Image.Resampling.LANCZOS)
                frames.append(np.asarray(source));addresses.append((np.asarray(C.RING[k])*(1-f)+np.asarray(C.RING[other])*f)*step/20)
                weights_list.append(w.tolist())
    tree=cKDTree(addresses)
    def which(X,Y):
        radius=max(abs(X),abs(Y),abs(X-Y),20)
        return int(tree.query([X*20/radius,Y*20/radius])[1])
    f=np.asarray(frames)
    return f,np.max(np.abs(f.astype('i2')-bg),axis=(0,3))>3,which
def bounds(vectors,presets):
    # 表情は[0,1]。blendの区分境界（感情の和=1）の極点も0/1。
    # 各区間で手続き入力は線形、感情側の最大最小も各極点で達する。
    keys=list(C.EXPRS);m=np.asarray([vectors.get(k,(0,0)) for k in keys])
    points=[]
    for flags in product((0,1),repeat=len(keys)):
        w=C.effective(dict(zip(keys,flags)),presets);points.append(np.asarray([w[k] for k in keys])@m)
    return np.floor(np.min(points,0)).astype(int)-1,np.ceil(np.max(points,0)).astype(int)+1
def pack(ch,frames,active,which,ex):
    low,high=bounds(ch['vectors'],ex);nx,ny=high-low+1
    lut=np.array([[which(x,y) for x in range(low[0],high[0]+1)] for y in range(low[1],high[1]+1)])
    ys,xs=np.where(active)
    # 同じ色履歴の画素を共用。各UVはその画素専用の表の中にとどまる。
    series=np.ascontiguousarray(frames[:,ys,xs,:].transpose(1,0,2))
    _,first,inv=np.unique(series.reshape(len(ys),-1),axis=0,return_index=True,return_inverse=True)
    colors=series[first];limit=2048;cols=limit//nx;rows=limit//ny;per=cols*rows
    pages=[]
    for start in range(0,len(colors),per):
        block=colors[start:start+per];width=cols*nx;height=((len(block)+cols-1)//cols)*ny
        a=np.empty((height,width,3),'B');a[:]=0
        for j,palette in enumerate(block):
            row,col=divmod(j,cols)
            a[row*ny:(row+1)*ny,col*nx:(col+1)*nx]=palette[lut]
        pages.append(Image.fromarray(a))
    for y,x,index in zip(ys,xs,inv):
        pg,j=divmod(int(index),per);r,c=divmod(j,cols);w,h=pages[pg].size
        ch['addr'][y,x]=(pg,((c*nx-low[0]+.503)/w,(r*ny-low[1]+.503)/h))
    ch['pages']=pages
    ch['stats']=dict(distinct_source_frames=len(set(lut.ravel().tolist())),authored=len(frames),active_cells=len(xs),
                     unique_color_histories=len(colors),lookup_range=[low.tolist(),high.tolist()],image_pixels=sum(p.width*p.height for p in pages))
def material(d,name,pic,mode='OPAQUE',lookup=False):
    buf=io.BytesIO();pic.save(buf,format='PNG',compress_level=3)
    im=d.add('images',dict(name=name,mimeType='image/png',bufferView=d.view(buf.getvalue())))
    tx=d.add('textures',dict(source=im,sampler=1 if lookup else 0))
    return d.add('materials',dict(name=name,alphaMode=mode,doubleSided=True,extensions={'KHR_materials_unlit':{}},
                    pbrMetallicRoughness=dict(baseColorTexture={'index':tx},metallicFactor=0,roughnessFactor=1)))
def attach(d,name,p,u,ix,mat,keys=None):
    n=B.attach(d,name,p,u,ix,mat)
    if keys:
        md=d.data['meshes'][d.data['nodes'][n]['mesh']]
        md.update(weights=[0.]*len(keys),extras={'targetNames':list(keys)})
        md['primitives'][0]['targets']=[{'POSITION':d.attr(v,'VEC3',bounds=True)} for v in keys.values()]
    return n
def build(path):
    sig=C.inputs_digest()
    if hashlib.sha256(C.SOURCE.read_bytes()).hexdigest()!=C.SOURCE_SHA:raise ValueError('97の保存版が違います')
    B.L['Blend'].__init__.__globals__['SOURCE']=C.SOURCE
    obs=B.L['Blend']().ids(b'OB');old,raw=C.read(ROOT/'95_試験.vrm')
    d=B.W['Document']();d.data['samplers'].append(dict(magFilter=9728,minFilter=9728,wrapS=33071,wrapT=33071))
    d.data['extensionsUsed'].append('VRMC_vrm')
    ext=dict(old['extensions']['VRMC_vrm']);ext['meta']=dict(ext['meta'],name='候補6 表情試験99',version='99')
    ex={k:{'isBinary':False,'morphTargetBinds':[],'textureTransformBinds':[]} for k in C.EXPRS}
    for k in C.EMOTIONS:ex[k].update(overrideMouth='blend',overrideBlink='block')
    ext['expressions']={'preset':{k:v for k,v in ex.items() if k!='smile'},'custom':{'smile':ex['smile']}}
    d.data['extensions']={'VRMC_vrm':ext}
    d.data['nodes']=[dict(n,name=n['name'].replace('95_','99_')) for n in old['nodes'][:len(C.BONES)]]
    sk=old['skins'][0];ib=old['accessors'][sk['inverseBindMatrices']]
    ia=d.add('accessors',dict(ib,bufferView=d.view(bytes(C.view(old,raw,ib['bufferView'])))))
    d.data['skins']=[dict(sk,name='99_試験骨',inverseBindMatrices=ia)];d.data['scenes'][0]['nodes']=[sk['joints'][0]]
    signatures={}
    for name in B.L['PARTS']:
        m=obs[name].ref('data');h=hashlib.sha256()
        if m.ptr('key'):
            for k in m.ref('key').linked('block'):
                h.update(k.string('name').encode());h.update(k.raw_field('data')[:12*k.integer('totelem')])
        else:h.update(b'position');h.update(B.L['attributes'](m)['position'].ref('data').raw_field('data')[:12*m.integer('totvert')])
        signatures[name]=h.hexdigest()
    d.data['asset'].update(generator='候補6 99 / skin UV lookup',extras={'sourceKeySHA256':signatures,'source97SHA256':C.SOURCE_SHA,'buildInputsSHA256':sig})
    skin=Image.new('RGBA',(1024,1024),B.SKIN);skin.alpha_composite(Image.open(C.ART/'92_ocular/face92_clean.png').convert('RGBA'))
    charts=[]
    for side,x0,x1 in [('L',-.084,-.008),('R',.008,.084)]:
        ch=chart('眼'+side,(x0,1.426),(x1,1.476),176,112,C.eye_vectors(side))
        print('99 目',side,flush=True);pack(ch,*eye(ch,obs,skin,side),ex);charts.append(ch)
    half=M.SPAN/2;half_y=M.H*M.PITCH/2
    ch=chart('口',(-half,M.CY-half_y),(half,M.CY+half_y),144,104,C.mouth_vectors())
    print('99 口の混合と色表',flush=True);pack(ch,*mouth(ch,obs,skin),ex);charts.append(ch)
    _,p,u,ix,_=next(B.get_geom(obs[B.L['BODY']],B.L['BODY']))
    print('99 肌の面を分割',flush=True);bare,pieces,area=S.clip_head(p,u,ix,charts)
    attach(d,'99_頭',bare.points,bare.uvs,bare.indices,material(d,'99_肌',skin))
    for ch in charts:
        for j,pic in enumerate(ch['pages']):
            batch=pieces[ch['name'],j];name=f"99_{ch['name']}_{j:02}"
            if not batch.indices:raise ValueError(name+' が空です')
            mat=material(d,name,pic,lookup=True);attach(d,name,batch.points,batch.uvs,batch.indices,mat)
            for k,(dx,dy) in ch['vectors'].items():
                ex[k]['textureTransformBinds'].append(dict(material=mat,scale=[1,1],offset=[dx/pic.width,dy/pic.height]))
    for name in ('まゆ87_L','まゆ87_R'):
        _,p,u,ix,keys=next(B.get_geom(obs[name],name));ks={k:keys[k] for k in ('まゆ_上げ','まゆ_怒り','まゆ_困り')}
        n=attach(d,'99_'+name,p,u,ix,material(d,'99_'+name,B.pair(C.ART/'89_assets','brow_'+name[-1]),'BLEND'),ks)
        for k,e in C.EMOTIONS.items():ex[k]['morphTargetBinds'].append(dict(node=n,index=list(ks).index(e[3]),weight=1))
    if C.inputs_digest()!=sig:raise RuntimeError('組立中に素材が変化しました')
    C.write(path,d.data,d.bin)
    (ROOT/'99_構造.json').write_text(json.dumps(dict(area=area,charts={ch['name']:ch['stats'] for ch in charts},bytes=path.stat().st_size),ensure_ascii=False,indent=2))
    print('99 完了',path,path.stat().st_size,flush=True)
if __name__=='__main__':build(Path(sys.argv[1]) if len(sys.argv)>1 else C.VRM)

"""94の絵・保存頂点からVRMを構築。実運用の95の骨・頭と同じ座標系を使う。"""
from importlib import import_module
from itertools import combinations
from pathlib import Path
import hashlib,json,math,sys,struct
import numpy as np
from PIL import Image,ImageChops,ImageFilter,ImageOps
from scipy.interpolate import LinearNDInterpolator,NearestNDInterpolator
C=import_module('98_common'); M=import_module('98_mouth'); B=M.B
ROOT=C.ROOT
def log(*msg):print('[98]',*msg,flush=True)
def grid(x,y):
    u,v=np.meshgrid(np.linspace(0,1,x),np.linspace(0,1,y))
    i=np.arange(x*y).reshape(y,x)[:-1,:-1].ravel()
    # UV v runs downwards: positive-Z winding.
    return np.column_stack((u.ravel(),v.ravel())),np.stack((i,i+x,i+1,i+1,i+x,i+x+1),1).ravel().tolist()
def density(srcuv,pos,uv):
    uv0,keep=np.unique(np.round(srcuv,6),axis=0,return_index=True)
    result=LinearNDInterpolator(uv0,np.asarray(pos)[keep])(uv)
    miss=~np.isfinite(result[:,0])
    if miss.any():result[miss]=NearestNDInterpolator(uv0,np.asarray(pos)[keep])(uv[miss])
    return result
def add(doc,name,p,u,ix,pic,mode,keys=None):
    mat=B.png(doc,name,pic,mode);doc.data['materials'][mat]['name']='98_'+name
    node=B.attach(doc,'98_'+name,p.tolist() if isinstance(p,np.ndarray) else p,u,ix,mat)
    md=doc.data['meshes'][doc.data['nodes'][node]['mesh']]
    if keys:
        md.update(weights=[0.]*len(keys),extras={'targetNames':list(keys)})
        md['primitives'][0]['targets']=[{'POSITION':doc.attr(d,'VEC3',bounds=True)} for d in keys.values()]
    return node,mat
def bind(ex,node,index,weight):return dict(node=node,index=index,weight=weight)
def mouth_inputs():
    return {**{k:(i,1.) for i,k in enumerate(C.VOWELS)},
            **{k:(C.VOWELS.index(v[1]),v[2]) for k,v in C.EMOTIONS.items()}}
def eye_inputs(group,side):
    side_key='blinkLeft' if side=='R' else 'blinkRight'
    return {'blink':1,side_key:1,'sad':.3} if group=='blink' else {group:1}
def eyes(d,obs,skin,ex):
    table=json.loads((ROOT/'98_目の段表.json').read_text())
    for side in 'LR':
        name=f'目89_{side}_表情';_,pos,uv,_,_=next(B.get_geom(obs[name],name))
        u,ix=grid(33,17);p=density(uv,pos,u)
        box=json.loads((B.A/'入力'/('84_eye/eye84_curves.json' if side=='R' else '87_eyeL/curves.json')).read_text())['box']
        under=skin.crop(box).resize((520,288),Image.Resampling.BICUBIC)
        frames=[];cached={}
        rows=table[side]
        if not rows or (rows[0]['control'],rows[0]['percent'])!=('blink',0):
            raise ValueError(f'{side}: 最初の1枚はblink 0%')
        for group in ('blink','happy','angry','surprised'):
            levels=[r['percent'] for r in rows if r['control']==group]
            if not levels or levels!=sorted(set(levels)) or levels[-1]>100:
                raise ValueError(f'{side}/{group}: 段が昇順・一意ではありません')
        if any(r['control'] not in ('blink','happy','angry','surprised') or r['percent']<=0 for r in rows[1:]):
            raise ValueError('段表に未知の表情または重複した中立があります')
        for row in table[side]:
            path=ROOT/row['file']
            if path not in cached:cached[path]=Image.open(path).convert('RGBA')
            pic=cached[path]
            if row['tile'] is not None:
                img=B.tile(pic,row['tile'],'L')
            else:img=pic.copy()
            if row['mirror']:img=ImageOps.mirror(img)
            if img.size!=under.size:raise ValueError(path)
            frames.append((row,img))
        mask=frames[0][1].getchannel('A')
        for _,im in frames[1:]:mask=ImageChops.lighter(mask,im.getchannel('A'))
        mask=mask.point(lambda a:255 if a>2 else 0).filter(ImageFilter.MaxFilter(3))
        reg={}
        for order,(row,img) in enumerate(frames):
            group=row['control'];f=row['percent']/100
            texture=under.copy();texture.alpha_composite(img);texture.putalpha(mask)
            # 互いに交差しない固有の奥行き枠。表示になる瞬間にも前段より前。
            # 1枠36μm、可動量8μm。無効側は0.5 cutoutで消える。
            xyz=p.copy();xyz[:,2]+=order*.000036
            delta=np.zeros_like(xyz);delta[:,2]=.000008
            node,mat=add(d,f'眼_{side}_{group}_{round(f*1000):03}',xyz,u,ix,texture,'MASK',{'前へ':delta} if f else None)
            if not f:continue
            last=reg.get(group,0); reg[group]=f
            gate=(last+f)/2-.00025
            base=.5-.47*gate;d.data['materials'][mat]['pbrMetallicRoughness']['baseColorFactor']=[1,1,1,base]
            for key,w in eye_inputs(group,side).items():
                ex[key]['morphTargetBinds'].append(bind(ex,node,0,w))
                ex[key].setdefault('materialColorBinds',[]).append(dict(material=mat,type='color',targetValue=[1,1,1,base+.47*w]))
def mouth(d,obs,skin,ex):
    renderer=M.Mouth(obs,skin)
    refdir=ROOT/'98_94口対照';refdir.mkdir(exist_ok=True)
    samples=np.arange(41)/40
    def vector(i,t):
        a=np.zeros(6);a[i]=t;return a
    # 「あ」の2方向について、口線・歯・舌の変化がある画素だけで候補数を比較。
    pics=[[renderer.render(vector(0,t),a) for t in samples] for a in (0,45)]
    distances=np.zeros((41,41))
    for angle,frames in zip((0,45),pics):
        baseline=np.array(M.encode(renderer.base(angle,True)[0].reshape(M.H,M.W,3)),dtype='i2')
        arr=np.stack([np.asarray(p,dtype='i2') for p in frames])
        masks=np.max(abs(arr-baseline),axis=3)>18
        for i in range(41):
            for j in range(i):
                roi=masks[i]|masks[j]
                diff=np.abs(arr[i]-arr[j])[roi].mean() if roi.any() else 0
                distances[i,j]=distances[j,i]=max(distances[i,j],diff)
        for index,pic in enumerate(frames):pic.save(refdir/f'aa_{angle}_{C.label(samples[index]*100)}.png')
    def errors(steps):
        idx=np.array(steps)[np.abs(np.arange(41)[:,None]-steps).argmin(1)]
        return distances[np.arange(41),idx]
    selected=[0,4,8,10,12,16,20,24,28,32,36,40]
    trial={'9段':round(float(errors(list(range(0,41,5))).max()),2),'11段':round(float(errors(list(range(0,41,4))).max()),2)}
    while errors(selected).max()>13:
        selected.sort();selected.append(int(errors(selected).argmax()))
    selected.sort();trial['採用']=round(float(errors(selected).max()),2)
    log('口の段',selected,'色差',trial)
    qlist=[np.zeros(6)]+[vector(i,s/40) for i in range(6) for s in selected if s]
    for i,j in combinations(range(5),2):
        for stage in selected[1:]:
            total=stage/40
            for a in ((.25,.5,.75) if stage==40 else (.5,)):
                q=vector(i,a*total);q[j]=(1-a)*total;qlist.append(q)
    base=renderer.base(0,True)[0].reshape(M.H,M.W,3)
    bg=np.array(M.encode(base),dtype='i2')
    mask=np.zeros(bg.shape[:2],bool);images=[]
    for q in qlist:
        pic=renderer.render(q,0);images.append(pic)
        mask|=np.abs(np.asarray(pic,dtype='i2')-bg).max(2)>4
    alpha=Image.fromarray(np.uint8(mask)*255).filter(ImageFilter.MaxFilter(11))
    # 面は顔の中央に合わせて曲げ、輪郭の外側は共通マスクで抜く。
    # 全段で透明なセルを除去。境界をまたぐセルは余白を含めて維持する。
    u,ix=grid(19,15)
    indices=np.asarray(ix).reshape(-1,3)
    keep=[]
    for tri in indices:
        pts=u[tri]*[M.W,M.H]
        (x0,y0),(x1,y1)=np.floor(pts.min(0)).astype(int),np.ceil(pts.max(0)).astype(int)
        if alpha.crop((x0-2,y0-2,x1+2,y1+2)).getbbox():keep.extend(tri)
    verts,packed=np.unique(keep,return_inverse=True);u=u[verts];ix=packed.tolist()
    x=(u[:,0]-.5)*M.SPAN;y=M.CY+(.5-u[:,1])*M.H*M.PITCH
    dep=renderer.base(0,True)[1].reshape(M.H,M.W)
    skin_z=M.map_coordinates(dep,[(u[:,1]*(M.H-1)),u[:,0]*(M.W-1)],order=1,mode='nearest')+M.CZ
    from scipy.ndimage import distance_transform_edt
    stages=sorted(set(round(sum(q),6) for q in qlist))
    # 同じ開きの母音は共通の支持面に載せる。ステージ境界は標準MASKで開け、
    # 通過した段を奥へ戻す。これで中立の肌沿い→前方の口内への奥行きも保つ。
    D=.0026
    for step,t in enumerate(stages):
        retreat=.014 if t<1 else 0.  # 入力合計が1を超えても完成口が肌へ沈まない
        src,depth=renderer.render(vector(0,t),0,with_depth=True)
        ink=np.abs(np.asarray(src,dtype='i2')-bg).max(2)>17
        nearest=distance_transform_edt(~ink,return_distances=False,return_indices=True)
        # 中立は顔のふたの曲面を使う。開き始めは実際の口線から深さを延長。
        surface=depth if not t else depth[tuple(nearest)]
        line_depth=M.map_coordinates(surface,[u[:,1]*M.H-.5,u[:,0]*M.W-.5],order=1,mode='nearest')
        z=np.maximum(line_depth,skin_z)+.00030
        support=np.stack((x,y,z),1)
        indices_q=[i for i,q in enumerate(qlist) if abs(q.sum()-t)<1e-6]
        sub=[qlist[i] for i in indices_q]
        cols=min(8,len(sub));tw,th=M.W+4,M.H+4
        atlas=Image.new('RGBA',(cols*tw,math.ceil(len(sub)/cols)*th))
        points=[];uvs=[];indices=[];deltas={k:[] for k in C.VOWELS}
        for i,(idx,q) in enumerate(zip(indices_q,sub)):
            ox=(i%cols)*tw+2;oy=(i//cols)*th+2
            pic=images[idx].convert('RGBA');pic.putalpha(alpha);atlas.paste(pic,(ox,oy))
            xyz=support.copy();xyz[:,2]+=retreat*t-D*(q.dot(q)+t*t)+min(.00005,D*t*t*.02)*i/max(len(sub)-1,1)
            indices.extend(np.array(ix)+len(points));points.extend(xyz)
            uvs.extend((u*[M.W,M.H]+[ox,oy])/[atlas.width,atlas.height])
            for k,value in zip(C.VOWELS,q):
                delta=np.zeros_like(xyz);delta[:,2]=2*D*value-retreat
                deltas[k].extend(delta)
        node,mat=add(d,f'口の束_{step:02}',points,uvs,indices,atlas,'MASK',deltas)
        if step:
            gate=(stages[step-1]+t)/2-.00025
            base=.5-.47*gate
            d.data['materials'][mat]['pbrMetallicRoughness']['baseColorFactor']=[1,1,1,base]
        for key,(i,w) in mouth_inputs().items():
            ex[key]['morphTargetBinds'].append(bind(ex,node,i,float(w)))
            if step:
                ex[key].setdefault('materialColorBinds',[]).append(dict(material=mat,type='color',targetValue=[1,1,1,base+.47*w]))
    for name,weights in C.MIX.items():
        if any(k not in C.VOWELS for k in weights):continue
        q=[weights.get(k,0) for k in C.VOWELS]
        for a in (0,45):renderer.render(q,a).save(refdir/f'{name}_{a}.png')
    for i,key in enumerate(C.VOWELS[1:],1):
        for a in (0,45):
            for t in (.25,.5,.75,1):renderer.render(vector(i,t),a).save(refdir/f'{key}_{a}_{C.label(100*t)}.png')
    return dict(percent=[i*2.5 for i in selected],trial=trial,count=len(qlist),directions=[q.tolist() for q in qlist])
def build(path):
    fingerprint=C.inputs_digest()
    if hashlib.sha256(C.SOURCE.read_bytes()).hexdigest()!=C.SOURCE_SHA:raise ValueError('94の指紋が一致しません')
    old,raw=C.read(ROOT/'95_試験.vrm');obs=B.L['Blend']().ids(b'OB')
    d=B.W['Document']();oldext=old['extensions']['VRMC_vrm']
    ext=dict(oldext);ext['meta']=dict(oldext['meta'],name='候補6 配信試験98',version='98')
    ex={k:{'isBinary':False,'morphTargetBinds':[]} for k in C.EXPRS}
    for k in C.EMOTIONS:ex[k].update(overrideBlink='block',overrideMouth='blend')
    ext['expressions']={'preset':{k:v for k,v in ex.items() if k!='smile'},'custom':{'smile':ex['smile']}};d.data['extensions']={'VRMC_vrm':ext};d.data['extensionsUsed'].append('VRMC_vrm')
    d.data['asset'].update(generator='候補6 98',extras=old['asset']['extras'])
    d.data['nodes']=[dict(n,name=n['name'].replace('95_','98_')) for n in old['nodes'][:len(C.BONES)]]
    joints=old['skins'][0]['joints'];ib=old['accessors'][old['skins'][0]['inverseBindMatrices']]
    copied=dict(ib,bufferView=d.view(bytes(C.view(old,raw,ib['bufferView']))))
    d.data['skins']=[dict(old['skins'][0],name='98_試験骨',inverseBindMatrices=d.add('accessors',copied))]
    d.data['scenes'][0]['nodes']=[joints[0]]
    skin=Image.new('RGBA',(1024,1024),B.SKIN);skin.alpha_composite(Image.open(B.A/'92_ocular/face92_clean.png').convert('RGBA'))
    for name in (B.L['BODY'],'まゆ87_L','まゆ87_R','口86_絵'):
        slot,p,u,ix,keys=next(B.get_geom(obs[name],name)); head=name==B.L['BODY'];cap=name=='口86_絵'
        if cap:
            desc=next(m for m in old['materials'] if m['name']=='95_口の肌')
            src=old['textures'][desc['pbrMetallicRoughness']['baseColorTexture']['index']]['source']
            pic=Image.open(B.io.BytesIO(C.view(old,raw,old['images'][src]['bufferView']))).convert('RGBA')
        else:pic=skin if head else B.pair(B.A/'89_assets','brow_'+name[-1])
        brow={} if head or cap else {k:keys[k] for k in ('まゆ_上げ','まゆ_怒り','まゆ_困り')}
        ni,_=add(d,'頭' if head else '口の肌' if cap else name,p,u,ix,pic,'OPAQUE' if head else 'BLEND',brow)
        if brow:
            for k,v in C.EMOTIONS.items():ex[k]['morphTargetBinds'].append(bind(ex,ni,list(brow).index(v[3]),1))
    log('目の表を読み込み');eyes(d,obs,skin,ex)
    log('94の口を2.5%刻みで投影');metrics=mouth(d,obs,skin,ex)
    if C.inputs_digest()!=fingerprint:raise RuntimeError('組立中に参照素材が更新されました。再実行してください')
    d.data['asset']['extras']['buildInputsSHA256']=fingerprint
    C.write(path,d.data,d.bin)
    (ROOT/'98_段の実測.json').write_text(json.dumps(metrics,ensure_ascii=False))
    log('VRM完了',path,path.stat().st_size)
if __name__=='__main__':build(Path(sys.argv[1]) if len(sys.argv)>1 else C.VRM)

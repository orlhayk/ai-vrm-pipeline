"""98のGPU異常画素から正射影の視線を逆にたどり、全コマの被覆・深度・色を列挙。"""
from importlib import import_module
from pathlib import Path
import json,math
import numpy as np
from scipy.ndimage import binary_dilation
C=import_module('99_common');Q=import_module('99_check');R=import_module('98_vrm_shots')
def trace():
    viewer=R.Reader(C.ROOT/'98_試験.vrm');doc,_=C.read(C.ROOT/'98_試験.vrm')
    meta=json.loads((C.ROOT/'98_段の実測.json').read_text())
    folder=C.ROOT/'98_shots_blender/95854876df2c_72ee8bcc/98'
    revised=R.Reader(C.ROOT/'100_試験.vrm')
    doc100,_=C.read(C.ROOT/'100_試験.vrm')
    results={}
    for name,p,angle in [('happy',50,0),('happy',50,45),('angry',50,0),('angry',50,45),('angry',25,45)]:
        raw={name:p/100};weights=C.effective(raw,viewer.exp)
        mats=[v[2] for v in viewer.mat];morph={}
        for k,w in weights.items():
            for b in viewer.exp[k].get('materialColorBinds',[]):
                m=b['material'];mats[m]+=w*(b['targetValue'][3]-viewer.mat[m][2])
            for b in viewer.exp[k]['morphTargetBinds']:
                key=(b['node'],b['index']);morph[key]=morph.get(key,0)+w*b['weight']
        def pic(directory,k,t):return Q.mouth(Q.pixels(Q.photo(directory,k,angle,t)),angle)
        actual=pic(folder,name,p);base=pic(folder,'aa',0);cpu=C.ROOT/'98_shots';ideal=pic(cpu,name,p);neutral=pic(cpu,'aa',0)
        def ink(im):return (im[:,:,0]-im[:,:,1]>34)|(im[:,:,1]<170)
        valid=~binary_dilation(ink(ideal)|ink(neutral)|(abs(ideal-neutral).max(2)>5),iterations=2)
        bad=valid&(base[:,:,0]-base[:,:,1]>9)&(base[:,:,1]>170)&(abs(actual-base).max(2)>=11)
        if not bad.any():results[f'{name}/{p}/{angle}']={'pixels':0};continue
        yy,xx=np.nonzero(bad);xoff=173 if angle==0 else 116
        xy=np.array([xx+xoff+.5,yy+295+.5]).T
        best=np.full(len(xy),-10.);owner=np.full(len(xy),'',dtype='U50')
        nearest_color=np.full(len(xy),999.);samplers=[];colors=actual[bad]
        for n,mat,pos,uv,indices,keys in viewer.parts:
            nod=doc['nodes'][n]['name']
            if '口' not in nod and nod!='98_頭':continue
            v=pos.copy()
            for i,d in enumerate(keys):v+=d*morph.get((n,i),0.)
            a=math.radians(angle);s,c=math.sin(a),math.cos(a)
            x,y,z=v.T;coords=np.stack((220+(x*c-(z-.03)*s)*440/.30,220-(y-1.461)*440/.30,x*s+(z-.03)*c),1)
            tris=indices.reshape(-1,3);vp=coords[tris];lo=vp[:,:,:2].min(1);hi=vp[:,:,:2].max(1)
            tex,mode,_,cut=viewer.mat[mat];H,W=tex.shape[:2]
            if mode==1 and mats[mat]<cut:continue
            tids=np.flatnonzero((lo<=xy.max(0)).all(1)&(hi>=xy.min(0)).all(1))
            for ti in tids:
                a,b,c=vp[ti];u=b-a;v=c-a;det=u[0]*v[1]-u[1]*v[0]
                if abs(det)<1e-12:continue
                dx,dy=(xy-a[:2]).T;j=(dx*v[1]-dy*v[0])/det;k=(u[0]*dy-u[1]*dx)/det
                ix=np.flatnonzero((j>=-1e-8)&(k>=-1e-8)&(j+k<=1.0000001))
                if not len(ix):continue
                coord=uv[tris[ti]];t=coord[0]+j[ix,None]*(coord[1]-coord[0])+k[ix,None]*(coord[2]-coord[0])
                xytex=np.clip(t*[W,H]-.5,[0,0],[W-1,H-1]);lo=np.floor(xytex).astype(int)
                fx,fy=(xytex-lo).T
                linear=np.zeros((len(t),3));alpha=np.zeros(len(t))
                for ox,oy,f in [(0,0,(1-fx)*(1-fy)),(1,0,fx*(1-fy)),(0,1,(1-fx)*fy),(1,1,fx*fy)]:
                    samples=tex[np.minimum(lo[:,1]+oy,H-1),np.minimum(lo[:,0]+ox,W-1)]
                    linear+=R.M.LINEAR[samples[:,:3]]*f[:,None];alpha+=samples[:,3]*f/255
                rgb=np.rint(255*np.where(linear<=.0031308,12.92*linear,1.055*linear**(1/2.4)-.055)).astype('i2')
                ok=alpha*mats[mat] >= (cut if mode==1 else .01)
                ii=ix[ok]
                if not len(ii):continue
                dif=abs(rgb[ok]-colors[ii]).max(1)
                np.minimum.at(nearest_color,ii,dif)
                z=a[2]+u[2]*j[ii]+v[2]*k[ii];closer=z>=best[ii]
                col=round(float(t[ok][0,0]*W-.5))//356 if '束' in nod else 0
                row=round(float(t[ok][0,1]*H-.5))//260 if '束' in nod else 0
                tile=row*min(8,W//356)+col
                owner[ii[closer]]=f'{nod}/{tile}';best[ii[closer]]=z[closer]
                if '束' in nod:samplers.append(nod)
        # 同じ問題画素を100の実ファイルに投影。材質が有効な口の面自体が存在するか。
        covered=np.zeros(len(xy),bool)
        factor=[m[2] for m in revised.mat];ws=C.effective(raw,revised.exp)
        for k,w in ws.items():
            for b in revised.exp[k].get('materialColorBinds',[]):
                m=b['material'];factor[m]+=w*(b['targetValue'][3]-revised.mat[m][2])
        visible=[(ni,ma) for ni,ma,*_ in revised.parts if revised.mat[ma][1]!=1 or factor[ma]>=revised.mat[ma][3]]
        parts=[part for (ni,_),part in zip(visible,revised.pose(raw)) if doc100['nodes'][ni]['name'].startswith('100_口_')]
        # 色は全て黒にし、どれか1面でも覆えば黒画素になる。
        black=np.zeros((1,1,4),dtype='uint8');black[...,3]=255
        shadow=np.asarray(revised.photo([(v,u,ix,black,0,0,1) for v,u,ix,_,_,_,_ in parts],angle))
        covered=shadow[xy[:,1].astype(int),xy[:,0].astype(int),0]==0
        ids,ct=np.unique(owner,return_counts=True)
        results[f'{name}/{p}/{angle}']={'pixels':len(xy),'100_active_mouth_covers':int(covered.sum()),'100_active_card_count':len(parts),'front':dict(zip(ids.tolist(),ct.tolist())),'no_fragment_within_RGB8':int((nearest_color>8).sum()),'no_fragment_within_RGB16':int((nearest_color>16).sum()),'stages_passing_cutoff':len(set(samplers)),'worst_pixel_xy':xy[nearest_color.argmax()].astype(int).tolist(),'worst_error':float(nearest_color.max())}
    (C.ROOT/'100_98追跡.json').write_text(json.dumps(results,ensure_ascii=False,indent=2))
if __name__=='__main__':trace()

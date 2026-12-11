"""99の2次元表を1枚の浮いた口へ写し、100の中立・完成時の支持面を標本にする。"""
from importlib import import_module
from copy import deepcopy
from pathlib import Path
import io,json,sys
import numpy as np
from PIL import Image
from scipy.spatial import cKDTree
C=import_module('102_common');B=import_module('99_build');M=B.M
N=12  # 1軸12目盛。25/50/75%を正確に表す。
class Asset:
    def __init__(self,ver):
        self.d,self.b=C.read(C.ROOT/f'{ver}_試験.vrm')
        self.nodes={n['name']:n for n in self.d['nodes']}
    def arr(self,i):
        a=self.d['accessors'][i];dt={5121:'u1',5123:'<u2',5125:'<u4',5126:'<f4'}[a['componentType']]
        return np.frombuffer(C.view(self.d,self.b,a['bufferView']),dtype=dt).reshape(a['count'],-1)
    def prim(self,n):return self.d['meshes'][self.nodes[n]['mesh']]['primitives'][0]
    def geo(self,n):
        p=self.prim(n);a=p['attributes']
        return self.arr(a['POSITION']).astype(float),self.arr(a['TEXCOORD_0']),self.arr(p['indices']).ravel()
    def image(self,mi):
        m=self.d['materials'][mi];t=self.d['textures'][m['pbrMetallicRoughness']['baseColorTexture']['index']]
        return Image.open(io.BytesIO(C.view(self.d,self.b,self.d['images'][t['source']]['bufferView'])))
def support(asset,name,expr):
    p,uv,ix=asset.geo(name);prim=asset.prim(name);e=asset.d['extensions']['VRMC_vrm']['expressions']['preset'][expr]
    node=asset.d['nodes'].index(asset.nodes[name])
    if name!='100_口_00_00':
        for b in e['morphTargetBinds']:
            if b['node']==node:p+=asset.arr(prim['targets'][b['index']]['POSITION'])*b['weight']
    return p,ix.reshape(-1,3)
def sample_depth(points,triangles,xy):
    # The 100 mouth is a single-valued gridded patch. Clamp the extension outside its trimmed perimeter.
    from scipy.interpolate import LinearNDInterpolator
    coords,indices=np.unique(points[:,:2].round(9),axis=0,return_index=True)
    f=LinearNDInterpolator(coords,points[indices,2]);z=f(xy);miss=~np.isfinite(z)
    if miss.any():z[miss]=points[indices[cKDTree(coords).query(xy[miss])[1]],2]
    # Honour the actual triangulation inside, including the 100 clipping boundary.
    tree=cKDTree(xy);tri=points[triangles]
    for t in tri:
        a,b,c=t;ctr=t[:,:2].mean(0);ids=tree.query_ball_point(ctr,np.linalg.norm(t[:,:2]-ctr,axis=1).max()+1e-9)
        if not ids:continue
        q=xy[ids]-a[:2];u=b[:2]-a[:2];v=c[:2]-a[:2];det=u[0]*v[1]-v[0]*u[1]
        if abs(det)<1e-15:continue
        j=(q[:,0]*v[1]-q[:,1]*v[0])/det;k=(u[0]*q[:,1]-u[1]*q[:,0])/det
        ok=(j>=-1e-6)&(k>=-1e-6)&(j+k<=1.000001)
        z[np.asarray(ids)[ok]]=a[2]+j[ok]*(b[2]-a[2])+k[ok]*(c[2]-a[2])
    return z
def build(path):
    sig=C.inputs_digest();src=Asset(99);old=Asset(100)
    if C.sha(C.SOURCE)!=C.SOURCE_SHA or any(a.d['asset']['extras']['source97SHA256']!=C.SOURCE_SHA for a in (old,src)):raise ValueError('元97の不一致')
    d=B.B.W['Document']();sd=src.d;d.data['samplers']=deepcopy(sd['samplers'])
    d.data['extensionsUsed']=list(sd['extensionsUsed']);ext=deepcopy(sd['extensions']['VRMC_vrm']);ext['meta'].update(name='候補6 表情試験102',version='102')
    d.data['extensions']={'VRMC_vrm':ext};d.data['nodes']=deepcopy(sd['nodes'][:len(C.BONES)])
    for n in d.data['nodes']:n['name']=n['name'].replace('99_','102_')
    def copy_acc(i):
        a=dict(sd['accessors'][i]);v=a['bufferView'];a['bufferView']=d.view(bytes(C.view(sd,src.b,v)),sd['bufferViews'][v].get('target'));return d.add('accessors',a)
    sk=deepcopy(sd['skins'][0]);sk.update(name='102_試験骨',inverseBindMatrices=copy_acc(sk['inverseBindMatrices']))
    d.data['skins']=[sk];d.data['scenes'][0]['nodes']=[sk['joints'][0]]
    d.data['asset']=deepcopy(sd['asset']);d.data['asset']['generator']='候補6 102 / single mouth UV'
    d.data['asset']['extras']['buildInputsSHA256']=sig
    ex={**ext['expressions']['preset'],**ext['expressions']['custom']};nodes={};mats={};cap_pts=[];cap_ix=[];cells={};capmax={}
    lo=np.array([-M.SPAN/2,M.CY-M.H*M.PITCH/2]);pitch=np.array([M.SPAN/144,M.H*M.PITCH/104])
    oldrange=json.loads((C.ROOT/'99_構造.json').read_text())['charts']['口']['lookup_range']
    low=np.floor((np.array(oldrange[0])+1)*N/20).astype(int)-1;high=np.ceil((np.array(oldrange[1])-1)*N/20).astype(int)+1
    xx,yy=np.meshgrid(np.arange(low[0],high[0]+1),np.arange(low[1],high[1]+1));ox=np.floor(xx*20/N+.503).astype(int);oy=np.floor(yy*20/N+.503).astype(int)
    ox=np.clip(ox,oldrange[0][0],oldrange[1][0]);oy=np.clip(oy,oldrange[0][1],oldrange[1][1])
    # Clean underlying appearance from the actual head and clean 100 cap, with no mouth artwork.
    R=import_module('99_vrm_shots');reader=R.Viewer(C.ROOT/'100_試験.vrm')
    back=reader.photo([v for v in reader.pose({}) if v[0] in ('100_頭','100_口の肌')],0,close=True)[0]
    bg=np.asarray(back.resize((144,104),Image.Resampling.LANCZOS),dtype='i2')
    for ni,n in enumerate(sd['nodes']):
        if 'mesh' not in n:continue
        name=n['name'];p=src.prim(name);mi=p['material']
        if name.startswith('99_眼'):continue
        if name.startswith('99_口_'):
            pos,uv,ix=src.geo(name);faces=ix.reshape(-1,3);cap_ix.extend(ix+len(cap_pts));cap_pts.extend(pos)
            im=np.asarray(src.image(mi).convert('RGB'));h,w=im.shape[:2]
            ij=np.floor((pos[faces,:2].mean(1)-lo)/pitch).astype(int)
            for (i,j),face in zip(ij,faces):
                key=int(i),int(j);capmax[key]=max(capmax.get(key,-np.inf),pos[face,2].max())
                if key in cells:continue
                u,v=np.floor(uv[face[0]]*[w,h]).astype(int)
                rgba=im[v+oy,u+ox];rgb=bg[103-j,i]
                # Each texel holds a complete composited source colour. Zero alpha on matching clean skin.
                alpha=np.max(abs(rgba.astype('i2')-rgb),axis=2)>4
                if alpha.any():cells[key]=np.dstack([rgba,alpha.astype('B')*255])
            continue
        name=name.replace('99_','102_')
        md=deepcopy(sd['meshes'][n['mesh']]);pp=md['primitives'][0];pp['attributes']={k:copy_acc(i) for k,i in p['attributes'].items()}
        pp['indices']=copy_acc(p['indices'])
        if 'targets' in pp:pp['targets']=[{k:copy_acc(i) for k,i in t.items()} for t in p['targets']]
        mat=deepcopy(sd['materials'][mi]);tex=mat['pbrMetallicRoughness']['baseColorTexture'];t=deepcopy(sd['textures'][tex['index']]);im=deepcopy(sd['images'][t['source']]);im['bufferView']=d.view(bytes(C.view(sd,src.b,im['bufferView'])))
        im['name']=mat['name']=name;t['source']=d.add('images',im);tex['index']=d.add('textures',t)
        mats[mi]=pp['material']=d.add('materials',mat);md['name']=name
        nodes[ni]=d.add('nodes',dict(name=name,mesh=d.add('meshes',md),skin=0));d.data['scenes'][0]['nodes'].append(nodes[ni])
    for e in ex.values():
        e['textureTransformBinds']=[dict(b,material=mats[b['material']]) for b in e['textureTransformBinds'] if b['material'] in mats]
        for b in e['morphTargetBinds']:b['node']=nodes[b['node']]
    p=np.asarray(cap_pts);capuv=(p[:,:2]-lo)/(pitch*[144,104]);capuv[:,1]=1-capuv[:,1]
    B.attach(d,'102_頭_口の下',p,capuv,cap_ix,B.material(d,'102_頭_口の下',back))
    # No mouth stages overlap. Each logical image pixel occupies its own adjacent quad.
    keys=sorted(cells);ny,nx=xx.shape;cols=min(4096//nx,max(1,int(np.ceil(np.sqrt(len(keys)*ny/nx)))))
    rows=(len(keys)+cols-1)//cols;atlas=np.zeros((rows*ny,cols*nx,4),dtype='B')
    xy=[];uv=[];indices=[];floors={};corners=[]
    for l,(i,j) in enumerate(keys):
        row,col=divmod(l,cols);atlas[row*ny:(row+1)*ny,col*nx:(col+1)*nx]=cells[i,j]
        four=[(i,j),(i+1,j),(i+1,j+1),(i,j+1)];corners.extend(four)
        for v in four:floors[v]=max(floors.get(v,-1),capmax[i,j])
        xy.extend(lo+pitch*np.array(four));indices.extend(l*4+t for t in (0,1,2,0,2,3))
        uv.extend([((col*nx-low[0]+.503)/atlas.shape[1],(row*ny-low[1]+.503)/atlas.shape[0])]*4)
    xy=np.asarray(xy);minz=np.array([floors[v] for v in corners])+.00065
    rest=np.maximum(sample_depth(*support(old,'100_口_00_00','aa'),xy),minz)
    full=np.maximum(sample_depth(*support(old,'100_口_32_00','aa'),xy),rest)
    # The neutral omega is part of the cap in 97. Store it there and erase it in every
    # non-neutral lookup cell. The sole foreground sheet can now keep its approved open depth
    # even if procedural and emotional weights add up to more than one.
    capcells=[j for j,key in enumerate(keys) if cells[key][-low[1],-low[0],3]]
    cpcols=max(1,int(np.ceil(np.sqrt(len(capcells)*ny/nx))));cprows=(len(capcells)+cpcols-1)//cpcols
    cptex=np.zeros((cprows*ny,cpcols*nx,3),'B');cppos=[];cpuv=[];cpidx=[]
    back_map=np.column_stack((xy,rest))
    for l,j in enumerate(capcells):
        i,h=keys[j];row,col=divmod(l,cpcols);neutral=cells[i,h][-low[1],-low[0],:3]
        cptex[row*ny:(row+1)*ny,col*nx:(col+1)*nx]=bg[103-h,i]
        cptex[row*ny-low[1],col*nx-low[0]]=neutral
        cppos.extend(back_map[j*4:j*4+4]);cpuv.extend([((col*nx-low[0]+.503)/cptex.shape[1],(row*ny-low[1]+.503)/cptex.shape[0])]*4)
        cpidx.extend(l*4+t for t in (0,1,2,0,2,3))
    cm=B.material(d,'102_口のふた',Image.fromarray(cptex),lookup=True)
    B.attach(d,'102_口のふた',cppos,cpuv,cpidx,cm)
    # A common xy tessellation gives a lower bound inside each triangle by its three vertices.
    front=np.maximum(full,rest+.00065)
    for l in range(len(keys)):
        row,col=divmod(l,cols);atlas[row*ny-low[1],col*nx-low[0],3]=0
    mat=B.material(d,'102_口の絵',Image.fromarray(atlas),'MASK',lookup=True);d.data['materials'][mat]['alphaCutoff']=.5
    B.attach(d,'102_口の絵',np.column_stack((xy,front)),uv,indices,mat)
    for k,(dx,dy) in C.old['mouth_vectors']().items():
        for m,shape in ((mat,atlas.shape),(cm,cptex.shape)):
            ex[k]['textureTransformBinds'].append(dict(material=m,scale=[1,1],offset=[dx*N/20/shape[1],dy*N/20/shape[0]]))
    capverts=np.concatenate([np.arange(j*4,j*4+4) for j in capcells])
    stats=dict(grid=[int(q) for q in (nx,ny)],tiles=N,active_cells=len(keys),cap_cells=len(capcells),pixels=[atlas.shape[1],atlas.shape[0]],gap_mm=float((front[capverts]-rest[capverts]).min()*1000),max_gap_mm=float((front[capverts]-rest[capverts]).max()*1000),max_delta_mm=0.)
    d.data['asset']['extras']['mouth102']=stats
    eye_stats={};import_module('102_eye_surface').append(d,src,ex,eye_stats)
    d.data['asset']['extras']['eyes102']=eye_stats
    if C.inputs_digest()!=sig:raise RuntimeError('作業中に入力の変更')
    C.write(path,d.data,d.bin);print(stats,path.stat().st_size,flush=True)
if __name__=='__main__':build(Path(sys.argv[1]) if len(sys.argv)>1 else C.VRM)

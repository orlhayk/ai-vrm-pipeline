"""94の保存メッシュを単独・混合の元の重みで投影し、口の絵と対照写真を作る。"""
from importlib import import_module
import math
import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates
B=import_module('95_build')
NAMES=('あ','い','う','え','お','にっこり')
STEMS=('a','i','u','e','o')
# 正面のテクスチャと45度の比較窓。単位はメートル、glTF座標。
W,H=352,256
SPAN=.054
CY,CZ=1.383,.086
PITCH=SPAN/W
levels=np.arange(256)/255
LINEAR=np.where(levels<=.04045,levels/12.92,((levels+.055)/1.055)**2.4)
def rgba(pic):
    a=np.asarray(pic.convert('RGBA'))
    return np.dstack((LINEAR[a[:,:,:3]],a[:,:,3]/255)).astype('f')
def encode(a):
    col=np.clip(a[:,:,:3],0,1)
    return Image.fromarray(np.uint8(np.rint(255*np.where(col<.0031308,12.92*col,1.055*col**(1/2.4)-.055))))
def projection(p,angle):
    sn,cs=math.sin(math.radians(angle)),math.cos(math.radians(angle))
    return np.stack(((p[:,0]*cs-(p[:,2]-CZ)*sn)/PITCH+W/2,
                     (CY-p[:,1])/PITCH+H/2,(p[:,2]-CZ)*cs+p[:,0]*sn),axis=1)
def fragments(p,uv,ix,angle):
    """被覆画素と重心補間。1面の重なる三角形は最も手前を採用。"""
    pp=projection(p,angle)
    tri=pp[ix]; lo=np.maximum(np.ceil(tri[:,:,:2].min(1)-.5),0).astype(int)
    hi=np.minimum(np.floor(tri[:,:,:2].max(1)-.5),[W-1,H-1]).astype(int)
    ext=np.maximum(hi-lo+1,0);counts=ext.prod(1)
    ids=np.repeat(np.arange(len(ix)),counts)
    if not ids.size:return None
    local=np.arange(ids.size)-np.repeat(counts.cumsum()-counts,counts)
    x=lo[ids,0]+local%ext[ids,0];y=lo[ids,1]+local//ext[ids,0]
    a,b,c=tri[ids].transpose(1,0,2)
    dx=x+.5-a[:,0];dy=y+.5-a[:,1]
    ux,uy=(b-a)[:,:2].T; vx,vy=(c-a)[:,:2].T
    den=ux*vy-uy*vx
    with np.errstate(divide='ignore',invalid='ignore'):
        j=(dx*vy-dy*vx)/den;k=(dy*ux-dx*uy)/den
    with np.errstate(invalid='ignore'):
        good=(j>=-1e-7)&(k>=-1e-7)&(j+k<=1.0000001)
    j=j[good];k=k[good];ids=ids[good]
    pixel=(y*W+x)[good]
    bary=np.stack((1-j-k,j,k),1)
    z=(tri[ids,:,2]*bary).sum(1)
    order=np.lexsort((-z,pixel)); best=order[np.r_[True,np.diff(pixel[order])!=0]] if len(order) else order
    return pixel[best],z[best],(uv[ix[ids[best]]]*bary[best,:,None]).sum(1)
def paint(canvas,depth,frag,texture,surface=None):
    if frag is None:return
    px,z,uv=frag;ok=z>=depth[px]-1e-8
    px,z,uv=px[ok],z[ok],uv[ok]
    if not len(px):return
    h,w=texture.shape[:2];xy=[uv[:,1]*h-.5,uv[:,0]*w-.5]
    col=np.stack([map_coordinates(texture[:,:,c],xy,order=1,mode='nearest',prefilter=False) for c in range(4)],1)
    alpha=col[:,3:4]
    canvas[px]=canvas[px]*(1-alpha)+col[:,:3]*alpha
    if surface is not None:
        keep=alpha[:,0]>.10;surface[px[keep]]=z[keep]
    opaque=alpha[:,0]>.995;depth[px[opaque]]=z[opaque]
class Mouth:
    def __init__(self,obs,skin):
        def geo(name):
            for s,p,u,i,keys in B.get_geom(obs[name],name):
                yield np.array(p),np.array(u),np.array(i).reshape(-1,3),{k:np.array(d) for k,d in keys.items()}
        self.parts=list(geo('口86_絵'));self.head=next(geo(B.L['BODY']))
        self.skin=rgba(skin)
        old=B.A/'90_assets';neutral=Image.open(old/'mouth90_neutral.png').convert('RGBA')
        clean=Image.composite(Image.open(old/'mouth_clean_rgb.png').convert('RGB'),neutral.convert('RGB'),Image.open(old/'mouth_erase_mask.png').convert('L')).convert('RGBA')
        clean.putalpha(neutral.getchannel('A'))
        self.cap=[rgba(neutral),rgba(clean)]
        self.tex={s:rgba(B.pair(B.A/'92_mouth',s)) for s in (*STEMS,'omega','pen')}
        self.phases=B.runpy.run_path(str(B.C.ROOT/'入力/92_mouth_build.py'))['phases']
        self.bases={}
    def base(self,angle,opened):
        key=(angle,opened)
        if key not in self.bases:
            col=np.full((W*H,3),.8,dtype='f');depth=np.full(W*H,-10.)
            for (p,u,i,_),tex in [(self.head,self.skin),(self.parts[0],self.cap[int(opened)])]:
                paint(col,depth,fragments(p,u,i,angle),tex)
            self.bases[key]=(col,depth)
        return self.bases[key]
    def render(self,weights,angle,with_depth=False):
        total=sum(weights);col,depth=self.base(angle,total>0)
        col=col.copy();depth=depth.copy();surface=depth.copy()
        if total:
            q=np.array(weights)/total;j,o=self.phases(min(total,1))
            for slot in (2,1):
                if slot==2 and (total<=.22 or sum(q[:5])<=0):continue
                if slot==1 and q[5]==0 and o>=.68:continue
                p,u,ix,keys=self.parts[slot];v=p.copy()
                for n,r,w in zip(NAMES,q,weights):
                    if not r:continue
                    v+=keys[n]*w+keys['つながり_'+n]*(r*j*(1-o))+keys['配分_'+n]*(r*o-w)
                v+=keys['線_上縁へ']*(1-q[5])*(min(1,o/.68)-o)
                if slot==2:terms=[(self.tex[s],r/sum(q[:5])) for s,r in zip(STEMS,q) if r]
                else:
                    f=max(0,min(1,(j-.7)/.3));terms=[(self.tex[s],r) for s,r in [('omega',1-f),('pen',f)] if r]
                if len(terms)==1:tex=terms[0][0]
                else:
                    alpha=sum(im[:,:,3]*w for im,w in terms)
                    rgb=sum(im[:,:,:3]*im[:,:,3:]*w for im,w in terms)/np.maximum(alpha[:,:,None],1e-9)
                    tex=np.dstack((rgb,alpha))
                paint(col,depth,fragments(v,u,ix,angle),tex,surface)
        image=encode(col.reshape(H,W,3))
        return (image,surface.reshape(H,W)+CZ) if with_depth else image

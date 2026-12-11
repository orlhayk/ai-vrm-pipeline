# 依頼112: スカートの列を24列に引き直す（ももの真ん中に列を置く）＋パーカーのすそに24列。元の頂点は動かさない。
import bpy, numpy as np, math
from mathutils import Vector
arm=bpy.data.objects['候補6_骨_106']
def sm(a,b,x):
    t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def wco(o):
    n=len(o.data.vertices); a=np.empty(n*3); o.data.vertices.foreach_get('co',a); a=a.reshape(-1,3)
    M=np.array(o.matrix_world); return a@M[:3,:3].T+M[:3,3]
LEGX=0.0735
def radius(co,ang,th,z,dz=0.02,da=math.radians(10),q=0.9):
    d=np.abs((ang-th+np.pi)%(2*np.pi)-np.pi)
    for _ in range(12):          # 前あきなどで頂点が無い向きは、角度の幅も広げる（終わらないくり返しを防ぐ）
        m=(d<da)&(np.abs(co[:,2]-z)<dz)
        if m.sum()>3: break
        dz*=1.4; da*=1.4
    else: raise RuntimeError('radius: 頂点が見つからない')
    return float(np.quantile(np.hypot(co[m,0],co[m,1]),q))
HALF=[-73,'RF',-42,-28,-14,0,15,30,'RB',62,76]
def chain_dirs():
    L=[('C',-90,1)]+[(a,a,1) for a in HALF]+[('C',90,1)]+[(a,a,-1) for a in reversed(HALF)]
    return L   # (種類, 角度, 左右)
def build(co,zs,scale,prefix,parent,nb):
    ang=np.arctan2(co[:,1],co[:,0]); NEW={}; angs=[]
    for i,(kind,a,side) in enumerate(chain_dirs()):
        pts=[]
        for z in zs:
            if kind in('RF','RB'):
                th=math.radians(-56 if kind=='RF' else 48)
                for _ in range(4):
                    r=radius(co,ang,th if side>0 else math.pi-th,z)*scale
                    th=math.acos(min(1,LEGX/r))*(-1 if kind=='RF' else 1)
            else:
                th=math.radians(a)
            tt=th if side>0 else math.pi-th
            r=radius(co,ang,tt,z)*scale
            pts.append(Vector((r*math.cos(tt),r*math.sin(tt),z)))
        par=parent
        for k in range(nb):
            nm='%s_%02d_%d'%(prefix,i,k+1); NEW[nm]=(pts[k],pts[k+1],par); par=nm
        angs.append(math.atan2(pts[1].y,pts[1].x))
    return NEW,np.array(angs)
sk=bpy.data.objects['スカート候補4']; cs=wco(sk)
pk=bpy.data.objects['パーカー候補3']; cp=wco(pk)
body=(np.abs(cp[:,0])<0.22)&(cp[:,2]<1.03)
NEWS,ANG_S=build(cs,[0.965,0.845,0.722],0.96,'skirt',  'hips',2)
NEWH,ANG_H=build(cp[body],[0.995,0.858],0.97,'suso','hips',1)
NEW=dict(NEWS); NEW.update(NEWH)
bpy.context.view_layer.objects.active=arm
for o in bpy.context.selected_objects: o.select_set(False)
arm.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
eb=arm.data.edit_bones; Mi=arm.matrix_world.inverted()
for b in [b for b in eb if b.name.startswith(('skirt_','suso_'))]: eb.remove(b)
for n,(h,t,p) in NEW.items():
    b=eb.new(n); b.head=Mi@Vector(h); b.tail=Mi@Vector(t); b.parent=eb[p]; b.use_connect=False
bpy.ops.object.mode_set(mode='OBJECT')
for n in NEW: arm.pose.bones[n].rotation_mode='QUATERNION'
print('骨',len(arm.data.bones))
def getw(o,names):
    W=np.zeros((len(o.data.vertices),len(names))); idx={o.vertex_groups[n].index:j for j,n in enumerate(names) if n in o.vertex_groups}
    for v in o.data.vertices:
        for ge in v.groups:
            if ge.group in idx: W[v.index,idx[ge.group]]=ge.weight
    return W
def setw(o,name,idx,w):
    g=o.vertex_groups.get(name) or o.vertex_groups.new(name=name)
    idx=np.asarray(idx); w=np.asarray(w); z=idx[w<=1e-4]
    if len(z): g.remove([int(i) for i in z])
    for i,x in zip(idx[w>1e-4],w[w>1e-4]): g.add([int(i)],float(x),'REPLACE')
def angw(vang,chain_ang):
    order=np.argsort(chain_ang); ca=chain_ang[order]; n=len(ca)
    j=np.searchsorted(ca,vang)%n; i=(j-1)%n
    span=(ca[j]-ca[i])%(2*np.pi); fr=((vang-ca[i])%(2*np.pi))/np.maximum(span,1e-9)
    return order[i],order[j],np.clip(fr,0,1)
# ---- スカート
for g in [g for g in sk.vertex_groups if g.name.startswith('skirt_')]: sk.vertex_groups.remove(g)
st=['hips','spine','chest']; W=getw(sk,st); s=W.sum(1); W[s<1e-6,0]=1; W/=W.sum(1,keepdims=True)
t=np.clip((0.965-cs[:,2])/(0.965-0.722),0,1); dyn=sm(0.0,0.2,t); w2=sm(0.40,0.72,t)*dyn; w1=dyn-w2
allv=np.arange(len(cs)); i0,i1,fr=angw(np.arctan2(cs[:,1],cs[:,0]),ANG_S)
for j,nm in enumerate(st): setw(sk,nm,allv,W[:,j]*(1-dyn))
for i in range(24):
    w=np.where(i0==i,1-fr,0)+np.where(i1==i,fr,0)
    setw(sk,'skirt_%02d_1'%i,allv,w*w1); setw(sk,'skirt_%02d_2'%i,allv,w*w2)
# ---- パーカーのすそ（ももの骨の重みをやめる）
names=[g.name for g in pk.vertex_groups if not g.name.startswith('suso_')]; W=getw(pk,names)
for leg in ('upper_leg.L','upper_leg.R'):
    if leg in names:
        j=names.index(leg); print(leg,'の重みがあった頂点',int((W[:,j]>0.01).sum())); W[:,names.index('hips')]+=W[:,j]; W[:,j]=0
W/=np.maximum(W.sum(1,keepdims=True),1e-9)
dyn=np.where(body,1-sm(0.90,1.0,cp[:,2]),0)
i0,i1,fr=angw(np.arctan2(cp[:,1],cp[:,0]),ANG_H); allv=np.arange(len(cp))
for j,nm in enumerate(names): setw(pk,nm,allv,W[:,j]*(1-dyn))
m=dyn>1e-4
for i in range(24):
    w=np.where(i0==i,1-fr,0)+np.where(i1==i,fr,0)
    setw(pk,'suso_%02d_1'%i,allv[m],(w*dyn)[m])
print('重み完了')

# 依頼111: ゆれ用の骨（スカート16列x2・髪・ひも・フード）と重み。元の頂点は動かさない。
import bpy, bmesh, numpy as np, math
from mathutils import Vector
ARM='候補6_骨_106'
arm=bpy.data.objects[ARM]
def sm(a,b,x):
    t=np.clip((x-a)/(b-a),0,1); return t*t*(3-2*t)
def wco(o): 
    n=len(o.data.vertices); a=np.empty(n*3); o.data.vertices.foreach_get('co',a); a=a.reshape(-1,3)
    M=np.array(o.matrix_world); return a@M[:3,:3].T+M[:3,3]
def islands(o):
    bm=bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table()
    lab=[-1]*len(bm.verts); n=0
    for v in bm.verts:
        if lab[v.index]>=0: continue
        st=[v]; lab[v.index]=n
        while st:
            a=st.pop()
            for e in a.link_edges:
                b=e.other_vert(a)
                if lab[b.index]<0: lab[b.index]=n; st.append(b)
        n+=1
    bm.free(); return np.array(lab)
NEW={}   # name -> (head, tail, parent)
# ---------- スカート ----------
sk=bpy.data.objects['スカート候補4']; cs=wco(sk)
NS=16; SZ=[0.965,0.845,0.722]
ang_s=np.arctan2(cs[:,1],cs[:,0])
def ring_pt(co,ang,th,z,cx=0,cy=0,dz=0.02,da=math.radians(13),q=0.9):
    d=np.abs((ang-th+np.pi)%(2*np.pi)-np.pi)
    while True:
        m=(d<da)&(np.abs(co[:,2]-z)<dz)
        if m.sum()>3: break
        dz*=1.5
    r=np.hypot(co[m,0]-cx,co[m,1]-cy)
    return np.quantile(r,q)
for i in range(NS):
    th=2*np.pi*i/NS
    pts=[]
    for z in SZ:
        r=ring_pt(cs,ang_s,th,z)
        pts.append(Vector((r*0.96*math.cos(th),r*0.96*math.sin(th),z)))
    NEW['skirt_%02d_1'%i]=(pts[0],pts[1],'hips'); NEW['skirt_%02d_2'%i]=(pts[1],pts[2],'skirt_%02d_1'%i)
# ---------- 髪 ----------
hr=bpy.data.objects['C候補1 髪']; ch=wco(hr); lab_h=islands(hr)
HC=np.array([0.0,0.035,1.47]); NH=10
ang_h=np.arctan2(ch[:,1]-HC[1],ch[:,0]-HC[0])
HZ=[1.50,1.43,1.34]
for i in range(NH):
    th=2*np.pi*i/NH
    d=np.abs((ang_h-th+np.pi)%(2*np.pi)-np.pi); m=d<math.radians(18)
    zmin=np.quantile(ch[m,2],0.03)
    zs=[1.50,(1.50+zmin)/2,zmin]
    pts=[]
    for z in zs:
        mm=m&(np.abs(ch[:,2]-z)<0.025)
        r=np.quantile(np.hypot(ch[mm,0]-HC[0],ch[mm,1]-HC[1]),0.8) if mm.sum()>3 else 0.1
        pts.append(Vector((HC[0]+r*0.9*math.cos(th),HC[1]+r*0.9*math.sin(th),z)))
    NEW['hair_%02d_1'%i]=(pts[0],pts[1],'head'); NEW['hair_%02d_2'%i]=(pts[1],pts[2],'hair_%02d_1'%i)
# あほ毛: z>1.61 の島
aho=None
for l in np.unique(lab_h):
    c=ch[lab_h==l]
    if c[:,2].min()>1.60: aho=l
ca=ch[lab_h==aho]; lo=ca[ca[:,2]<ca[:,2].min()+0.008].mean(0); hi=ca[ca[:,2]>ca[:,2].max()-0.008].mean(0)
far=ca[np.argmax(np.linalg.norm(ca-lo,axis=1))]
NEW['ahoge_1']=(Vector(lo),Vector((lo+far)/2+np.array([0,0,0.012])),'head'); NEW['ahoge_2']=(Vector((lo+far)/2+np.array([0,0,0.012])),Vector(far),'ahoge_1')
# ---------- パーカーのひも ----------
pk=bpy.data.objects['パーカー候補3']; cp=wco(pk); lab_p=islands(pk)
strings={}
for l in np.unique(lab_p):
    c=cp[lab_p==l]
    if len(c)<50: continue
    if abs(c[:,0].mean())>0.07 and abs(c[:,0].mean())<0.095 and c[:,2].max()<1.28 and c[:,1].max()<-0.10 and (c[:,0].max()-c[:,0].min())<0.03:
        s='L' if c[:,0].mean()>0 else 'R'; strings.setdefault(s,[]).append(l)
print('ひもの島',strings)
for s,ls in strings.items():
    m=np.isin(lab_p,ls); c=cp[m]; z1,z0=c[:,2].max(),c[:,2].min()
    zs=np.linspace(z1-0.01,z0,4); pts=[]
    for z in zs:
        mm=np.abs(c[:,2]-z)<0.012; pts.append(Vector(c[mm].mean(0)))
    par='upperChest'
    for k in range(3):
        NEW['himo_%s_%d'%(s,k+1)]=(pts[k],pts[k+1],par); par='himo_%s_%d'%(s,k+1)
# ---------- フード ----------
mh=(lab_p==np.bincount(lab_p).argmax())&(cp[:,1]>0.085)&(cp[:,2]>1.17)&(np.abs(cp[:,0])<0.16)
c=cp[mh]; print('フード頂点',mh.sum(), c.min(0), c.max(0))
top=Vector((0,0.07,1.315)); bot=Vector((0,float(c[:,1].max())-0.02,float(c[c[:,1]>c[:,1].max()-0.03][:,2].mean())))
NEW['hood_1']=(top,(top+bot)/2,'upperChest'); NEW['hood_2']=((top+bot)/2,bot,'hood_1')
# ---------- 骨を作る ----------
bpy.context.view_layer.objects.active=arm
for o in bpy.context.selected_objects: o.select_set(False)
arm.select_set(True); arm.hide_set(False)
bpy.ops.object.mode_set(mode='EDIT')
eb=arm.data.edit_bones; Mi=arm.matrix_world.inverted()
for n in list(NEW):
    if n in eb: eb.remove(eb[n])
for n,(h,t,p) in NEW.items():
    b=eb.new(n); b.head=Mi@Vector(h); b.tail=Mi@Vector(t); b.parent=eb[p]; b.use_connect=False; b.use_deform=True
bpy.ops.object.mode_set(mode='OBJECT')
for n in NEW: arm.pose.bones[n].rotation_mode='QUATERNION'
print('骨の数',len(arm.data.bones))
# ---------- 重み ----------
def setw(o,name,idx,w):
    g=o.vertex_groups.get(name) or o.vertex_groups.new(name=name)
    for i,x in zip(idx,w):
        if x>1e-4: g.add([int(i)],float(x),'REPLACE')
        else: g.remove([int(i)])
def getw(o):
    names=[g.name for g in o.vertex_groups]; W=np.zeros((len(o.data.vertices),len(names)))
    for v in o.data.vertices:
        for ge in v.groups: W[v.index,ge.group]=ge.weight
    return names,W
def angblend(ang,N):
    f=(ang%(2*np.pi))/(2*np.pi)*N; i0=np.floor(f).astype(int)%N; fr=f-np.floor(f); return i0,(i0+1)%N,fr
# スカート
names,W=getw(sk); W/=np.maximum(W.sum(1,keepdims=True),1e-9)
ih=names.index('hips')
for leg in ('upper_leg.L','upper_leg.R'):
    j=names.index(leg); W[:,ih]+=W[:,j]; W[:,j]=0
t=np.clip((0.965-cs[:,2])/(0.965-0.722),0,1)
dyn=sm(0.0,0.2,t); w2=sm(0.40,0.72,t)*dyn; w1=dyn-w2
i0,i1,fr=angblend(ang_s,NS); allv=np.arange(len(cs))
for j,nm in enumerate(names): setw(sk,nm,allv,W[:,j]*(1-dyn))
for i in range(NS):
    for k,wk in ((1,w1),(2,w2)):
        w=np.where(i0==i,1-fr,0)+np.where(i1==i,fr,0)
        setw(sk,'skirt_%02d_%d'%(i,k),allv,w*wk)
# 髪（あほ毛は別）
zh=ch[:,2]; isaho=(lab_h==aho)
dynh=sm(1.50,1.44,2*1.47-zh)  # placeholder, overwritten below
dynh=1-sm(1.43,1.50,zh)          # 1.50より上は頭、1.43より下はゆれ骨
rh=np.hypot(ch[:,0]-HC[0],ch[:,1]-HC[1])
w2h=(1-sm(1.36,1.44,zh))*dynh; w1h=dynh-w2h
i0,i1,fr=angblend(ang_h,NH); allv=np.arange(len(ch))
dynh[isaho]=0;w1h[isaho]=0;w2h[isaho]=0
headw=1-dynh; 
ta=np.clip((ch[:,2]-lo[2])/(far[2]-lo[2]+1e-9),0,1) if abs(far[2]-lo[2])>0.01 else np.clip(np.linalg.norm(ch-lo,axis=1)/np.linalg.norm(far-lo),0,1)
ta=np.clip(np.linalg.norm(ch-lo,axis=1)/np.linalg.norm(far-lo),0,1)
a1=np.where(isaho,sm(0.0,0.25,ta)*(1-sm(0.4,0.7,ta)),0); a2=np.where(isaho,sm(0.4,0.7,ta),0)
headw=np.where(isaho,1-a1-a2,headw)
setw(hr,'head',allv,headw); setw(hr,'ahoge_1',allv,a1); setw(hr,'ahoge_2',allv,a2)
for i in range(NH):
    w=np.where(i0==i,1-fr,0)+np.where(i1==i,fr,0)
    setw(hr,'hair_%02d_1'%i,allv,w*w1h); setw(hr,'hair_%02d_2'%i,allv,w*w2h)
# ひも
names,W=getw(pk); W/=np.maximum(W.sum(1,keepdims=True),1e-9); allv=np.arange(len(cp))
for s,ls in strings.items():
    m=np.isin(lab_p,ls); c=cp[m]; z1,z0=c[:,2].max(),c[:,2].min()
    tt=np.clip((z1-0.01-cp[:,2])/(z1-0.01-z0),0,1)*3
    ws=[np.clip(1-np.abs(tt-0.5-k),0,1) for k in range(3)]; ws[0]=np.where(tt<0.5,1,ws[0]); ws[2]=np.where(tt>2.5,1,ws[2])
    root=1-sm(0.0,0.35,tt)   # 上のつけ根は胸に固定
    for j,nm in enumerate(names):
        setw(pk,nm,allv[m],(W[:,j]*root)[m])
    for k in range(3): setw(pk,'himo_%s_%d'%(s,k+1),allv[m],(ws[k]*(1-root))[m])
# フード
names,W=getw(pk); W/=np.maximum(W.sum(1,keepdims=True),1e-9)
dy=sm(0.085,0.125,cp[:,1])*sm(1.17,1.21,cp[:,2])*(1-sm(0.13,0.17,np.abs(cp[:,0])))*(lab_p==np.bincount(lab_p).argmax())
zmid=float(((top+bot)/2).z)
h2=sm(zmid+0.03,zmid-0.03,cp[:,2]) if False else (1-sm(zmid-0.03,zmid+0.03,cp[:,2]))
m=dy>1e-4
for j,nm in enumerate(names): setw(pk,nm,allv[m],(W[:,j]*(1-dy*0.8))[m])
setw(pk,'hood_1',allv[m],(dy*0.8*(1-h2))[m]); setw(pk,'hood_2',allv[m],(dy*0.8*h2)[m])
print('重み完了')

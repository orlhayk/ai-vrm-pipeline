# 修正16番: パーカーの前を体へ寄せる（空洞をへらす）。
#  - 前から +Y の光線で、ブラウス・体・スカートまでのすき間 g を測る。
#  - g が G0 より大きい分を S 倍に縮める（g' = G0 + (g-G0)*S）。横(|x| 7.5→11.5cm)へ行くほど弱める。
#  - 動かす量は、面のつながりで IT 回ならして、腰の段（ブラウス→スカート）で折れ目が出ないようにする。
#  - ならした後、体へめりこまないよう すき間 GMIN を守る。
import bpy,numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
def fit(G0=0.012,S=0.2,IT=40,GMIN=0.006):
    vs=[];fs=[]
    for n in ('ブラウス候補3','候補6 v3 段1 仕上げ直し','スカート候補4'):
        o=bpy.data.objects[n]; b=len(vs); vs+=[o.matrix_world@v.co for v in o.data.vertices]; fs+=[tuple(i+b for i in p.vertices) for p in o.data.polygons]
    T=BVHTree.FromPolygons(vs,fs)
    pk=bpy.data.objects['パーカー候補3']; me=pk.data; MW=pk.matrix_world; MI=MW.inverted(); n=len(me.vertices)
    def sm(a,b,x):
        t=min(1,max(0,(x-a)/(b-a))); return t*t*(3-2*t)
    dy=np.zeros(n); gap=np.full(n,np.nan)
    P=[MW@v.co for v in me.vertices]
    for i,p in enumerate(P):
        if p.y>0.0: continue
        h=T.ray_cast(Vector((p.x,-0.6,p.z)),Vector((0,1,0)),1.0)
        if h[0] is None: continue
        g=h[0].y-p.y; gap[i]=g
        wx=1-sm(0.075,0.115,abs(p.x))
        if g>G0 and wx>0: dy[i]=(g-(G0+(g-G0)*S))*wx
    E=np.zeros(len(me.edges)*2,dtype=np.int64); me.edges.foreach_get('vertices',E); E=E.reshape(-1,2)
    deg=np.bincount(E.ravel(),minlength=n)+1e-9
    for _ in range(IT):
        A=np.zeros(n); np.add.at(A,E[:,0],dy[E[:,1]]); np.add.at(A,E[:,1],dy[E[:,0]])
        dy=0.5*dy+0.5*A/deg
    ok=~np.isnan(gap)
    dy[ok]=np.minimum(dy[ok],np.maximum(gap[ok]-GMIN,0.0))     # めりこみ止め
    dy[dy<0]=0
    for i,v in enumerate(me.vertices):
        if dy[i]>1e-5:
            p=P[i].copy(); p.y+=dy[i]; v.co=MI@p
    me.update()
    z=np.array([p.z for p in P]); m=dy>1e-5
    return dict(moved=int(m.sum()),mean_mm=round(float(dy[m].mean())*1000,1),max_mm=round(float(dy.max())*1000,1),hem_max_mm=round(float(dy[z<0.93].max())*1000,1))

# ---- やり直し（採用する方）: 前側をまとめて同じ割合で体へ引く。形（ひも・ジッパー・しわ）はそのまま縮む。
#  fit() は、体の形に沿って寄せるので前あきが波打ち、ひもが埋もれた（失敗）。
import math
YR=-0.02
AMT=1.0     # 修正19番: 寄せる強さ。1.0=16番・18番の寄せ方、0.0=寄せる前。オーナー「修正前と真ん中ぐらい」→ 0.5
def _sm(a,b,x):
    t=min(1,max(0,(x-a)/(b-a))); return t*t*(3-2*t)
def kz(z):
    k=0.72-0.22*(_sm(1.10,1.17,z)*(1-_sm(1.24,1.31,z)))     # 胸の上のふくらみは強めに引く
    return k+(1.0-k)*(1-_sm(0.96,1.04,z))                     # すその帯(z<0.96)は動かさない。動かすとスカートに当たり、止めた所で表と裏が入れかわって黒いしみになった
def fmap(p):
    """世界の点 p を写す。前(y<YR)だけ、横へ行くほど弱く"""
    if p.y>=YR: return p.y
    w=1-_sm(0.10,0.16,abs(p.x))
    return YR+(p.y-YR)*(1-(1-kz(p.z))*w*AMT)
def fit2(GMIN=0.006):
    vs=[];fs=[]
    for n in ('ブラウス候補3','候補6 v3 段1 仕上げ直し','スカート候補4'):
        o=bpy.data.objects[n]; b=len(vs); vs+=[o.matrix_world@v.co for v in o.data.vertices]; fs+=[tuple(i+b for i in p.vertices) for p in o.data.polygons]
    T=BVHTree.FromPolygons(vs,fs)
    pk=bpy.data.objects['パーカー候補3']; me=pk.data; MW=pk.matrix_world; MI=MW.inverted(); n=0; mx=0.0; cl=0
    for v in me.vertices:
        p=MW@v.co; y2=fmap(p)
        if y2-p.y<1e-6: continue
        h=T.ray_cast(Vector((p.x,-0.6,p.z)),Vector((0,1,0)),1.0)
        if h[0] is not None and y2>h[0].y-GMIN:
            y2=max(p.y,h[0].y-GMIN); cl+=1
        mx=max(mx,y2-p.y); n+=1; p.y=y2; v.co=MI@p
    me.update()
    return dict(moved=n,max_mm=round(mx*1000,1),clamped=cl)
def move_bones(prefixes=('himo_','suso_')):
    arm=bpy.data.objects['候補6_骨_106']
    bpy.ops.object.select_all(action='DESELECT'); arm.hide_set(False); arm.select_set(True); bpy.context.view_layer.objects.active=arm
    bpy.ops.object.mode_set(mode='EDIT'); n=0
    for b in arm.data.edit_bones:
        if b.name.startswith(prefixes):
            for pt in (b.head,b.tail):
                w=arm.matrix_world@pt; w.y=fmap(w); l=arm.matrix_world.inverted()@w; pt.y=l.y
            n+=1
    bpy.ops.object.mode_set(mode='OBJECT'); return n

# ---- 修正18番: fit2 の「体に当たる点だけ止める」をやめる。止めた点だけ残って表と裏が入れかわり、ジッパーに黒いしみが出た。
#  fit3 は、元の形（寄せる前）から計算し直す。5mm のます目ごとに「体に当たらない割合」を求め、
#  ます目の中の点は全部同じ割合で引く（前後の順番が入れかわらない）。割合はとなりのます目とならす。
def fit3(orig,GMIN=0.006,CELL=0.005):
    """orig: 寄せる前のパーカーの点（物の中の座標, 頂点順は今と同じ）"""
    vs=[];fs=[]
    for n in ('ブラウス候補3','候補6 v3 段1 仕上げ直し','スカート候補4'):
        o=bpy.data.objects[n]; b=len(vs); vs+=[o.matrix_world@v.co for v in o.data.vertices]; fs+=[tuple(i+b for i in p.vertices) for p in o.data.polygons]
    T=BVHTree.FromPolygons(vs,fs)
    pk=bpy.data.objects['パーカー候補3']; me=pk.data; MW=pk.matrix_world; MI=MW.inverted()
    P=[MW@Vector(c) for c in orig]
    S={}      # ます目 -> 一番大きい(=弱い)割合
    info=[]
    for i,p in enumerate(P):
        if p.y>=YR: info.append(None); continue
        w=1-_sm(0.10,0.16,abs(p.x)); s=1-(1-kz(p.z))*w*AMT
        if s>=0.9999: info.append(None); continue
        key=(int(math.floor(p.x/CELL)),int(math.floor(p.z/CELL)))
        h=T.ray_cast(Vector((p.x,-0.6,p.z)),Vector((0,1,0)),1.0)
        need=s
        if h[0] is not None:
            lim=h[0].y-GMIN                       # これより奥へは行かせない
            if p.y>=lim: need=1.0                  # もともと近い点は動かさない
            else: need=max(s,(lim-YR)/(p.y-YR))
        need=min(1.0,need)
        S[key]=max(S.get(key,0.0),need); info.append((key,s))
    # となりのます目とならす（大きい方へ寄せてから平均）
    S2={}
    for (a,b),v in S.items():
        nb=[S.get((a+da,b+db),v) for da in (-1,0,1) for db in (-1,0,1)]
        S2[(a,b)]=max(v,sum(nb)/len(nb))
    n=0; mx=0.0
    for i,v in enumerate(me.vertices):
        if info[i] is None: v.co=Vector(orig[i]); continue
        key,s=info[i]; se=max(s,S2[key]); p=P[i].copy(); y2=YR+(p.y-YR)*se
        mx=max(mx,y2-p.y); n+=1; p.y=y2; v.co=MI@p
    me.update()
    return dict(moved=n,max_mm=round(mx*1000,1),cells=len(S),limited=sum(1 for k,v in S2.items() if v>0.75))

# ---- 修正19番: 骨を「寄せる前の位置」から写し直す（AMT を変えた時に使う）。orig_bones: {名前: (head, tail)} 骨の物の中の座標
def move_bones_from(orig_bones):
    arm=bpy.data.objects['候補6_骨_106']
    bpy.ops.object.select_all(action='DESELECT'); arm.hide_set(False); arm.select_set(True); bpy.context.view_layer.objects.active=arm
    bpy.ops.object.mode_set(mode='EDIT'); n=0; MW=arm.matrix_world; MI=MW.inverted()
    for b in arm.data.edit_bones:
        if b.name in orig_bones:
            for pt,o in ((b.head,orig_bones[b.name][0]),(b.tail,orig_bones[b.name][1])):
                w=MW@Vector(o); w.y=fmap(w); l=MI@w; pt.x,pt.y,pt.z=l.x,l.y,l.z
            n+=1
    bpy.ops.object.mode_set(mode='OBJECT'); return n

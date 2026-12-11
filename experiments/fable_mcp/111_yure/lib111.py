# 依頼111: 体の動き(自前の骨計算) + ゆれ骨の計算(VRMのスプリングボーンと同じ式) → キーフレームへ焼く
import bpy, math
from mathutils import Vector, Matrix, Quaternion
ARM='候補6_骨_106'
arm=bpy.data.objects[ARM]
SPRING_PREFIX=('skirt_','hair_','ahoge_','himo_','hood_','suso_')
def is_spring(n): return n.startswith(SPRING_PREFIX)
BONES=[b for b in arm.data.bones]          # 親が先に並ぶ
REST={b.name:b.matrix_local.copy() for b in BONES}
LOCAL={b.name:(REST[b.parent.name].inverted()@REST[b.name] if b.parent else REST[b.name].copy()) for b in BONES}
def sm(a,b,x):
    t=min(1,max(0,(x-a)/(b-a))); return t*t*(3-2*t)
def bump(x,a,b,c,d):   # a→bで上がり c→dで下がる
    return sm(a,b,x)*(1-sm(c,d,x))
class Pose:
    def __init__(s): s.R={}; s.loc=Vector((0,0,0))
    def rot(s,bone,axis,deg):
        R=Matrix.Rotation(math.radians(deg),3,axis); s.R[bone]=R@s.R.get(bone,Matrix.Identity(3))
    def quat(s,bone):
        Br=REST[bone].to_3x3(); return (Br.inverted()@s.R[bone]@Br).to_quaternion()
def fk(pose):
    M={}
    for b in BONES:
        n=b.name
        if is_spring(n): continue
        m=(M[b.parent.name]@LOCAL[n]) if b.parent else LOCAL[n].copy()
        if n=='hips' and pose.loc.length>0:
            m=m@Matrix.Translation(REST[n].to_3x3().inverted()@pose.loc)
        if n in pose.R: m=m@pose.quat(n).to_matrix().to_4x4()
        M[n]=m
    return M
# ---- 当たり判定（骨の中の座標で持つ） name:(bone, a_world_rest, b_world_rest, radius)
COLL={}
def add_coll(name,bone,a,b,r):
    Bi=REST[bone].inverted(); COLL[name]=(bone,Bi@Vector(a),Bi@Vector(b),r)
class Chain:
    def __init__(s,names,stiff,grav,drag,hit,colls):
        s.names=names; s.stiff=stiff; s.grav=grav; s.drag=drag; s.hit=hit; s.colls=colls
        s.cur=None; s.prev=None
    def step(s,M,dt,out):
        P=M[arm.data.bones[s.names[0]].parent.name]
        if s.cur is None:
            s.cur=[]; Q=P
            for n in s.names:
                B=Q@LOCAL[n]; s.cur.append(B@Vector((0,arm.data.bones[n].length,0))); Q=B
            s.prev=[v.copy() for v in s.cur]
        cols=[]
        for c in s.colls:
            bn,a,b,r=COLL[c]; cols.append((M[bn]@a,M[bn]@b,r))
        Q=P
        for i,n in enumerate(s.names):
            B=Q@LOCAL[n]; L=arm.data.bones[n].length; head=B.translation
            restdir=(B.to_3x3()@Vector((0,1,0))).normalized()
            cur,prev=s.cur[i],s.prev[i]
            nxt=cur+(cur-prev)*(1-s.drag)+restdir*s.stiff*dt+Vector((0,0,-1))*s.grav*dt
            nxt=head+(nxt-head).normalized()*L
            for a,b,r in cols:
                ab=b-a; t=0 if ab.length<1e-6 else min(1,max(0,(nxt-a).dot(ab)/ab.length_squared))
                c=a+ab*t; d=nxt-c; rr=r+s.hit
                if d.length<rr:
                    nxt=c+d.normalized()*rr; nxt=head+(nxt-head).normalized()*L
            s.prev[i]=cur; s.cur[i]=nxt
            loc=(B.inverted()@nxt).normalized()
            q=Vector((0,1,0)).rotation_difference(loc)
            out[n]=q; Q=B@q.to_matrix().to_4x4()
def driven_keys():
    d=set()
    for k in bpy.data.shape_keys:
        if k.animation_data:
            for f in k.animation_data.drivers: d.add((k.name,f.data_path))
    return d
def face_targets(names):
    dk=driven_keys(); T={n:[] for n in names}
    for k in bpy.data.shape_keys:
        for n in names:
            kb=k.key_blocks.get(n)
            if kb and (k.name,'key_blocks["%s"].value'%n) not in dk: T[n].append(kb)
    return T
def clear_anim():
    if arm.animation_data: arm.animation_data_clear()
    for k in bpy.data.shape_keys:
        if k.animation_data and k.animation_data.action: k.animation_data.action=None
def bake(motion,chains,f0,f1,fps=30,sub=2,face_names=(),log=None):
    T=face_targets(face_names)
    for pb in arm.pose.bones: pb.rotation_mode='QUATERNION'
    # 助走: 最初の姿で落ちつかせる
    p,_=motion(0.0); M=fk(p); out={}
    for _ in range(90):
        for c in chains: c.step(M,1/fps/sub,out)
    for f in range(f0,f1+1):
        t=(f-f0)/fps
        for k in range(sub):
            p,face=motion(t-(sub-1-k)/fps/sub); M=fk(p); out={}
            for c in chains: c.step(M,1/fps/sub,out)
        for b in BONES:
            n=b.name; pb=arm.pose.bones[n]
            if n in out: pb.rotation_quaternion=out[n]
            elif n in p.R: pb.rotation_quaternion=p.quat(n)
            elif not is_spring(n): pb.rotation_quaternion=Quaternion()
            else: continue
            pb.keyframe_insert('rotation_quaternion',frame=f)
        hp=arm.pose.bones['hips']; hp.location=REST['hips'].to_3x3().inverted()@p.loc; hp.keyframe_insert('location',frame=f)
        for n,kbs in T.items():
            v=face.get(n,0.0)
            for kb in kbs: kb.value=v; kb.keyframe_insert('value',frame=f)
    return f1-f0+1

# 修正20番: パーカーの前あき（左右の前の布）に、ゆれ用の骨を足す。
#  オーナー「空いてて、物理演算とキャラのボリュームがしっかり入ってたら良かったな」
#  - 前の布は今まで胸・背骨の骨に固定で、動いてもゆれなかった（ゆれるのは すそ と ひも だけ）。
#  - すその骨の列 01・02・03（左）と 23・22・21（右）の真上に、2本ずつ骨を足す（mae_XX_1, mae_XX_2）。
#    mae_XX_1 は upperChest の子、すその骨 suso_XX_1 を mae_XX_2 の子へつなぎ直す。1本のゆれの列になる。
#  - 重み: 前の布（y<-0.02・|x|<0.14・高さ1.225より下）の、hips/spine/chest/upperChest の分だけを mae へ移す。
#    えり・肩・わきは元のまま（高さと横でなめらかに0へ）。
import bpy,numpy as np,math
from mathutils import Vector
COLS={1:0.038,2:0.073,3:0.103,23:-0.038,22:-0.073,21:-0.103}
Z1,Z2,Z3=1.20,1.10,0.995
def _sm(a,b,x):
    t=min(1,max(0,(x-a)/(b-a))); return t*t*(3-2*t)
def _objs():
    return bpy.data.objects['候補6_骨_106'],bpy.data.objects['パーカー候補3']
def make_bones():
    arm,pk=_objs(); MW=arm.matrix_world; MI=MW.inverted()
    P=np.array([pk.matrix_world@v.co for v in pk.data.vertices]); F=P[P[:,1]<-0.02]
    def ysurf(x,z):
        d=np.hypot(F[:,0]-x,F[:,2]-z); m=d<0.015
        if m.sum()<3: m=d<0.03
        return float(np.median(F[m,1]))
    bpy.ops.object.select_all(action='DESELECT'); arm.hide_set(False); arm.select_set(True); bpy.context.view_layer.objects.active=arm
    bpy.ops.object.mode_set(mode='EDIT'); eb=arm.data.edit_bones; out={}
    for k,x in COLS.items():
        n1,n2,ns='mae_%02d_1'%k,'mae_%02d_2'%k,'suso_%02d_1'%k
        if n1 in eb: continue
        p1=Vector((x,ysurf(x,Z1),Z1)); p2=Vector((x,ysurf(x,Z2),Z2)); p3=MW@eb[ns].head
        b1=eb.new(n1); b1.head=MI@p1; b1.tail=MI@p2; b1.parent=eb['upperChest']; b1.use_connect=False
        b2=eb.new(n2); b2.head=MI@p2; b2.tail=MI@p3; b2.parent=b1; b2.use_connect=True
        eb[ns].parent=b2; eb[ns].use_connect=False
        out[k]=[tuple(round(v,3) for v in p) for p in (p1,p2,p3)]
    bpy.ops.object.mode_set(mode='OBJECT'); return out
def weights():
    arm,pk=_objs(); me=pk.data; vg=pk.vertex_groups
    for k in COLS:
        for n in ('mae_%02d_1'%k,'mae_%02d_2'%k):
            if n not in vg: vg.new(name=n)
    idx={g.name:g.index for g in vg}; nm={g.index:g.name for g in vg}
    SRC=[idx[n] for n in ('hips','spine','chest','upperChest')]
    L=[(0.038,1),(0.073,2),(0.103,3)]; R=[(0.038,23),(0.073,22),(0.103,21)]
    n=0; MWp=pk.matrix_world
    for v in me.vertices:
        p=MWp@v.co
        # まん中の すその骨(00) の分は、となりの列へ（00 は hips のままなので、前の布がそこだけ固くなるのを防ぐ）
        g0=idx.get('suso_00_1')
        for g in v.groups:
            if g.group==g0 and g.weight>0:
                w=g.weight; vg[g0].remove([v.index]); vg['suso_01_1' if p.x>=0 else 'suso_23_1'].add([v.index],w,'ADD'); break
        f=(1-_sm(1.14,1.225,p.z))*(1-_sm(0.105,0.14,abs(p.x)))*(1-_sm(-0.05,-0.02,p.y))
        if f<1e-4: continue
        take=0.0
        for g in v.groups:
            if g.group in SRC and g.weight>0:
                t=g.weight*f; take+=t; g.weight-=t
        if take<1e-6: continue
        cols=L if p.x>=0 else R; ax=abs(p.x)
        if ax<=cols[0][0]: cw=[(cols[0][1],1.0)]
        elif ax>=cols[2][0]: cw=[(cols[2][1],1.0)]
        else:
            i=0 if ax<cols[1][0] else 1; t=(ax-cols[i][0])/(cols[i+1][0]-cols[i][0]); cw=[(cols[i][1],1-t),(cols[i+1][1],t)]
        a=_sm(1.07,1.13,p.z)          # 上=1本目、下=2本目
        for k,w in cw:
            if a*w>1e-5: vg['mae_%02d_1'%k].add([v.index],take*w*a,'ADD')
            if (1-a)*w>1e-5: vg['mae_%02d_2'%k].add([v.index],take*w*(1-a),'ADD')
        n+=1
    me.update(); return n
def springs(stiff=1.2,grav=0.15,drag=0.45,hit=0.015,add_mune=False):
    arm,pk=_objs(); sb=arm.data.vrm_addon_extension.spring_bone1; A=arm.name; done=[]
    for si,s in enumerate(sb.springs):
        if not len(s.joints): continue
        bn=s.joints[0].node.bone_name
        if not bn.startswith('suso_'): continue
        k=int(bn.split('_')[1])
        if k not in COLS: continue
        for pos,n in enumerate(('mae_%02d_1'%k,'mae_%02d_2'%k)):
            bpy.ops.vrm.add_spring_bone1_spring_joint(armature_object_name=A,spring_index=si); j=s.joints[-1]
            j.node.bone_name=n; j.stiffness=stiff; j.gravity_power=grav; j.drag_force=drag; j.hit_radius=hit
            s.joints.move(len(s.joints)-1,pos)
        if add_mune:
            g=next(g for g in sb.collider_groups if g.vrm_name=='mune')
            bpy.ops.vrm.add_spring_bone1_spring_collider_group(armature_object_name=A,spring_index=si)
            s.collider_groups[-1].collider_group_uuid=g.uuid; s.collider_groups[-1].name=g.name
        done.append((s.vrm_name,[j.node.bone_name for j in s.joints]))
    return done

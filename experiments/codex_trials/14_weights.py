import bpy, bmesh, json, math, re
import numpy as np
from pathlib import Path
from mathutils import Vector
from mathutils.kdtree import KDTree

out=Path('out/14_重みの作り直し').resolve()
source=Path('out/13_骨入れ')
body_name='旧H1・F06 ＋ B-A_2'
bpy.ops.wm.open_mainfile(filepath=str(next(source.glob('*A原本.blend')).resolve()))
body=bpy.data.objects[body_name]
rig=bpy.data.objects['人型骨']
bones=[b for b in rig.data.bones if b.use_deform]
names=[b.name for b in bones]

def coordinates(mesh):
    return np.array([v.co[:] for v in mesh.vertices])

def weights(obj):
    indices={g.index:names.index(g.name) for g in obj.vertex_groups if g.name in names}
    result=np.zeros((len(obj.data.vertices),len(names)))
    for v in obj.data.vertices:
        for g in v.groups:
            if g.group in indices:
                result[v.index,indices[g.group]]=g.weight
    return result

p=coordinates(body.data)
world=np.array([body.matrix_world@v.co for v in body.data.vertices])
x,y,z=world.T
original=weights(body)
mesh=body.data.copy()
proxy=bpy.data.objects.new('骨熱計算用',mesh)
bpy.context.collection.objects.link(proxy)
proxy.matrix_world=body.matrix_world.copy()
proxy.shape_key_clear()
bm=bmesh.new()
bm.from_mesh(mesh)
before=len(bm.verts)
bmesh.ops.remove_doubles(bm,verts=list(bm.verts),dist=0.00001)
boundary=sum(e.is_boundary for e in bm.edges)
welded=before-len(bm.verts)
bm.to_mesh(mesh)
bm.free()
bpy.ops.object.select_all(action='DESELECT')
rig.hide_set(False)
proxy.select_set(True)
rig.select_set(True)
bpy.context.view_layer.objects.active=rig
bpy.ops.object.parent_set(type='ARMATURE_AUTO')
heat=weights(proxy)
if not np.any(heat.sum(1)):
    raise RuntimeError(f'Bone heat failed. Welded {welded}, boundary {boundary}')
tree=KDTree(len(mesh.vertices))
for v in mesh.vertices: tree.insert(v.co,v.index)
tree.balance()
idx=np.array([tree.find(v.co)[1] for v in body.data.vertices])
w=heat[idx]
missing=w.sum(1)==0
w[missing]=original[missing]
bpy.data.objects.remove(proxy,do_unlink=True)

def smooth(value):
    value=np.clip(value,0,1)
    return value*value*(3-2*value)

arm=[i for i,n in enumerate(names) if re.match(r'(shoulder|upper_arm|lower_arm|hand|thumb_|index_|middle_|ring_|little_)',n)]
inner=(abs(x)<.105)&(z>1.15)&(z<1.343)
shoulder=smooth((abs(x)-.105)/.042)
upper=(z>1.15)&(z<1.403)
w[np.ix_(upper,arm)]*=shoulder[upper,None]
w[inner]=0
f=smooth((z[inner]-1.20)/.115)
w[inner,names.index('chest')]=1-f
w[inner,names.index('upperChest')]=f
families=('thumb','index','middle','ring','little')
for side,sign in [('L',1),('R',-1)]:
    cols=[i for i,n in enumerate(names) if n.endswith('.'+side) and n.split('_')[0] in families]
    points=np.flatnonzero((x*sign>.40)&(z<1.23)&(z>1.02))
    dist=[]
    for i in cols:
        b=bones[i]
        a=np.array(b.head_local)
        d=np.array(b.tail_local)-a
        rel=world[points]-a
        dist.append(np.linalg.norm(rel-np.clip(rel@d/(d@d),0,1)[:,None]*d,axis=1))
    dist=np.array(dist).T
    for family in families:
        other=np.array([not names[i].startswith(family+'_') for i in cols])
        target=points[other[dist.argmin(1)]==False]
        w[np.ix_(target,np.array(cols)[other])]=0
# Smooth leg weights across existing edges near the hip and knee.
edges=np.array([e.vertices[:] for e in body.data.edges])
a,b=np.concatenate([edges,edges[:,::-1]]).T
count=np.bincount(a,minlength=len(w))
joint=((abs(z-.515)<.075)|(abs(z-.864)<.085))
for _ in range(3):
    avg=np.zeros_like(w)
    np.add.at(avg,a,w[b])
    active=joint&(count>0)
    w[active]=.6*w[active]+.4*avg[active]/count[active,None]
keep=z>=1.403
w[keep]=original[keep]
empty=w.sum(1)<=1e-12
w[empty]=original[empty]
w/=np.maximum(w.sum(1)[:,None],1e-12)
stats={'溶接頂点':welded,'開いた辺':boundary,'熱未割当の元頂点':int(missing.sum()),'胸頂点':int(inner.sum()),
       '胸の腕ウェイト最大':float(w[np.ix_(inner,arm)].max()),'骨':len(rig.data.bones),
       '胸範囲m':'|X|<0.105, Z=1.15–1.343。肩への移行は |X|=0.105–0.147。',
       '指':'最近傍の指の骨列以外の指ウェイトを除外。骨位置は依頼13由来。',
       '首・顔':'Z>=1.403mの合体メッシュと他の部品のウェイトは依頼13を維持。'}
def apply():
    for g in list(body.vertex_groups):
        if g.name in names: body.vertex_groups.remove(g)
    for i,n in enumerate(names):
        g=body.vertex_groups.new(name=n)
        for j in np.flatnonzero(w[:,i]>1e-9):
            g.add([int(j)],float(w[j,i]),'REPLACE')

def save(tag):
    path=out/f'候補6_v2_骨入り_ア{tag}.blend'
    if path.exists(): raise FileExistsError(path)
    bpy.context.preferences.filepaths.save_version=0
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)

def clavicles():
    for side,sign in [('L',1),('R',-1)]:
        target=rig.pose.bones['shoulder.'+side]
        target.rotation_mode='XYZ'
        axis=target.bone.matrix_local.to_quaternion().inverted()@Vector((0,1,0))
        for i,c in enumerate(axis):
            curve=target.driver_add('rotation_euler',i)
            d=curve.driver
            v=d.variables.new()
            v.name='lift'
            v.type='SINGLE_PROP'
            t=v.targets[0]
            t.id=rig
            arm='upper_arm.'+side
            local_axis=rig.data.bones[arm].matrix_local.to_quaternion().inverted()@Vector((0,1,0))
            component=max(range(3),key=lambda j:abs(local_axis[j]))
            t.data_path=f'pose.bones["{arm}"].rotation_quaternion[{component+1}]'
            d.expression=f'{-sign*c*.32}*asin(min(1,max(0,{-sign/local_axis[component]}*lift)))'
apply()
# Build the T reference from the A mesh using the new weights.
clavicles()
save('')
for side,sign in [('L',1),('R',-1)]:
    shoulder=rig.pose.bones['shoulder.'+side]
    shoulder.driver_remove('rotation_euler')
    shoulder.rotation_euler=(0,0,0)
    for n in ('upper_arm','lower_arm'):
        bone=rig.pose.bones[n+'.'+side]
        bpy.context.view_layer.update()
        q=(bone.tail-bone.head).normalized().rotation_difference(Vector((sign,0,0)))
        local=bone.matrix.to_quaternion()
        bone.rotation_quaternion=local.inverted()@q@local
bpy.context.view_layer.update()
delta=coordinates(body.evaluated_get(bpy.context.evaluated_depsgraph_get()).data)-p
if body.data.shape_keys:
    for k in body.data.shape_keys.key_blocks:
        values=np.array([v.co[:] for v in k.data])
        k.data.foreach_set('co',(values+delta).ravel())
body.data.vertices.foreach_set('co',(p+delta).ravel())
bpy.context.view_layer.objects.active=rig
bpy.ops.object.mode_set(mode='POSE')
bpy.ops.pose.armature_apply(selected=False)
bpy.ops.object.mode_set(mode='OBJECT')
clavicles()
save('_T')
with (out/'重みの点検.json').open('x') as f: json.dump(stats,f,ensure_ascii=False,indent=2)

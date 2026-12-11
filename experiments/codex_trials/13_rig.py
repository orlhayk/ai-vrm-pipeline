import bpy, numpy as np, json, sys
from pathlib import Path
from mathutils import Vector
from mathutils.kdtree import KDTree

out=Path(sys.argv[-1]).resolve()
scene=bpy.context.scene
obj=bpy.data.objects['旧H1・F06 ＋ B-A_2']
mesh=obj.data
points=np.array([obj.matrix_world@v.co for v in mesh.vertices])
x,y,z=points.T
band=[p for p in mesh.polygons if p.material_index==3]
uv=mesh.uv_layers.active.data
rim=[i for p in mesh.polygons if p.material_index==1 for i in p.loop_indices
     if 1.435<z[mesh.loops[i].vertex_index]<1.461]
def flattened(i):
    a,b,_=points[mesh.loops[i].vertex_index]
    return (a,b,0)
tree=KDTree(len(rim))
for i in rim: tree.insert(flattened(i),i)
tree.balance()
for p in band:
    p.material_index=1
    for i in p.loop_indices:
        _,j,_=tree.find(flattened(i))
        uv[i].uv=uv[j].uv
data=bpy.data.armatures.new('人型骨')
rig=bpy.data.objects.new('人型骨',data)
scene.collection.objects.link(rig)
rig.show_in_front=True
bpy.context.view_layer.objects.active=rig
rig.select_set(True)
bpy.ops.object.mode_set(mode='EDIT')
old={}
for line in (out/'調査.log').read_text().splitlines():
    if ' (' in line and line.endswith(')'):
        name,xyz=line.rsplit(' (',1)
        try: old[name]=[float(i) for i in xyz[:-1].split(',')]
        except ValueError: pass
spec={}
def add(name,a,b,parent=None,deform=True):
    bone=data.edit_bones.new(name)
    bone.head=a
    bone.tail=b
    if parent: bone.parent=data.edit_bones[parent]
    bone.use_deform=deform
    spec[name]=(list(a),list(b),deform)
    return Vector(a)
def center(axis,value,mask,window=.014):
    samples=points[(abs(points[:,axis]-value)<window)&mask]
    midpoint=(samples.min(0)+samples.max(0))/2
    midpoint[axis]=value
    return Vector(midpoint)
core=abs(x)<.065
heights=[.88,1.015,1.15,1.28,1.438,1.4573,1.704]
mid=[center(2,h,core,.009) for h in heights]
main=['hips','spine','chest','upperChest','neck','head']
for i,name in enumerate(main): add(name,mid[i],mid[i+1],main[i-1] if i else None)
add('jaw',(0,-.018,1.495),(0,-.065,1.472),'head',False)
for side,sign in [('L',1),('R',-1)]:
    suffix='.'+side
    def limb(name,a,b,parent,deform=True):
        return add(name+suffix,a,b,parent if parent in main else parent+suffix,deform)
    arm=(x*sign>.11)&(z>.97)&(z<1.423)
    shoulder=center(0,sign*.153,arm&(z>1.28))
    elbow=center(0,sign*.315,arm)
    wrist=center(0,sign*.416,arm&(z>1.105),.01)
    palm=center(0,sign*.464,arm&(z>1.072),.013)
    clavicle=Vector((sign*.045,mid[3].y,1.372))
    limb('shoulder',clavicle,shoulder,'upperChest')
    limb('upper_arm',shoulder,elbow,'shoulder')
    limb('lower_arm',elbow,wrist,'upper_arm')
    limb('hand',wrist,palm,'lower_arm')
    forward=Vector((0,-1,0))
    length=(palm-wrist).normalized()
    normal=length.cross(forward)*sign
    for finger in ('thumb','index','middle','ring','little'):
        names=[finger+'_'+joint for joint in ('proximal','intermediate','distal')]
        base=Vector(old['hand'+suffix])
        def map_finger(name):
            d=Vector(old[name+suffix])-base
            return wrist + length*(d.x*sign*1.04) - forward*(d.y*.64) + normal*(d.z*.7)
        joints=[map_finger(name) for name in names]
        joints.append(joints[-1]+(joints[-1]-joints[-2])*.52)
        for i,name in enumerate(names): limb(name,joints[i],joints[i+1],names[i-1] if i else 'hand')
    leg=x*sign>.025
    hip=center(2,.864,leg&(abs(x)<.16))
    knee=center(2,.515,leg)
    ankle=center(2,.083,leg)
    toes=center(1,-.113,leg&(z<.055),.02)
    limb('upper_leg',hip,knee,'hips')
    limb('lower_leg',knee,ankle,'upper_leg')
    limb('foot',ankle,toes,'lower_leg')
    limb('toes',toes,toes+Vector((0,-.037,0)),'foot')
    eye=bpy.data.objects['F03 眼球 '+str(0 if side=='L' else 1)]
    e=sum((eye.matrix_world@v.co for v in eye.data.vertices),Vector())/len(eye.data.vertices)
    if e.x*sign<0: e.x=-e.x
    limb('eye',e,e+forward*.022,'head',False)
bpy.ops.object.mode_set(mode='OBJECT')
# Blend each body's four closest bone segments, with explicit neck and joint masks.
names=[n for n,(_,_,deform) in spec.items() if deform]
dist=[]
for name in names:
    a,b,_=spec[name]
    delta=np.array(b)-a
    relative=points-a
    projection=np.clip(relative@delta/(delta@delta),.10,.90)
    d=np.linalg.norm(relative-projection[:,None]*delta,axis=1)
    if name.endswith(('.L','.R')):
        d+=np.maximum(0,-x*(1 if name.endswith('.L') else -1))*2
    dist.append(d)
dist=np.array(dist).T
closest=np.argsort(dist,axis=1)[:,:4]
weights=np.zeros_like(dist)
np.put_along_axis(weights,closest,(.008+np.take_along_axis(dist,closest,axis=1))**-4,axis=1)
weights/=weights.sum(1)[:,None]
def smooth(v):
    v=np.clip(v,0,1)
    return v*v*(3-2*v)
neck=smooth((z-1.407)/.031)*smooth((.085-abs(x))/.035)
head=smooth((z-1.441)/.0163)
weights*=(1-neck[:,None])
weights[:,names.index('neck')]+=neck
weights*=(1-head[:,None])
weights[:,names.index('head')]+=head
for o in scene.objects:
    if o.type!='MESH' or o.hide_render: continue
    for g in list(o.vertex_groups):
        if g.name in names: o.vertex_groups.remove(g)
    mod=o.modifiers.new('依頼13 変形','ARMATURE')
    mod.object=rig
    mod.use_deform_preserve_volume=True
    if o!=obj:
        o.vertex_groups.new(name='head').add(list(range(len(o.data.vertices))),1,'REPLACE')
        continue
    for i,name in enumerate(names):
        group=o.vertex_groups.new(name=name)
        for j in np.flatnonzero(weights[:,i]>1e-8):
            group.add([int(j)],float(weights[j,i]),'REPLACE')
bpy.context.preferences.filepaths.save_version=0
def save(name):
    path=out/name
    if path.exists(): raise FileExistsError(path)
    bpy.ops.wm.save_as_mainfile(filepath=str(path),compress=True)
save('候補6_v2_骨入り_A原本.blend')
angle={}
for side,sign in [('L',1),('R',-1)]:
    for name in ('upper_arm','lower_arm'):
        b=rig.pose.bones[name+'.'+side]
        bpy.context.view_layer.update()
        direction=(b.tail-b.head).normalized()
        angle[b.name]=float(np.degrees(direction.angle(Vector((sign,0,0)))))
        q=direction.rotation_difference(Vector((sign,0,0)))
        local=b.matrix.to_quaternion()
        b.rotation_quaternion=local.inverted()@q@local
bpy.context.view_layer.update()
posed=obj.evaluated_get(bpy.context.evaluated_depsgraph_get()).data
base=np.array([v.co[:] for v in mesh.vertices])
shift=np.array([v.co[:] for v in posed.vertices])-base
if mesh.shape_keys:
    for k in mesh.shape_keys.key_blocks:
        values=np.array([v.co[:] for v in k.data])
        k.data.foreach_set('co',(values+shift).ravel())
mesh.vertices.foreach_set('co',(base+shift).ravel())
bpy.context.view_layer.objects.active=rig
bpy.ops.object.mode_set(mode='POSE')
bpy.ops.pose.armature_apply(selected=False)
bpy.ops.object.mode_set(mode='OBJECT')
bpy.context.view_layer.update()
save('候補6_v2_骨入り_T.blend')
result={'首の材質置換面':len(band),'UV方式':'上下境界の既存肌UVから水平断面で最近傍','骨数':len(data.bones),
        '補正角度度':angle,'A骨位置m':{n:a for n,(a,b,d) in spec.items()},
        'T骨位置m':{b.name:list(b.head_local) for b in data.bones},
        '旧93頭頂比較基準m':1.7899,
        '高さ比差ポイント':{n:100*(a[2]/z.max()-old[n][2]/1.7899) for n,(a,b,d) in spec.items() if n in old},
        '調整':'首の高さブレンド、左右混入抑制、距離ウェイト、体積保持。肩追従は検証スクリプトで付与。指は93版の手を実測の手首と掌へ配置した近似。'}
(out/'計測.json').open('x').write(json.dumps(result,ensure_ascii=False,indent=2,default=float))

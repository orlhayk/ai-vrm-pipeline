# 依頼116 段3: ゆれ骨と当たり判定を VRM のスプリングボーンの設定へ移す。数値は 111_yure/05_motion_v2.py と同じ。
import bpy
from mathutils import Vector
exec(open('./work/mcp_workspace/111_yure/05_motion_v2.py').read())   # arm, REST, COLL, make_chains, PARAM
def add_end_bones(chains):
    bpy.ops.object.select_all(action='DESELECT'); arm.hide_set(False); arm.select_set(True); bpy.context.view_layer.objects.active=arm
    bpy.ops.object.mode_set(mode='EDIT'); eb=arm.data.edit_bones; n=0
    for c in chains:
        last=eb[c.names[-1]]; nm=c.names[-1]+'_end'
        if nm in eb: continue
        b=eb.new(nm); d=(last.tail-last.head).normalized(); b.head=last.tail.copy(); b.tail=last.tail+d*0.02
        b.roll=last.roll; b.parent=last; b.use_connect=False; b.use_deform=False; n+=1
    bpy.ops.object.mode_set(mode='OBJECT'); return n
def clear_spring():
    sb=arm.data.vrm_addon_extension.spring_bone1
    for c in list(sb.colliders):
        if c.bpy_object:
            for ch in list(c.bpy_object.children): bpy.data.objects.remove(ch)
            bpy.data.objects.remove(c.bpy_object)
    sb.colliders.clear(); sb.collider_groups.clear(); sb.springs.clear()
def build_spring(chains):
    sb=arm.data.vrm_addon_extension.spring_bone1; A=arm.name
    pp=arm.data.pose_position; arm.data.pose_position='REST'; bpy.context.view_layer.update()
    used=[]
    for c in chains:
        for k in c.colls:
            if k not in used: used.append(k)
    gi={}
    for k in used:
        bone,a,b,r=COLL[k]; aw=arm.matrix_world@(REST[bone]@a); bw=arm.matrix_world@(REST[bone]@b)
        bpy.ops.vrm.add_spring_bone1_collider(armature_object_name=A); col=sb.colliders[-1]
        col.node.bone_name=bone
        cap=(aw-bw).length>1e-5
        col.shape_type='Capsule' if cap else 'Sphere'
        bpy.context.view_layer.update()
        o=col.bpy_object; o.name='当たり_'+k
        mw=o.matrix_world.copy(); mw.translation=aw; o.matrix_world=mw
        if cap:
            col.shape.capsule.radius=r; t=o.children[0]; bpy.context.view_layer.update()
            mt=t.matrix_world.copy(); mt.translation=bw; t.matrix_world=mt
        else: col.shape.sphere.radius=r
        bpy.ops.vrm.add_spring_bone1_collider_group(armature_object_name=A); g=sb.collider_groups[-1]; g.vrm_name=k
        gidx=len(sb.collider_groups)-1; gi[k]=gidx
        bpy.ops.vrm.add_spring_bone1_collider_group_collider(armature_object_name=A,collider_group_index=gidx)
        g.colliders[-1].collider_uuid=col.uuid; g.colliders[-1].name=o.name
    for c in chains:
        bpy.ops.vrm.add_spring_bone1_spring(armature_object_name=A); s=sb.springs[-1]; si=len(sb.springs)-1
        s.vrm_name=c.names[0].rsplit('_',1)[0]
        for nm in c.names+[c.names[-1]+'_end']:
            bpy.ops.vrm.add_spring_bone1_spring_joint(armature_object_name=A,spring_index=si); j=s.joints[-1]
            j.node.bone_name=nm; j.stiffness=c.stiff; j.gravity_power=c.grav; j.drag_force=c.drag; j.hit_radius=c.hit
        for k in c.colls:
            bpy.ops.vrm.add_spring_bone1_spring_collider_group(armature_object_name=A,spring_index=si)
            s.collider_groups[-1].collider_group_uuid=sb.collider_groups[gi[k]].uuid; s.collider_groups[-1].name=sb.collider_groups[gi[k]].name
    arm.data.pose_position=pp
    return len(sb.colliders),len(sb.collider_groups),len(sb.springs)

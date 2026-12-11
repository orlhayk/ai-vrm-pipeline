"""Local mesh edits and repeatable inspection renders for brief 44."""
import importlib
import json
import math
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree

import os
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
ref = importlib.import_module("33_render")
root = ref.root
out = root / "out/44_口角と髪の段と奥の板"
out = Path(os.environ.get("BRIEF44_OUTPUT",str(out)))
scene = bpy.context.scene
body = next(o for o in scene.objects if o.type == "MESH")

def append(path, name=None):
    with bpy.data.libraries.load(str(path)) as (src, dst):
        dst.objects = [name] if name else src.objects
    obj = next(o for o in dst.objects if o and o.type == "MESH")
    scene.collection.objects.link(obj)
    obj.hide_set(False)
    return obj

def points(obj):
    return np.array([obj.matrix_world @ v.co for v in obj.data.vertices])

def assign(obj, coordinates):
    inv = obj.matrix_world.inverted()
    for v, p in zip(obj.data.vertices, coordinates):
        v.co = inv @ Vector(p)
    obj.data.update()

p43 = next(root.glob("out/43*"))
before = append(next(root.glob("out/37*/*.blend")))
wig = append(next(root.glob("out/42*/*版.blend")), "C候補1 髪")
wig43 = append(p43/"候補6_v3_素体と髪_顔ア_髪C1.blend", "C候補1 髪")
a, old = points(body), points(before)
faces = [tuple(f.vertices) for f in body.data.polygons]
assert faces == [tuple(f.vertices) for f in before.data.polygons]
adj = [[] for _ in a]
for e in body.data.edges:
    i,j = e.vertices
    adj[i].append(j)
    adj[j].append(i)

def smooth(t):
    t = np.clip(t, 0, 1)
    return t*t*(3-2*t)

def reflect(p):
    return p * [-1,1,1]

def halves(p):
    return [BVHTree.FromPolygons(p, [f for f in faces if all(s*p[i,0]>=-.001 and p[i,2]>1.32 for i in f)]) for s in (-1,1)]

def mouth(p):
    trees = halves(p)
    mask = (abs(p[:,0])<.037)&(p[:,1]<-.025)&(p[:,2]>1.357)&(p[:,2]<1.392)
    errs = [trees[int(q[0]<0)].find_nearest(reflect(q))[3]*1000 for q in p[mask]]
    return [len(errs),round(float(np.median(errs)),3),round(max(errs),3)]

# Filter the change introduced by the symmetry pass, preserving the original
# surface curvature and fading to zero at the boundary of the corner region.
delta = a-old
corner = np.linalg.norm(np.column_stack((abs(a[:,0])-.0185,a[:,2]-1.3722)),axis=1)
weight = smooth((.008-corner)/.004)*(a[:,1]<-.045)
jump = np.zeros_like(a)
for i in np.flatnonzero(weight):
    jump[i] = delta[adj[i]].mean(axis=0)-delta[i]
field = BVHTree.FromPolygons(a, faces)
repair = np.zeros_like(a)
for i in np.flatnonzero(weight):
    _,_,idx,d = field.find_nearest(reflect(a[i]))
    peer = min(faces[idx],key=lambda j: np.linalg.norm(a[j]-reflect(a[i])))
    repair[i] = .65*weight[i]*(jump[i]+reflect(jump[peer]))/2
# Prefer a smaller symmetric correction when a larger step increases the
# worst reflected surface distance substantially.
base_error=mouth(a)[2]
factor=next((t for t in (1.,.5,.25,.125) if mouth(a+t*repair)[2]<=base_error+.25),.0625)
repair *= factor
now = a+repair
assign(body,now)

def normals(p):
    tri=np.array([f[:3] for f in faces])
    return np.cross(p[tri[:,1]]-p[tri[:,0]],p[tri[:,2]]-p[tri[:,0]])

local_faces = np.array([any(weight[i]>0 for i in f) for f in faces])
n0=normals(old)
data = {
    "口_標本数_中央値mm_最大mm": [mouth(p) for p in (old,a,now)],
    "口角_変更頂点":int(np.count_nonzero(np.linalg.norm(repair,axis=1)>0)),
    "口角_最大移動mm":float(np.linalg.norm(repair,axis=1).max()*1000),
    "口角_元面と法線90度超_アと今":[int(((normals(p)*n0).sum(axis=1)[local_faces]<0).sum()) for p in (a,now)],
    "口角_対称化変位の近傍平均との差最大mm":float(np.linalg.norm(jump,axis=1).max()*1000),
    "高さ1335mm以下_元素体との差最大mm":float(np.linalg.norm((points(body)-old)[old[:,2]<=1.335],axis=1).max()*1000)
}
skin = BVHTree.FromPolygons(now,faces)

def gaps(p):
    distances, normals = [], []
    for v in p:
        q,n,_,d = skin.find_nearest(v)
        distances.append(d if (Vector(v)-q).dot(n)>=0 else -d)
        normals.append(n)
    return np.array(distances),np.array(normals)

raw=points(wig)
edges=np.array([tuple(e.vertices) for e in wig.data.edges])
original_mesh=wig.data.copy()
original=wig.copy()
original.data=original_mesh
scene.collection.objects.link(original)
center=np.array([0,.015,1.453])
# Small isotropic changes around the head. Bound front and temple drift so
# that clearance does not come at the expense of the established silhouette.
trials=[]
for scale in (1.,1.01,1.02,1.03):
    for dy in (-.002,0,.002):
        for dz in (0,.002,.004):
            p=center+(raw-center)*scale+[0,dy,dz]
            subset=raw[:,2]>1.34
            d,_=gaps(p[subset])
            anchors=(raw[:,2]>1.405)&(raw[:,2]<1.51)&((raw[:,1]<-.045)|(abs(raw[:,0])>.08))
            drift=np.linalg.norm((p-raw)[anchors],axis=1)
            score=np.square(np.maximum(-d-.002,0)).sum()+.5*np.square(drift).mean()
            trials.append((score,scale,dy,dz))
_,scale,dy,dz=min(trials)
fit=center+(raw-center)*scale+[0,dy,dz]
p=fit.copy()
tree=KDTree(len(fit))
for i,v in enumerate(fit):
    tree.insert(v,i)
tree.balance()
radius=.040
for _ in range(3):
    d,n=gaps(p)
    accum=np.zeros_like(p)
    weights=np.zeros(len(p))
    peaks=np.zeros(len(p))
    for i in np.flatnonzero(d<-.003):
        for _,j,r in tree.find_range(fit[i],radius):
            w=float(smooth(1-r/radius))
            accum[j]+=w*n[i]*(-d[i]-.0015)
            weights[j]+=w
            peaks[j]=max(peaks[j],w)
    p+=accum*(peaks/np.maximum(1e-12,weights))[:,None]
assign(wig,p)

def stage(q):
    d,_=gaps(q)
    return [round(max(0,-min(d))*1000,3),int((d<-.003).sum())]

def steps(d):
    jump=np.linalg.norm(d[edges[:,0]]-d[edges[:,1]],axis=1)*1000
    return [int((jump>2).sum()),round(float(jump.max()),3)]

data.update({
    "髪_倍率":scale,"髪_移動xyzmm":[0,dy*1000,dz*1000],
    "髪_変形半径mm":40,
    "髪_最大めり込みmmと3mm超頂点_前合わせ後変形後":[stage(q) for q in (raw,fit,p)],
    "髪_変位差2mm超の辺と最大mm_43と44":[steps(points(wig43)-raw),steps(p-fit)]
})

hairfaces=[tuple(f.vertices) for f in wig.data.polygons]
combined=BVHTree.FromPolygons(np.vstack((p,now)),hairfaces+[tuple(i+len(p) for i in f) for f in faces])
directions=[]
for k in range(128):
    z=-.75+1.75*(k+.5)/128
    t=k*math.pi*(3-math.sqrt(5))
    directions.append(Vector((math.sqrt(1-z*z)*math.cos(t),math.sqrt(1-z*z)*math.sin(t),z)))
unseen=[]
for i,f in enumerate(hairfaces):
    verts=p[list(f)]
    c=verts.mean(axis=0)
    targets=[c,*[.2*c+.8*v for v in verts]]
    visible=False
    for sample in targets:
        for direction in directions:
            if combined.ray_cast(Vector(sample)+2*direction,-direction,2.00002)[2]==i:
                visible=True
                break
        if visible:
            break
    if not visible:
        unseen.append(i)
print("Visibility pass",len(unseen), flush=True)

bm=bmesh.new()
bm.from_mesh(wig.data)
bm.faces.ensure_lookup_table()
bm.normal_update()
hidden=set(unseen)
# Require a flat interior patch, with a halo of hidden coplanar neighbours.
# Retain free edges and bent faces that can belong to a strand.
remove=[]
for i in unseen:
    f=bm.faces[i]
    c=wig.matrix_world@f.calc_center_median()
    neighbors={g for e in f.edges for g in e.link_faces if g!=f}
    if (abs(c.x)<.085 and c.y>-.045 and c.z>1.415 and len(neighbors)>=3
            and all(g.index in hidden and g.normal.dot(f.normal)>.995 for g in neighbors)
            and f.calc_area() > .000015):
        remove.append(f)
marked=wig.copy()
marked.data=wig.data.copy()
scene.collection.objects.link(marked)
# When no face qualifies, display the measured hidden faces in red.
neutral=bpy.data.materials.new("灰")
neutral.diffuse_color=(.56,.56,.56,1)
marked.data.materials.clear()
marked.data.materials.append(neutral)
for f in marked.data.polygons:
    f.material_index=0
marker=bpy.data.materials.new("赤＝判定対象")
marker.diffuse_color=(.8,.04,.04,1)
marked.data.materials.append(marker)
for i in ([f.index for f in remove] if remove else unseen):
    marked.data.polygons[i].material_index=1
centers=[list(wig.matrix_world@f.calc_center_median()) for f in remove]
if remove:
    bmesh.ops.delete(bm,geom=remove,context="FACES")
    bm.to_mesh(wig.data)
    wig.data.update()
def topology(obj):
    mesh=bmesh.new()
    mesh.from_mesh(obj.data)
    result=[len(mesh.verts),len(mesh.faces),sum(e.is_boundary for e in mesh.edges)]
    mesh.free()
    return result
bm.free()
data.update({"視点数":len(directions),"面内標本数":4,
             "見えなかった面数":len(unseen),"除外面数":len(centers),
             "除外面中心xyz_m":centers,
             "髪_頂点面境界辺_42_43_44":[topology(o) for o in (original,wig43,wig)]})
(out/"計測.json").write_text(json.dumps(data,ensure_ascii=False,indent=2))

# Brief 39's scalp overlay, restricted by the same hairline profile.
cap_mask=lambda q:q[2]>np.interp(q[1],[-.10,-.035,0,.06,.12],[1.535,1.515,1.459,1.39,1.39])
cap_faces=[f for f in faces if all(cap_mask(now[i]) for i in f)]
used=sorted({i for f in cap_faces for i in f})
remap={i:j for j,i in enumerate(used)}
normal_matrix=body.matrix_world.to_3x3().inverted().transposed()
mesh=bpy.data.meshes.new("頭皮の帽子")
mesh.from_pydata([Vector(now[i])+.0015*(normal_matrix@body.data.vertices[i].normal).normalized() for i in used],[],
                 [[remap[i] for i in f] for f in cap_faces])
cap=bpy.data.objects.new("比較用 頭皮の帽子",mesh)
scene.collection.objects.link(cap)
for f in mesh.polygons:
    f.use_smooth=True

scene.render.engine="BLENDER_WORKBENCH"
scene.render.resolution_x=scene.render.resolution_y=1000
scene.render.resolution_percentage=100
scene.render.image_settings.file_format="PNG"
scene.render.film_transparent=False
shade=scene.display.shading
shade.light="STUDIO"
shade.studiolight_rotate_z=0
shade.color_type="SINGLE"
shade.single_color=(.56,)*3
shade.background_type="VIEWPORT"
shade.background_color=(.7,)*3
shade.show_cavity=True
shade.show_shadows=True
bpy.ops.object.camera_add()
camera=bpy.context.object
scene.camera=camera
camera.data.type="ORTHO"
objects=[before,body,original,wig43,wig,marked,cap]
def show(*enabled):
    for obj in objects:
        obj.hide_render=obj not in enabled

def shoot(name,angles,z,width,y=0):
    for i, angle in enumerate(angles):
        ref.shoot(camera,out/"素材"/f"{name}{i}.png",*angle,(0,y,z),width)

views=[(0,0),(180,0),(90,0),(-90,0),(40,0),(-40,0),(0,-35),(0,90)]
close=[views[i] for i in [0,4,2,6]]
mouth_views=[views[i] for i in [0,4,5,6]]
standard=shade.studio_light
studios=[s.name for s in bpy.context.preferences.studio_lights if s.type=="STUDIO"]
print("Studio lights",standard,studios,flush=True)
side=next((s for s in studios if "paint" in s.lower()),next(s for s in studios if s!=standard))
for light,setting in enumerate((standard,side)):
    shade.studio_light=setting
    for label,obj in enumerate((before,body,body)):
        if obj==body:
            assign(body,a if label==1 else now)
        show(obj)
        shoot(f"mouth{light}{label}_",mouth_views,1.374,.088,-.055)
    for label,hair in enumerate((original,wig43,wig)):
        show(body,hair)
        shoot(f"hair{light}{label}_",views,1.46,.48)
shade.studio_light=standard
show(body,wig)
shoot("chest",views,1.36,.60)
shoot("close",close,1.445,.40)
shoot("full",[views[0],views[2]],.805,1.74)
shoot("refback",[views[1]],1.445,.40)
show(wig)
shoot("only",[views[i] for i in [0,1,2,6]],1.44,.45)
show(marked)
shade.color_type="MATERIAL"
shoot("removed",[views[i] for i in [0,1,6]],1.445,.43)
shade.color_type="SINGLE"
show(body,wig,cap)
cap.color=(.37,.37,.37,1)
body.color=wig.color=(.56,.56,.56,1)
shade.color_type="OBJECT"
shoot("cap",[views[i] for i in [0,4,6]],1.445,.40)
shade.color_type="SINGLE"
cap.hide_set(True)
cap.hide_render=True
show(body,wig)
camera.location=(0,-2,1.36)
camera.rotation_euler=(Vector((0,0,1.36))-camera.location).to_track_quat('-Z','Y').to_euler()
camera.data.ortho_scale=.60
for obj in [before,original,wig43,marked]:
    bpy.data.objects.remove(obj,do_unlink=True)
show_objects=[body,wig]
for obj in show_objects:
    obj.hide_render=False
bpy.ops.wm.save_as_mainfile(filepath=str(out/"候補6_v3_素体と髪.blend"),compress=True)

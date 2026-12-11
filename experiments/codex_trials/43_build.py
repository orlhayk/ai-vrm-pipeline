"""Inspect and adjust the existing head and first C wig in world coordinates."""
import importlib
import json
from pathlib import Path
from statistics import median
import sys

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
ref = importlib.import_module("33_render")
out = ref.root / "out/43_顔の左右と髪候補1"
scene = bpy.context.scene
body = next(o for o in scene.objects if o.type == "MESH")
matrix = body.matrix_world.copy()
inverse = matrix.inverted()
original = [matrix @ v.co for v in body.data.vertices]
faces = [tuple(f.vertices) for f in body.data.polygons]
scene.render.engine = "BLENDER_WORKBENCH"
scene.render.film_transparent = False
scene.render.resolution_x = scene.render.resolution_y = 1000
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
shade = scene.display.shading
shade.light = "STUDIO"
shade.color_type = "SINGLE"
shade.single_color = (.56,) * 3
shade.show_cavity = True
bpy.ops.object.camera_add()
camera = bpy.context.object
camera.data.type = "ORTHO"
scene.camera = camera
bpy.context.preferences.filepaths.save_version = 0

def shoot(name, angle, z, width, y=0):
    ref.shoot(camera, out / "素材" / (name + ".png"), *angle, (0,y,z), width)

def mirror(p):
    return Vector((-p.x,p.y,p.z))

def clamp(x):
    return max(0,min(1,x))

def smooth(x):
    x = clamp(x)
    return x*x*(3-2*x)

def halves(pts):
    return {s: BVHTree.FromPolygons(pts, [f for f in faces if all(s*pts[i].x >= -.001 for i in f) and min(pts[i].z for i in f)>1.32]) for s in (-1,1)}

def regions(p):
    x,y,z=p
    x=abs(x)
    if x>.078 and 1.365<z<1.445: return "耳"
    if y>-.025: return None
    if x<.037 and 1.357<z<1.392: return "口"
    if x<.025 and 1.392<=z<1.442: return "鼻"
    if .026<x<.077 and 1.413<z<1.443: return "目のくぼみ"
    if .026<x<.077 and 1.443<=z<1.471: return "まゆ"
    if .03<x<.078 and 1.373<z<=1.413: return "ほお"
    if z<=1.368 and z>1.338: return "あご"
    return None

def measurements(pts):
    trees=halves(pts)
    groups={}
    errors=[]
    for p in pts:
        region=regions(p)
        error=0
        if region:
            error=trees[-1 if p.x>=0 else 1].find_nearest(mirror(p))[3]*1000
            groups.setdefault(region,[]).append(error)
        errors.append(error)
    return {k:[len(v),round(median(v),3),round(max(v),3)] for k,v in groups.items()},errors

def set_points(pts):
    for v,p in zip(body.data.vertices,pts):
        v.co=inverse@p
    body.data.update()

def save(name):
    bpy.ops.wm.save_as_mainfile(filepath=str(out/(name+".blend")),compress=True)

stats={}
metrics,errors=measurements(original)
ramp=[]
for i in range(12):
    mat=bpy.data.materials.new(f"距離 {i} mm")
    mat.diffuse_color=(.55,.55,.55,1) if not i else (min(.55+i*.1,1),max(.05,.55-i*.06),max(.05,.55-i*.06),1)
    body.data.materials.append(mat)
    ramp.append(len(body.data.materials)-1)
old_indices=[p.material_index for p in body.data.polygons]
old_slots=len(body.data.materials)-len(ramp)
for p in body.data.polygons:
    p.material_index=ramp[min(11,round(max(errors[i] for i in p.vertices)))]
shade.color_type="MATERIAL"
shoot("heat",(0,0),1.448,.30)
shade.color_type="SINGLE"
for p,i in zip(body.data.polygons,old_indices): p.material_index=i
for i in reversed(range(old_slots,len(body.data.materials))): body.data.materials.pop(index=i)

trees=halves(original)
angles=[(0,0),(0,-28),(0,28),(40,0),(-40,0)]
variants={}
for label in ("前","ア","イ","ウ","エ"):
    pts=[]
    for p in original:
        if label=="前" or p.z<=1.335:
            pts.append(p.copy())
            continue
        side=1 if p.x>=0 else -1
        opposite=mirror(trees[-side].find_nearest(mirror(p))[0])
        w=smooth((p.z-1.335)/.036)
        if label=="エ":
            w*=smooth((.044-abs(p.x))/.015)*smooth((.027-abs(p.z-1.374))/.011)*smooth((-.035-p.y)/.023)
        if label in ("イ","ウ"):
            # At a front view from -Y, the character's right is -X.
            factor=0 if side==(-1 if label=="イ" else 1) else 1
        else:
            factor=.5
        target=p.lerp(opposite,factor)
        target.x=p.x if abs(p.x)>.00005 else 0
        target.y=p.y+(target.y-p.y)*smooth(abs(p.x)/.003)
        target.z=p.z+(target.z-p.z)*smooth(abs(p.x)/.003)
        pts.append(p.lerp(target,w))
    if label!="前":
        set_points(pts)
    variants[label]=pts
    stats[label]={"面距離_標本数_中央値mm_最大mm":measurements(pts)[0],
                  "z1335mm以下の最大移動mm":max((p-q).length for p,q in zip(pts,original) if q.z<=1.335)*1000}
    if label in ("ア","イ","ウ"): save("候補6_v3_素体_顔"+label)
    for i,angle in enumerate(angles): shoot(f"face{label}{i}",angle,1.448,.30)
    shoot("mouth"+label,(0,0),1.374,.103)
    for i,angle in enumerate([(0,0),(90,0)]): shoot(f"chest{label}{i}",angle,1.377,.52)

(out/"顔計測.json").write_text(json.dumps(stats,ensure_ascii=False,indent=2))
set_points(variants["ア"])
with bpy.data.libraries.load(str(next(ref.root.glob("out/42*/*版.blend")))) as (source,target):
    target.objects=[n for n in source.objects if n=="C候補1 髪"]
wig=target.objects[0]
scene.collection.objects.link(wig)
wig.hide_render=False
wig.hide_set(False)
source_pts=[wig.matrix_world@v.co for v in wig.data.vertices]
skin=BVHTree.FromPolygons(variants["ア"],faces)

def gap(p):
    q,n,_,d=skin.find_nearest(p)
    return q,n,d if (p-q).dot(n)>=0 else -d

shoot("wigbefore",(0,-35),1.405,.48)
bm=bmesh.new()
bm.from_mesh(wig.data)
bm.normal_update()
before=[gap(p)[2] for p in source_pts]
# Require the entire triangle to be deeply inside the central head.
# Keep the front, side locks and ends out of the selection.
remove=[f for f in bm.faces if all(abs(v.co.x)<.065 and v.co.y>-.028
        and 1.426<v.co.z<1.54 and gap(v.co)[2]<-.012 for v in f.verts)]
removed=[f.calc_center_median().copy() for f in remove]
bmesh.ops.delete(bm,geom=remove,context="FACES")
bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
moves=[]
for v in bm.verts:
    initial=v.co.copy()
    for _ in range(3):
        q,n,d=gap(v.co)
        if d>=-.003: break
        step=min(-d-.002,.006)
        v.co+=n*step
    moves.append((v.co-initial).length)
bm.normal_update()
border=[e.verts[0].co.lerp(e.verts[1].co,.5) for e in bm.edges if e.is_boundary]
bm.to_mesh(wig.data)
bm.free()
wig.data.update()
for key in ("前髪","左横","右横","後ろ","アホ毛"):
    wig.vertex_groups.new(name=key)
for v in wig.data.vertices:
    x,y,z=v.co
    if z>1.575: key="アホ毛"
    elif y<-.035 and abs(x)<.085: key="前髪"
    elif y<.04 and abs(x)>=.065: key="左横" if x<0 else "右横"
    else: key="後ろ"
    wig.vertex_groups[key].add([v.index],1,"REPLACE")

def ranges(points):
    return [[round(min(p[k] for p in points)*1000,2),round(max(p[k] for p in points)*1000,2)]
            for k in range(3)] if points else []

after=[gap(v.co)[2] for v in wig.data.vertices]
hair_bounds=ranges([v.co for v in wig.data.vertices])
head_bounds=ranges([p for p in variants["ア"] if p.z>1.36])
wig_stats={"髪幅÷頭幅":round((hair_bounds[0][1]-hair_bounds[0][0])/(head_bounds[0][1]-head_bounds[0][0]),3),
           "後頭側の最低点z_mm":round(min(v.co.z for v in wig.data.vertices if v.co.y>.04)*1000,2),
           "頂点_変更前後":[len(source_pts),len(after)],
           "面_変更前後":[len(wig.data.polygons)+len(removed),len(wig.data.polygons)],
           "除外面数":len(removed),"除外面の中心範囲xyz_mm":ranges(removed),
           "境界辺":len(border),"境界辺の中心範囲xyz_mm":ranges(border),
           "最大めり込み_前後mm":[round(max(0,-min(d))*1000,2) for d in (before,after)],
           "3mm超の頂点_前後":[sum(v<-.003 for v in d) for d in (before,after)],
           "最大押し出しmm":round(max(moves)*1000,2),"髪の範囲xyz_mm":ranges([v.co for v in wig.data.vertices])}
(out/"計測.json").write_text(json.dumps({"顔":stats,"髪":wig_stats},ensure_ascii=False,indent=2))
save("候補6_v3_素体と髪_顔ア_髪C1")
for i,angle in enumerate([(0,0),(180,0),(90,0),(-90,0),(40,0),(-40,0),(0,-35),(0,90)]):
    shoot(f"wig{i}",angle,1.36,.60)
for i,angle in enumerate([(0,0),(40,0),(90,0),(0,-35)]):
    shoot(f"wigclose{i}",angle,1.445,.40)
for i,angle in enumerate([(0,0),(90,0)]): shoot(f"full{i}",angle,.805,1.74)
body.hide_render=True
for i,angle in enumerate([(0,0),(180,0),(90,0),(0,-35)]): shoot(f"wigonly{i}",angle,1.44,.45)

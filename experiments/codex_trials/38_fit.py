"""Fit each hair-bearing scan and classify its exterior faces in body space."""
import json
import math
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from statistics import median

import bmesh
import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

root = Path(__file__).resolve().parents[1]
out = root / "out/38_粘土_髪"
sys.path.insert(0, str(root.parent / "vtuber-shiro-orange/scripts"))
from lib import shoot

body = next(o for o in bpy.context.scene.objects if o.type == "MESH")
base = [body.matrix_world @ v.co for v in body.data.vertices]
surface = BVHTree.FromPolygons(base, [list(f.vertices) for f in body.data.polygons])
views = (("正面",0,0), ("後ろ",180,0), ("左",90,0), ("右",-90,0),
         ("斜め45度",45,0), ("見上げ",0,-35), ("真上",0,90))
scene = bpy.context.scene
scene.render.engine = "BLENDER_WORKBENCH"
scene.render.film_transparent = True
scene.render.resolution_x = scene.render.resolution_y = 1000
scene.render.resolution_percentage = 100
shade = scene.display.shading
shade.light = "STUDIO"
shade.color_type = "SINGLE"
shade.single_color = (.56,) * 3
shade.show_cavity = True
bpy.ops.object.camera_add()
cam = bpy.context.object
cam.data.type = "ORTHO"
scene.camera = cam
palette = {}
for name, rgb in (("灰",(.56,)*3),("めり込み",(.85,.15,.1)),("浮き",(.13,.44,.83)),
                  ("切断境界",(.94,.57,.12))):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*rgb,1)
    palette[name] = mat

def compare(points):
    matches = [surface.find_nearest(Vector(p)) for p in points]
    distances = np.array([x[3] for x in matches])
    return matches, distances

def fit(points):
    low, high = points.min(axis=0), points.max(axis=0)
    # The frontal gray frames put the nose and chin about 45 px apart
    # at 300 px. The base's corresponding landmarks span about 65 mm.
    scale = .37 / (high[2] - low[2])
    center = (low + high) / 2
    translation = np.array((0,.015,1.452)) - center * scale
    initial = translation.copy()
    for _ in range(15):
        aligned = points * scale + translation
        x,y,z = aligned.T
        face = aligned[(abs(x)<.044)&(y<-.034)&(z>1.34)&(z<1.425)]
        if len(face)<16:
            break
        hits, distances = compare(face)
        keep = distances <= np.quantile(distances,.70)
        target = np.array([list(h[0]) for h,k in zip(hits,keep) if k])
        translation += np.median(target-face[keep],axis=0)
        translation = np.clip(translation, initial-(.006,.045,.010), initial+(.006,.045,.010))
    return points * scale + translation, dict(倍率=scale, 回転=np.eye(3).tolist(),
                                             平行移動_m=translation.tolist())


def signed(p, hit):
    return hit[3] if (Vector(p)-hit[0]).dot(hit[1]) >= 0 else -hit[3]

def frame(folder, name, yaw, pitch, center=(0,0,1.43), scale=.51):
    folder.mkdir(parents=True,exist_ok=True)
    shoot(cam, folder/f"{name}.png", yaw, pitch, center, scale)

def summary(values):
    return [round(float(median(values))*1000,2),round(float(max(values))*1000,2)] if len(values) else None

metrics = {}
hair_objects = []
for index in range(1,5):
    name = str(index)
    prior = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(out/"tripo"/f"髪_{index}.glb"))
    imported = set(bpy.data.objects)-prior
    points,faces = [],[]
    for obj in sorted(imported,key=lambda obj:obj.name):
        if obj.type != "MESH":
            continue
        start = len(points)
        points.extend(list(obj.matrix_world @ v.co) for v in obj.data.vertices)
        faces.extend([start+i for i in f.vertices] for f in obj.data.polygons)
    for obj in imported:
        bpy.data.objects.remove(obj,do_unlink=True)

    aligned, transform = fit(np.array(points))
    x,y,z = aligned.T
    face_mask = (abs(x)<.05)&(y<-.027)&(z>1.335)&(z<1.452)
    _, deviations = compare(aligned[face_mask])
    centers = np.array([aligned[f].mean(axis=0) for f in faces])
    matches, _ = compare(centers)
    extracted = []
    for f,p,hit in zip(faces,centers,matches):
        x,y,z=p
        distance=signed(p,hit)
        # Forehead, sideburn, nape and crown use different skin exclusion lines.
        if y < -.035 and abs(x)<.065:
            eligible = z > 1.422 and distance > .007
        elif abs(x)>.047:
            eligible = z > 1.326 and distance > -.003
        elif y > .015:
            eligible = z > 1.315 and distance > -.003
        else:
            eligible = z > 1.475 and distance > -.004
        if eligible:
            extracted.append(f)
    used=sorted({i for f in extracted for i in f})
    remap={old:new for new,old in enumerate(used)}
    mesh=bpy.data.meshes.new(f"髪 {name}")
    mesh.from_pydata(aligned[used].tolist(),[],[[remap[i] for i in f] for f in extracted])
    mesh.update()
    hair=bpy.data.objects.new(f"候補{name} 髪",mesh)
    scene.collection.objects.link(hair)
    hair_objects.append(hair)
    verts=aligned[used]
    vertex_hits,_=compare(verts)
    gaps=[signed(v,h) for v,h in zip(verts,vertex_hits)]
    for mat in palette.values():
        mesh.materials.append(mat)
    for f in mesh.polygons:
        f.use_smooth=True
    bm=bmesh.new()
    bm.from_mesh(mesh)
    boundary=[list((e.verts[0].co+e.verts[1].co)/2) for e in bm.edges if e.is_boundary]
    edge_keys={tuple(sorted((e.verts[0].index,e.verts[1].index))) for e in bm.edges if e.is_boundary}
    groups = []
    unseen = set(bm.verts)
    while unseen:
        start = unseen.pop()
        stack = [start]
        group = [start.index]
        while stack:
            vertex = stack.pop()
            for edge in vertex.link_edges:
                other = edge.other_vert(vertex)
                if other in unseen:
                    unseen.remove(other)
                    stack.append(other)
                    group.append(other.index)
        groups.append(group)
    bm.free()
    debris = {i for group in groups if len(group)<16 for i in group}
    if debris:
        kept=[f for f in mesh.polygons if debris.isdisjoint(f.vertices)]
        cleaned=bpy.data.meshes.new(f"候補{name} 小片除外")
        retained=sorted({i for f in kept for i in f.vertices})
        indices={v:i for i,v in enumerate(retained)}
        cleaned.from_pydata(verts[retained].tolist(),[],[[indices[i] for i in f.vertices] for f in kept])
        reduced=bpy.data.objects.new(f"候補{name} 小片除外版",cleaned)
        scene.collection.objects.link(reduced)
        for f in cleaned.polygons:
            f.use_smooth=True
        reduced.hide_render=True
        reduced.hide_set(True)

    from importlib import import_module
    sizes=import_module("33_render").components(mesh)
    front=verts[(verts[:,1]<-.035)&(abs(verts[:,0])<.065)]
    metrics[name]=dict(
        位置合わせ=transform, 顔の最近傍距離_mm_中央値最大=summary(deviations),
        顔の標本数=int(face_mask.sum()), 頂点=len(used), 面=len(extracted),
        四角面割合=sum(len(f)==4 for f in extracted)/max(1,len(extracted)),
        連結部品=len(sizes), 部品別頂点数=sorted(sizes,reverse=True),
        境界辺=len(boundary), 境界辺中点_m=boundary,
        境界辺_正面側面後面=[sum(1 for x,y,z in boundary if condition(x,y,z)) for condition in (
            lambda x,y,z:y<-.035 and abs(x)<.065,
            lambda x,y,z:abs(x)>=.065 or -.035<=y<=.015,
            lambda x,y,z:y>.015 and abs(x)<.065)],
        除外版_小片数=sum(len(group)<16 for group in groups),
        除外版_頂点除外数=int(len(debris)),
        頭頂上10mmの部品数=sum(max(verts[i,2] for i in group)>1.59 for group in groups),
        目基準1425mmを下回る前髪_mm=max(0.,float((1.425-front[:,2].min())*1000)) if len(front) else None,
        めり込み_mm_中央値最大=summary([-g for g in gaps if g<0]),
        浮き_mm_中央値最大=summary([g for g in gaps if g>0]),
        頭面からの距離_mm_中央値最大=summary([abs(g) for g in gaps]),
        横幅を頭幅で割った値=float(np.ptp(verts[:,0])/np.ptp([p.x for p in base if p.z>1.39])),
        前髪最低点_mm=float(front[:,2].min()*1000) if len(front) else None,
        えり足があご基準1335mmより下_mm=max(0.,float((1.335-verts[verts[:,1]>.015,2].min())*1000)) if any(verts[:,1]>.015) else None,
    )
    for view,yaw,pitch in views:
        frame(out/"装着"/name,view,yaw,pitch)
    for view,yaw in (("全身正面",0),("全身真横",90)):
        frame(out/"装着"/name,view,yaw,0,(0,0,.81),1.87)
    shade.color_type="MATERIAL"
    for poly in mesh.polygons:
        depth=median(gaps[i] for i in poly.vertices)
        poly.material_index=1 if depth<0 else 2 if depth>.008 else 0
    for view,yaw in (("正面",0),("右",-90),("後ろ",180)):
        frame(out/"距離"/name,view,yaw,0)
    body.hide_render=True
    for poly in mesh.polygons:
        poly.material_index=3 if any(tuple(sorted(e)) in edge_keys for e in poly.edge_keys) else 0
    for view,yaw in (("正面",0),("右",-90),("後ろ",180)):
        frame(out/"境界"/name,view,yaw,0)
    body.hide_render=False
    shade.color_type="SINGLE"
    for poly in mesh.polygons:
        poly.material_index=0
    hair.hide_render=True
    hair.hide_set(True)

hair_objects[0].hide_render=False
hair_objects[0].hide_set(False)
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out/"髪4候補_素体に載せた版.blend"),compress=True)
(out/"計測.json").write_text(json.dumps(metrics,ensure_ascii=False,indent=2,default=lambda obj: obj.item()))

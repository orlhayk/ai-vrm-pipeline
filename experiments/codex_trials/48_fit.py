"""Inspect four untouched garment meshes and place them by uniform scale."""
import importlib
import json
from pathlib import Path
from statistics import median
from math import cos, sin, pi
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).parent))
ref = importlib.import_module("33_render")
out = ref.root / "out/48_スカート_粘土4候補"
scene = bpy.context.scene
base = [obj for obj in scene.objects if obj.type == "MESH"]
body = max(base, key=lambda obj: obj.dimensions.z)
skin = [body.matrix_world @ v.co for v in body.data.vertices]
skin_tree = BVHTree.FromPolygons(skin, [list(f.vertices) for f in body.data.polygons])
scene.render.engine = "BLENDER_WORKBENCH"
scene.render.film_transparent = True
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

def material(name, color):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    return mat

materials = [material("灰色", (.56, .56, .56)), material("素体かブラウスより内側", (.95, .06, .04)),
             material("帯と体の間12mm超", (.08, .43, .95))]

def draw(group, index, angles, target, scale):
    folder = out / "レンダー" / group / str(index)
    folder.mkdir(parents=True, exist_ok=True)
    for label, yaw, pitch in angles:
        ref.shoot(camera, folder / f"{label}.png", yaw, pitch, target, scale)

def extents(points):
    return (Vector([min(p[i] for p in points) for i in range(3)]),
            Vector([max(p[i] for p in points) for i in range(3)]))

def signed(point):
    nearest, normal, _, distance = skin_tree.find_nearest(point)
    return distance if (point - nearest).dot(normal) >= 0 else -distance

blouse = next(o for o in base if o.name.startswith("ブラウス候補"))
blouse_tree = BVHTree.FromPolygons([blouse.matrix_world @ v.co for v in blouse.data.vertices],
                                    [list(f.vertices) for f in blouse.data.polygons])
def blouse_signed(point):
    nearest, normal, _, distance = blouse_tree.find_nearest(point)
    if nearest is None or abs(point.z-nearest.z) > .012:
        return float("inf")
    return distance if (point-nearest).dot(normal) >= 0 else -distance

metrics = {}
garments = []
for index in range(1, 5):
    old = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(out / "tripo" / f"スカート_{index}.glb"))
    imported = set(bpy.data.objects) - old
    points, faces = [], []
    for obj in sorted(imported, key=lambda obj: obj.name):
        if obj.type == "MESH":
            start = len(points)
            points.extend(obj.matrix_world @ v.co for v in obj.data.vertices)
            faces.extend([start + i for i in f.vertices] for f in obj.data.polygons)
    for obj in imported:
        bpy.data.objects.remove(obj, do_unlink=True)
    low, high = extents(points)
    span = high - low
    # Reference at 1100 px: crown y=24, soles y=520, waist y=207, hem y=302.
    waist_z = 1.58 * (520 - 207) / 496
    waist = [p for p in skin if abs(p.z - waist_z) < .012]
    wlow, whigh = extents(waist)
    center = (low + high) / 2
    band = [p for p in points if p.z > high.z - span.z * .075]
    blo, bhi = extents(band)
    band_center = (blo + bhi) / 2
    scale = (whigh.x - wlow.x + .010) / (bhi.x - blo.x)
    core = (wlow + whigh) / 2
    shift = Vector((core.x - band_center.x * scale, core.y - band_center.y * scale,
                    waist_z - high.z * scale))
    vertices = [p * scale + shift for p in points]
    mesh = bpy.data.meshes.new(f"スカート候補{index}")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    garment = bpy.data.objects.new(mesh.name, mesh)
    scene.collection.objects.link(garment)
    garments.append(garment)
    for poly in mesh.polygons:
        poly.use_smooth = True
    visibility = {obj: obj.hide_render for obj in base}
    for obj in base:
        obj.hide_render = True
    target = (low + high) * .5 * scale + shift
    draw("灰色", index, ref.VIEWS[:-1] + (("見上げ", 0, -75), ("真上", 0, 89.99)), target, max(span)*scale*1.28)
    for obj in base:
        obj.hide_render = visibility[obj]
    fit_center = (core.x, core.y, waist_z - .15)
    draw("装着", index, ref.VIEWS, fit_center, .69)
    draw("寄り", index, (ref.VIEWS[0], ref.VIEWS[4]), (core.x, core.y, waist_z), .36)
    draw("全身", index, ref.VIEWS[:3], (0, 0, .80), 1.75)
    tree = BVHTree.FromPolygons(vertices, faces)
    offsets = [tree.find_nearest(Vector((2 * core.x - p.x, p.y, p.z)))[3] for p in vertices]
    skin_dist = [signed(p) for p in vertices]
    blouse_dist = [blouse_signed(p) for p in vertices]
    distances = [min(a,b) for a,b in zip(skin_dist, blouse_dist)]
    for mat in materials:
        mesh.materials.append(mat)
    for face in mesh.polygons:
        distance = median(distances[i] for i in face.vertices)
        on_band = all(vertices[i].z > waist_z - span.z * scale * .075 for i in face.vertices)
        face.material_index = 1 if distance < 0 else 2 if on_band and distance > .012 else 0
    shade.color_type = "MATERIAL"
    draw("干渉", index, ref.VIEWS, fit_center, .69)
    shade.color_type = "SINGLE"
    for face in mesh.polygons:
        face.material_index = 0
    def maximum_inside(values):
        i = min(range(len(values)), key=values.__getitem__)
        return round(max(0,-values[i])*1000, 2), [round(x*1000) for x in vertices[i]]
    body_hit, body_pos = maximum_inside(skin_dist)
    blouse_hit, blouse_pos = maximum_inside(blouse_dist)
    hem = [p for p in points if p.z < low.z + span.z*.08]
    hlo, hhi = extents(hem)
    waist_width = whigh.x - wlow.x
    opening = []
    for j in (-1,0,1):
        for k in (-1,0,1):
            start = Vector((core.x + .02*j, core.y + .02*k, waist_z+.03))
            opening.append(tree.ray_cast(start, Vector((0,0,-1)))[0] is not None)
    ring = []
    for i in range(360):
        angle = i*pi/180
        direction = Vector((cos(angle),sin(angle),0))
        start = Vector((core.x,core.y,waist_z-.015))
        hit = tree.ray_cast(start,direction)[0]
        if hit is not None:
            ring.append(hit)
    inside_width = extents(ring)[1].x - extents(ring)[0].x if ring else None
    metrics[str(index)] = {
        "頂点": len(vertices), "面": len(faces),
        "四角面率_pct": 100 * sum(len(f)==4 for f in faces)/len(faces),
        "島": len(ref.components(mesh)),
        "左右中央値_mm": round(median(offsets)*1000,2),
        "左右最大_mm": round(max(offsets)*1000,2),
        "素体めり込み最大_mm": body_hit, "素体位置_xyz_mm": body_pos,
        "ブラウスめり込み最大_mm": blouse_hit, "ブラウス位置_xyz_mm": blouse_pos,
        "丈_mm": round(span.z*scale*1000,1), "設定画丈÷身長": round(95/496,3),
        "設定画換算丈_mm": round(1580*95/496,1), "丈÷身長": round(span.z*scale/1.58,3),
        "帯内幅÷腰幅": round(inside_width/waist_width,3) if inside_width else None,
        "すそ幅÷腰幅": round((hhi.x-hlo.x)*scale/waist_width,3),
        "中央縦線の面ヒット_9本中": sum(opening),
        "倍率": scale, "平行移動_m": list(shift),
    }
    garment.hide_render = True
    garment.hide_set(True)
garments[0].hide_render = False
garments[0].hide_set(False)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(out / "スカート4候補_素体に載せた版.blend"))
with (out / "計測.json").open("x") as file:
    json.dump(metrics, file, ensure_ascii=False, indent=2)

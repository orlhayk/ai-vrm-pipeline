"""Inspect four untouched garment meshes and place them by uniform scale."""
import importlib
import json
from pathlib import Path
from statistics import median
import sys

import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).parent))
ref = importlib.import_module("33_render")
out = ref.root / "out/45_ブラウス_粘土4候補"
scene = bpy.context.scene
base = [obj for obj in scene.objects if obj.type == "MESH"]
body = max(base, key=lambda obj: obj.dimensions.z)
skin = [body.matrix_world @ v.co for v in body.data.vertices]
skin_tree = BVHTree.FromPolygons(skin, [list(f.vertices) for f in body.data.polygons])
scene.render.engine = "BLENDER_WORKBENCH"
scene.render.film_transparent = True
scene.render.resolution_x = scene.render.resolution_y = 620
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

materials = [material("灰色", (.56, .56, .56)), material("素体より内側", (.95, .06, .04)),
             material("素体から25mm超", (.08, .43, .95))]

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

metrics = {}
garments = []
for index in range(1, 5):
    old = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(out / "tripo" / f"ブラウス_{index}.glb"))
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
    # Match full sleeve width to the distance between the wrists. Align
    # sleeve centrelines using the end sections; keep a single uniform scale.
    scale = 1.07 / span.x
    center = (low + high) / 2
    cuffs = [p for p in points if abs(p.x - center.x) > span.x * .47]
    shift = Vector((-center.x * scale, .028 - median(p.y for p in cuffs) * scale,
                    1.233 - median(p.z for p in cuffs) * scale))
    vertices = [p * scale + shift for p in points]
    mesh = bpy.data.meshes.new(f"ブラウス候補{index}")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    garment = bpy.data.objects.new(mesh.name, mesh)
    scene.collection.objects.link(garment)
    garments.append(garment)
    for poly in mesh.polygons:
        poly.use_smooth = True
    for obj in base:
        obj.hide_render = True
    target = (low + high) * .5 * scale + shift
    draw("灰色", index, ref.VIEWS + (("真上", 0, 89.99),), target, 1.23)
    for obj in base:
        obj.hide_render = False
    draw("装着", index, ref.VIEWS, (0, 0, 1.16), 1.27)
    draw("全身", index, (ref.VIEWS[0], ref.VIEWS[2]), (0, 0, .80), 1.75)
    tree = BVHTree.FromPolygons(vertices, faces)
    offsets = [tree.find_nearest(Vector((-p.x, p.y, p.z)))[3] for p in vertices if abs(p.x) > .022]
    distances = [signed(p) for p in vertices]
    for mat in materials:
        mesh.materials.append(mat)
    for face in mesh.polygons:
        distance = median(distances[i] for i in face.vertices)
        face.material_index = 1 if distance < 0 else 2 if distance > .025 else 0
    shade.color_type = "MATERIAL"
    body.hide_render = True
    draw("干渉", index, ref.VIEWS, (0, 0, 1.16), 1.27)
    body.hide_render = False
    shade.color_type = "SINGLE"
    for face in mesh.polygons:
        face.material_index = 0
    inside = min(range(len(vertices)), key=distances.__getitem__)
    outside = max(range(len(vertices)), key=distances.__getitem__)
    cuff_points = [p for p in vertices if p.x > .515]
    wrist = [p for p in skin if .515 < p.x < .535]
    neck = [p for p in skin if 1.245 < p.z < 1.260 and abs(p.x) < .08]
    garment_neck = [p for p in vertices if p.z > max(v.z for v in vertices) - .012]
    def width(points, axis):
        return max(p[axis] for p in points) - min(p[axis] for p in points) if points else 0
    def ratio(top, bottom):
        return round(top / bottom, 3) if bottom else None
    metrics[str(index)] = {
        "頂点": len(vertices), "面": len(faces), "四角面率_pct": 100 * sum(len(f) == 4 for f in faces) / len(faces),
        "島": len(ref.components(mesh)), "左右中央値_mm": round(median(offsets) * 1000, 2),
        "左右最大_mm": round(max(offsets) * 1000, 2), "めり込み最大_mm": round(max(0, -distances[inside]) * 1000, 2),
        "めり込み位置_xyz_mm": [round(x * 1000) for x in vertices[inside]],
        "浮き最大_mm": round(max(0, distances[outside]) * 1000, 2),
        "浮き位置_xyz_mm": [round(x * 1000) for x in vertices[outside]],
        "襟上端の外幅÷首幅_概算": ratio(width(garment_neck, 0), width(neck, 0)),
        "袖口外径÷腕径_概算": ratio(width(cuff_points, 2), width(wrist, 2)),
        "着丈_mm": round((1.255 - min(v.z for v in vertices)) * 1000, 1),
        "倍率": scale, "平行移動_m": list(shift),
    }
    garment.hide_render = True
    garment.hide_set(True)
garments[0].hide_render = False
garments[0].hide_set(False)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(out / "ブラウス4候補_素体に載せた版.blend"))
with (out / "計測.json").open("x") as file:
    json.dump(metrics, file, ensure_ascii=False, indent=2)

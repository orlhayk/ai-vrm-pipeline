"""Render original wig geometry and compare its fit against the unchanged body."""
import importlib
import json
from pathlib import Path
from statistics import median
import sys
from time import monotonic, sleep

import bmesh
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, str(Path(__file__).resolve().parent))
ref = importlib.import_module("33_render")
out = ref.root / "out/42_髪を作り直す道_CとB"
views = ref.VIEWS + (("真上", 0, 90),)
close = (views[0], views[4], views[2], views[5])
body = next(obj for obj in bpy.context.scene.objects if obj.type == "MESH")
points = [body.matrix_world @ vertex.co for vertex in body.data.vertices]
surface = BVHTree.FromPolygons(points, [list(face.vertices) for face in body.data.polygons])
scene = bpy.context.scene
scene.render.engine = "BLENDER_WORKBENCH"
scene.render.film_transparent = True
scene.render.resolution_x = scene.render.resolution_y = 720
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
shade = scene.display.shading
shade.light = "STUDIO"
shade.show_cavity = True
shade.single_color = (.56,) * 3
shade.color_type = "SINGLE"
bpy.ops.object.camera_add()
camera = bpy.context.object
camera.data.type = "ORTHO"
scene.camera = camera

def bounds(points):
    return [Vector([fn(p[axis] for p in points) for axis in range(3)]) for fn in (min, max)]

def draw(kind, index, angles, center, scale):
    folder = out / kind / str(index)
    folder.mkdir(parents=True, exist_ok=True)
    for label, yaw, pitch in angles:
        ref.shoot(camera, folder / f"{label}.png", yaw, pitch, center, scale)

def obj_from(name, vertices, faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    for face in mesh.polygons:
        face.use_smooth = True
    return obj

def hide(obj, hidden):
    obj.hide_render = hidden
    obj.hide_set(hidden)

old = ref.root / "out/39_髪を素体に載せる/候補6_v3_素体と髪_候補1.blend"
with bpy.data.libraries.load(str(old)) as (source, dest):
    dest.objects = [name for name in source.objects if "候補1" in name and ("髪" in name or "帽子" in name)]
old_hair = [obj for obj in dest.objects if obj and obj.type == "MESH"]
for obj in old_hair:
    scene.collection.objects.link(obj)
old_low, old_high = bounds([obj.matrix_world @ v.co for obj in old_hair for v in obj.data.vertices])
draw("顔", "今の髪", close, (0, 0, 1.455), .365)
for obj in old_hair:
    hide(obj, True)

gray = bpy.data.materials.new("形状確認の灰色")
gray.diffuse_color = (.56,.56,.56,1)
red = bpy.data.materials.new("素体より内側の面")
red.diffuse_color = (.90,.08,.04,1)
metrics = {}
pairs = []

for index in range(1, 5):
    prior = set(bpy.data.objects)
    source_path = out / "tripo" / f"髪_{index}.glb"
    deadline = monotonic() + 120
    while not source_path.is_file() and monotonic() < deadline:
        sleep(2)
    if not source_path.is_file():
        continue
    bpy.ops.import_scene.gltf(filepath=str(source_path))
    imported = set(bpy.data.objects) - prior
    vertices, faces = [], []
    for obj in sorted(imported, key=lambda obj: obj.name):
        if obj.type == "MESH":
            start = len(vertices)
            vertices.extend(obj.matrix_world @ v.co for v in obj.data.vertices)
            faces.extend([start + i for i in f.vertices] for f in obj.data.polygons)
    for obj in imported:
        bpy.data.objects.remove(obj, do_unlink=True)
    low, high = bounds(vertices)
    span = high - low
    scale = (old_high.x - old_low.x) / span.x
    target = (old_low + old_high) / 2
    target.z = old_high.z - span.z * scale / 2
    center = (low + high) / 2
    vertices = [(v - center) * scale + target for v in vertices]
    wig = obj_from(f"C候補{index} 髪", vertices, faces)
    body.hide_render = True
    draw("灰色", index, views, target, max(span) * scale * 1.24)
    body.hide_render = False
    draw("装着", index, views, (0,0,1.36), .62)
    draw("顔", index, close, (0,0,1.455), .365)

    def signed(point):
        nearest, normal, _, distance = surface.find_nearest(point)
        return distance if (point - nearest).dot(normal) >= 0 else -distance

    depths = [signed(v) for v in vertices]
    inside = [median(depths[i] for i in face) < 0 for face in faces]
    wig.data.materials.append(gray)
    wig.data.materials.append(red)
    for face, interior in zip(wig.data.polygons, inside):
        face.material_index = int(interior)
    shade.color_type = "MATERIAL"
    draw("めり込み", index, close, (0,0,1.455), .365)
    shade.color_type = "SINGLE"
    bm = bmesh.new()
    bm.from_mesh(wig.data)
    boundary = sum(e.is_boundary for e in bm.edges)
    bm.free()
    tree = BVHTree.FromPolygons(vertices, faces)
    rays = []
    for x in (-.03, 0, .03):
        for z in (1.365, 1.39, 1.415, 1.44):
            hit, _, _, _ = tree.ray_cast(Vector((x, -1, z)), Vector((0, 1, 0)))
            rays.append([x, z, round(hit.y * 1000, 2) if hit is not None else None])
    metrics[str(index)] = {
        "顔の正面からの12本の光線_x_m_z_m_最前面y_mm": rays,
        "頂点": len(vertices), "面": len(faces), "四角面": sum(len(f)==4 for f in faces),
        "連結部品": len(ref.components(wig.data)), "境界辺": boundary,
        "内側判定の面": sum(inside), "最大めり込み概算_mm": round(max(0,-min(depths))*1000,2),
        "倍率": scale, "平行移動_m": list(target-center*scale), "寸法_mm": [round(x*scale*1000,1) for x in span],
    }
    hide(wig, True)
    if any(inside):
        kept = [face for face, interior in zip(faces, inside) if not interior]
        used = sorted({i for face in kept for i in face})
        index_of = {i: j for j, i in enumerate(used)}
        trimmed = obj_from(f"C候補{index} 内側面除外", [vertices[i] for i in used],
                           [[index_of[i] for i in face] for face in kept])
        draw("内側面除外", index, close, (0,0,1.455), .365)
        hide(trimmed, True)
    pairs.append(wig)

hide(pairs[0], False)
shade.color_type = "SINGLE"
ref.shoot(camera, out / "素体と候補1.png", 0, 0, (0,0,1.36), .62)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(out / "髪の候補_素体に載せた版.blend"), compress=True)
with (out / "形状計測.json").open("x") as stream:
    json.dump(metrics, stream, ensure_ascii=False, indent=2)

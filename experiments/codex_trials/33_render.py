"""Read an original FBX/GLB in Blender and render normalized orthographic views."""
import json
import sys
from pathlib import Path

import bpy
from mathutils import Vector

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root.parent / "vtuber-shiro-orange/scripts"))
from lib import shoot

VIEWS = (("正面", 0, 0), ("後ろ", 180, 0), ("左", 90, 0),
         ("右", -90, 0), ("斜め45度", 45, 0), ("見上げ", 0, -35))


def components(mesh):
    parents = list(range(len(mesh.vertices)))

    def root_of(index):
        while index != parents[index]:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    for edge in mesh.edges:
        a, b = edge.vertices
        parents[root_of(a)] = root_of(b)
    sizes = {}
    for index in range(len(parents)):
        root = root_of(index)
        sizes[root] = sizes.get(root, 0) + 1
    return list(sizes.values())


def main(model, out, yaw=0):
    out.mkdir(parents=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    if model.suffix.lower() == ".fbx":
        bpy.ops.import_scene.fbx(filepath=str(model))
    else:
        bpy.ops.import_scene.gltf(filepath=str(model))
    meshes = [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]
    points = [obj.matrix_world @ vertex.co for obj in meshes for vertex in obj.data.vertices]
    low = Vector(tuple(min(point[axis] for point in points) for axis in range(3)))
    high = Vector(tuple(max(point[axis] for point in points) for axis in range(3)))
    center = (high + low) / 2
    base = Vector((center.x, center.y, low.z))
    height = high.z - low.z
    sizes = [size for obj in meshes for size in components(obj.data)]
    metrics = {
        "ファイル": str(model), "頂点数": sum(len(obj.data.vertices) for obj in meshes),
        "面数": sum(len(obj.data.polygons) for obj in meshes),
        "四角面": sum(face.loop_total == 4 for obj in meshes for face in obj.data.polygons),
        "連結部品": len(sizes), "部品別頂点数": sorted(sizes, reverse=True),
        "元寸法": list(high - low), "正面の回転度": yaw,
    }
    with (out / "形状.json").open("x") as stream:
        json.dump(metrics, stream, ensure_ascii=False, indent=2)
    transforms = {obj: obj.matrix_world.copy() for obj in meshes}
    for obj, transform in transforms.items():
        transform.translation -= base
        transform.translation /= height
        obj.parent = None
        obj.matrix_world = transform
        obj.scale /= height
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    shading = scene.display.shading
    shading.light = "STUDIO"
    shading.color_type = "SINGLE"
    shading.single_color = (0.56, 0.56, 0.56)
    shading.show_cavity = True
    shading.show_shadows = True
    shading.background_type = "WORLD"
    scene.render.film_transparent = True
    scene.render.resolution_x = scene.render.resolution_y = 1000
    scene.render.resolution_percentage = 100
    bpy.ops.object.camera_add()
    camera = bpy.context.object
    camera.data.type = "ORTHO"
    scene.camera = camera
    for label, angle, pitch in VIEWS:
        shoot(camera, out / f"{label}.png", yaw=angle + yaw, pitch=pitch,
              target=(0, 0, .5), scale=max(1.14, 1.08 * (high.x-low.x)/height, 1.08 * (high.y-low.y)/height))
if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:]
    main(Path(args[0]), Path(args[1]), float(args[2]) if len(args) > 2 else 0)

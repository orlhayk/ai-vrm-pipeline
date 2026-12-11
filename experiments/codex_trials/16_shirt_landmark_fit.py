"""Fit isolated shirts to the A-pose body and report the static acceptance gate."""
import json
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector
from mathutils.bvhtree import BVHTree

root = Path('out/16_服の作り直し')
output = root / '19_目印合わせ_再計測'
output.mkdir()
scene = bpy.context.scene
rig = bpy.data.objects['人型骨']
body = bpy.data.objects['旧H1・F06 ＋ B-A_2']
evaluated = body.evaluated_get(bpy.context.evaluated_depsgraph_get())
body_points = [evaluated.matrix_world @ v.co for v in evaluated.data.vertices]
body_faces = [tuple(p.vertices) for p in evaluated.data.polygons]
body_tree = BVHTree.FromPolygons(body_points, body_faces)
arms = {
    sign: [rig.matrix_world @ rig.pose.bones[f'{name}.{side}'].head
           for name in ('upper_arm', 'lower_arm', 'hand')]
    for sign, side in ((-1, 'R'), (1, 'L'))
}
neck = rig.matrix_world @ rig.pose.bones['neck'].head
waist_z = 1.092

def midpoint(points):
    return Vector((np.quantile(points, .10, axis=0) + np.quantile(points, .90, axis=0)) / 2)

def section(points, sign, x, band):
    return midpoint(points[np.abs(sign * points[:, 0] - x) < band])

def smooth(value):
    value = min(1, max(0, value))
    return value * value * (3 - 2 * value)

def overlap_metrics(points, faces):
    tree = BVHTree.FromPolygons(points, faces)
    hits = tree.overlap(body_tree)
    locations = {}
    for index in {shirt for shirt, _ in hits}:
        center = sum((points[v] for v in faces[index]), Vector()) / len(faces[index])
        region = ('右袖' if center.x < 0 else '左袖') if abs(center.x) > .17 else '身ごろ・襟'
        locations[region] = locations.get(region, 0) + 1
    gaps = []
    missing = 0
    for arm in arms.values():
        for start, end in zip(arm, arm[1:]):
            cross = (end - start).normalized().cross(Vector((0, 1, 0))).normalized()
            for fraction in (.15, .3, .5, .7, .85):
                for angle in np.linspace(0, 2 * math.pi, 16, endpoint=False):
                    ray = math.cos(angle) * cross + math.sin(angle) * Vector((0, 1, 0))
                    p = start.lerp(end, fraction)
                    skin = body_tree.ray_cast(p, ray, .15)[3]
                    cloth = tree.ray_cast(p, ray, .15)[3]
                    if skin is None or cloth is None:
                        missing += 1
                    else:
                        gaps.append(1000 * (cloth - skin))
    return dict(交差体面=len({skin for _, skin in hits}), 交差服面部位=locations,
                腕最小mm=min(gaps) if gaps else None, 欠測方向=missing, 有効方向=len(gaps))

models = []
for index in range(1, 5):
    path = root / '18_板と箱を外した候補' / f'シャツ_{index}.blend'
    with bpy.data.libraries.load(str(path)) as (source, target):
        target.objects = [name for name in source.objects if not name.startswith('Camera')]
    shirt = next(o for o in target.objects if o.type == 'MESH')
    points = np.array([tuple(shirt.matrix_world @ v.co) for v in shirt.data.vertices])
    top = points[(abs(points[:, 0]) < .075) & (points[:, 2] > points[:, 2].max() - .014)]
    collar = midpoint(top)
    hem = float(points[abs(points[:, 0]) < .12, 2].min())
    source_arms = {}
    for sign in arms:
        cuff = (sign * points[:, 0]).max()
        source_arms[sign] = [section(points, sign, x, band) for x, band in
                             ((.153, .012), (.153 + (cuff - .173) * .62, .015), (cuff - .025, .012))]
    shoulder_width = source_arms[1][0].x - source_arms[-1][0].x
    chest_depth = np.ptp(points[(abs(points[:, 0]) < .10) &
                               (abs(points[:, 2] - (collar.z + hem) / 2) < .012), 1])
    body_chest_y = [v.y for v in body_points if abs(v.x) < .10 and abs(v.z - 1.23) < .012]
    scale = Vector(((arms[1][0].x - arms[-1][0].x) / shoulder_width,
                    (max(body_chest_y) - min(body_chest_y) + .012) / chest_depth,
                    (neck.z - waist_z) / (collar.z - hem)))
    offset = neck - Vector(tuple(collar[i] * scale[i] for i in range(3)))
    def place(v):
        return Vector(tuple(v[i] * scale[i] + offset[i] for i in range(3)))
    transformed = {sign: list(map(place, limb)) for sign, limb in source_arms.items()}
    rotations = {}
    rank_angles = []
    axial_scale = {}
    for sign, arm in arms.items():
        rotations[sign] = []
        axial_scale[sign] = []
        for a, b, c, d, raw_a, raw_b in zip(transformed[sign], transformed[sign][1:],
                                           arm, arm[1:], source_arms[sign], source_arms[sign][1:]):
            rotation = (b-a).rotation_difference(d-c)
            rotations[sign].append(rotation)
            axial_scale[sign].append((d-c).length / (b-a).length)
            rank_angles.append((raw_b-raw_a).angle(d-c))
    rank = sum(abs(math.log(v)) for v in scale) + sum(rank_angles)
    models.append((rank, index, shirt, points, list(map(place, points)), transformed,
                   rotations, axial_scale, scale, offset))

summary = {}
for rank, index, shirt, original, placed, source_arms, rotations, axial_scale, scale, offset in sorted(models):
    faces = [tuple(p.vertices) for p in shirt.data.polygons]
    aligned = []
    for raw, p in zip(original, placed):
        sign = 1 if raw[0] >= 0 else -1
        source = source_arms[sign]
        target = arms[sign]
        mapped = []
        for j in range(2):
            axis = (source[j+1]-source[j]).normalized()
            delta = p-source[j]
            stretch = delta.dot(axis) * (axial_scale[sign][j] - 1)
            mapped.append(target[j] + rotations[sign][j] @ (delta + stretch * axis))
        elbow_blend = smooth((abs(raw[0] * scale.x) - (abs(source[1].x-offset.x) - .038)) / .076)
        shoulder_blend = smooth((abs(raw[0]) - .115) / .105)
        aligned.append(p.lerp(mapped[0].lerp(mapped[1], elbow_blend), shoulder_blend))
    hem_depth = min(p.z for p in aligned)
    hem_extension = max(0, hem_depth - (waist_z - .030))
    aligned = [p - Vector((0, 0, hem_extension * smooth((hem_depth + .075 - p.z) / .075)))
               if abs(raw[0]) < .15 else p for raw, p in zip(original, aligned)]
    entry = dict(順位値=rank, 胴倍率=list(scale), 平行移動mm=[1000*v for v in offset],
                 袖角度={s:[math.degrees(q.angle) for q in qs] for s, qs in rotations.items()},
                 袖軸倍率=axial_scale, 裾延長mm=1000*hem_extension,
                 袖目印配置後m={s:[list(v) for v in limb] for s, limb in source_arms.items()},
                 袖位置最大移動mm=1000*max((a-b).length for a,b in zip(aligned,placed)),
                 押し出し前=overlap_metrics(aligned, faces), 試行=[])
    summary[index] = entry
    for clearance in (.003, .004, .005):
        push = {}
        for i, p in enumerate(aligned):
            near, normal, _, _ = body_tree.find_nearest(p)
            if (p-near).dot(normal) < -1e-6:
                push[i] = near + clearance * normal - p
        neighbors = {i: [] for i in push}
        for edge in shirt.data.edges:
            a, b = edge.vertices
            if a in push and b in push:
                neighbors[a].append(b)
                neighbors[b].append(a)
        result = [point.copy() for point in aligned]
        for i, movement in push.items():
            near, normal, _, _ = body_tree.find_nearest(aligned[i])
            adjacent = neighbors[i]
            average = sum((push[j] for j in adjacent), Vector()) / len(adjacent) if adjacent else movement
            tangent = average - movement
            tangent -= normal * tangent.dot(normal)
            result[i] += movement + .25 * tangent
        metrics = overlap_metrics(result, faces)
        entry['試行'].append(dict(目標mm=clearance*1000, 押し出し頂点=len(push),
                              最大mm=1000*max(((a-b).length for a,b in zip(result,aligned)), default=0),
                              **metrics))
        if not metrics['交差体面'] and not metrics['欠測方向'] and metrics['腕最小mm'] >= 1:
            break
    for vertex, p in zip(shirt.data.vertices, result):
        vertex.co = shirt.matrix_world.inverted() @ p
    shirt.data.update()
    scene.collection.objects.link(shirt)
    for obj in scene.objects:
        obj.hide_render = obj not in (shirt, body)
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.color_type = 'OBJECT'
    scene.display.shading.show_cavity = True
    body.color = (.87,.56,.49,1)
    shirt.color = (.60,.65,.72,1)
    scene.render.resolution_x = scene.render.resolution_y = 700
    scene.render.resolution_percentage = 100
    if scene.camera is None:
        bpy.ops.object.camera_add()
        scene.camera = bpy.context.object
    camera = scene.camera
    camera.data.type = 'ORTHO'
    camera.data.ortho_scale = 1.08
    center = Vector((0, 0, 1.22))
    for label, direction in [('正面',(0,-1,0)), ('斜め',(1,-1,0)), ('横',(1,0,0)), ('背面',(0,1,0))]:
        camera.location = center + 3*Vector(direction)
        camera.rotation_euler = (center-camera.location).to_track_quat('-Z','Y').to_euler()
        scene.render.image_settings.file_format = 'PNG'
        scene.render.filepath = str(output / f'候補{index}_{label}.png')
        bpy.ops.render.render(write_still=True)
    scene.collection.objects.unlink(shirt)
with (output / '計測.json').open('x') as stream:
    json.dump(summary, stream, ensure_ascii=False, indent=2)

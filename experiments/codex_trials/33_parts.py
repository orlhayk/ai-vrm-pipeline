"""Inspect small topological islands without equating GLB seams with detached parts."""
import json
import sys

import bpy

filepath = sys.argv[sys.argv.index("--") + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=filepath)
for obj in bpy.context.scene.objects:
    if obj.type != "MESH":
        continue
    mesh = obj.data
    adjacency = [[] for _ in mesh.vertices]
    for edge in mesh.edges:
        a, b = edge.vertices
        adjacency[a].append(b)
        adjacency[b].append(a)
    remaining = set(range(len(adjacency)))
    whole = [obj.matrix_world @ v.co for v in mesh.vertices]
    low = [min(v[a] for v in whole) for a in range(3)]
    high = [max(v[a] for v in whole) for a in range(3)]
    while remaining:
        batch = [remaining.pop()]
        for index in batch:
            for neighbor in adjacency[index]:
                if neighbor in remaining:
                    remaining.remove(neighbor)
                    batch.append(neighbor)
        coords = [whole[i] for i in batch]
        extent = [max(v[a] for v in coords) - min(v[a] for v in coords) for a in range(3)]
        center = [sum(v[a] for v in coords) / len(coords) for a in range(3)]
        norm = [(c - l) / (h - l) if h > l else 0 for c, l, h in zip(center, low, high)]
        if len(batch) < 100 and norm[1] > .70 and norm[2] > .45:
            print(json.dumps([obj.name, min(batch), len(batch), norm, extent]))

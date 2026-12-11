"""Blender 5.2 background script for the supplied candidate 78.

Run with -b kouho6_78_astra_in.blend --python-exit-code 1 --python 78_astra_hood.py.
To render a previously saved result, use -b kouho6_78_astra.blend instead.
All new files go next to this script. Existing deliverables are protected.
"""
import hashlib
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import bpy
import numpy as np
from mathutils import Vector

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "kouho6_78_astra_in.blend"
RESULT = ROOT / "kouho6_78_astra.blend"
INPUT_HASH = "bc701ba3da4b947e3dd0998566ae495d7fda0d09d2643c5a7c99349b194afb20"
POSITION_HASH = "0a6d2f74a1b0c57f357285d1c3cbafe3c8804d5bedf3f4c88952923d776142fa"
VIEWS = {"side": (1, 0, 0), "back34": (.76, .85, .14)}


def smoothstep(value):
    t = np.clip(value, 0, 1)
    return t * t * (3 - 2 * t)


def rounded_rim(world):
    """Compress the protruding quadrant into an ellipse in the side elevation."""
    x, y, z = world.T
    dy = y - .106
    dz = z - 1.267
    radius = np.hypot(dy / .052, dz / .051)
    excess = np.maximum(radius - .63, 0)
    # Positive slope throughout preserves the ordering of inner and outer layers.
    new_radius = radius - excess + .82 * .43 * (-np.expm1(-excess / .43)) + .18 * excess
    weight = (smoothstep((y - .096) / .028) * smoothstep((z - 1.248) / .031)
              * smoothstep((.110 - np.abs(x)) / .025))
    scale = weight * (new_radius / np.maximum(radius, 1e-8) - 1)
    result = world.copy()
    result[:, 1] += dy * scale
    turn_down = .010 * weight * smoothstep((y - .110) / .065) * smoothstep((z - 1.268) / .048)
    result[:, 2] += dz * scale - turn_down
    return result


def positions(mesh):
    coords = np.empty(len(mesh.vertices) * 3, dtype='<f4')
    mesh.vertices.foreach_get("co", coords)
    return coords.reshape(-1, 3)


def verify_positions(coords):
    if hashlib.sha256(coords.tobytes()).hexdigest() != POSITION_HASH:
        raise ValueError("Unexpected hood coordinates")


def render_views():
    scene = bpy.context.scene
    camera_data = bpy.data.cameras.new("78 hood inspection")
    camera = bpy.data.objects.new(camera_data.name, camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    camera_data.type = 'ORTHO'
    camera_data.ortho_scale = .92
    camera_data.clip_start = .02
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.resolution_x = 1120
    scene.render.resolution_y = 1280
    scene.render.resolution_percentage = 100
    scene.render.pixel_aspect_x = scene.render.pixel_aspect_y = 1
    scene.render.use_border = False
    for option in ('use_sequencer', 'use_compositing'):
        if hasattr(scene.render, option):
            setattr(scene.render, option, False)
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGBA'
    scene.render.film_transparent = True
    target = Vector((0, .01, 1.261))
    with TemporaryDirectory(prefix=".78_render_", dir=ROOT) as stage:
        for name, xyz in VIEWS.items():
            dest = ROOT / f"78_astra_{name}.png"
            if dest.exists():
                print("Keeping existing image", dest.name)
                continue
            direction = Vector(xyz).normalized()
            camera.location = target + 2 * direction
            camera.rotation_euler = (-direction).to_track_quat('-Z', 'Y').to_euler()
            temp = Path(stage) / dest.name
            scene.render.filepath = str(temp)
            bpy.ops.render.render(write_still=True)
            os.link(temp, dest)


def main():
    opened = Path(bpy.data.filepath).resolve()
    if opened not in {SOURCE, RESULT}:
        raise ValueError("Open the supplied input or the saved result")
    hood = bpy.data.objects["パーカー候補3"]
    mesh = hood.data
    assert hood.modifiers["輪郭線"].type == 'SOLIDIFY'
    local = positions(mesh)
    if opened == SOURCE:
        if hashlib.sha256(SOURCE.read_bytes()).hexdigest() != INPUT_HASH:
            raise ValueError("Input blend differs from the measured source")
        matrix = np.array(hood.matrix_world, dtype=float)
        assert np.array_equal(matrix[:3, :3], np.eye(3))
        assert mesh.users == 1 and mesh.shape_keys is None
        offset = matrix[:3, 3]
        after = (rounded_rim(local + offset) - offset).astype('<f4')
        verify_positions(after)
        delta = np.linalg.norm(after.astype(float) - local, axis=1)
        print(f"Moved {np.count_nonzero(delta)} vertices, max {delta.max()*1000:.3f} mm")
        mesh.vertices.foreach_set("co", after.ravel())
        mesh.update()
        bpy.context.view_layer.update()
        if not RESULT.exists():
            with TemporaryDirectory(prefix=".78_save_", dir=ROOT) as stage:
                temporary = Path(stage) / RESULT.name
                bpy.ops.wm.save_as_mainfile(filepath=str(temporary), copy=True, relative_remap=False)
                os.link(temporary, RESULT)
    verify_positions(positions(mesh))
    render_views()


if __name__ == "__main__":
    main()

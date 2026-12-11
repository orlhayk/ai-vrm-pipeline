import bpy, json, struct, sys
from pathlib import Path
from mathutils import Vector

def vrm_json(path):
    with path.open('rb') as stream:
        _, version, _, size, kind = struct.unpack('<4s4I', stream.read(20))
        assert version == 2 and kind == 0x4e4f534a
        return json.loads(stream.read(size))

root = Path(__file__).resolve().parents[1]
sources = [
    ('A', root/'refs/vroid_見本/AvatarSample_A.vrm'),
    ('Twist', root/'refs/vroid_見本/VRM1_Constraint_Twist_Sample.vrm'),
    ('候補6', next(root.glob('out/12*/候補6_v2_頭と体_依頼12.blend'))),
]
def load(path):
    if path.suffix == '.blend':
        bpy.ops.wm.open_mainfile(filepath=str(path))
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        bpy.ops.import_scene.gltf(filepath=str(path))
    return bpy.context.scene

if __name__ == '__main__':
    for name, path in sources:
        scene = load(path)
        for ob in scene.objects:
            if ob.type == 'MESH' and not ob.hide_render:
                box = [ob.matrix_world @ Vector(v) for v in ob.bound_box]
                print('SCAN', name, ob.name, len(ob.data.vertices), [(round(min(v[i] for v in box),3),round(max(v[i] for v in box),3)) for i in range(3)], [m.name for m in ob.data.materials if m])
            if ob.type == 'ARMATURE':
                print('SCAN ARM',len(ob.data.bones),[(b.name,tuple(ob.matrix_world@b.head_local)) for b in ob.data.bones if any(x in b.name.lower() for x in ('head','neck','shoulder'))])
        if path.suffix == '.vrm':
            data = vrm_json(path)
            print('SCAN EXT',list(data.get('extensions',{})),[(m.get('name'), len(m['primitives'])) for m in data['meshes']])

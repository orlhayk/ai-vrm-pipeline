"""Blender MCP の exec または python3 で実行。保存済みの指定の写しだけを読む。"""
import json
import runpy
from pathlib import Path

ROOT = Path('./work/mcp_workspace/92_astra_export')
lib = runpy.run_path(str(ROOT/'92_blend_read.py'))


def drivers(owner):
    if owner is None or not owner.ptr('adt'):
        return []
    result = []
    for fc in owner.ref('adt').linked('drivers'):
        d = fc.ref('driver')
        variables = {}
        for var in d.linked('variables'):
            if var.integer('num_targets') != 1:
                raise ValueError('未対応の複数ターゲット')
            t = var.sub('targets')
            variables[var.string('name')] = [t.ref('id').sub('id').string('name')[2:], t.cstring('rna_path')]
        result.append(dict(path=fc.cstring('rna_path'), index=fc.integer('array_index'),
                           expression=d.string('expression'), variables=variables))
    return result


def inspect():
    b = lib['Blend']()
    objects = b.ids(b'OB')
    report = {'source': str(lib['SOURCE']), 'objects': {}, 'materials': {}}
    for name in lib['PARTS'] + ['C候補1 髪']:
        ob = objects[name]
        mesh = ob.ref('data')
        keys = mesh.ref('key')
        mats = lib['mesh_materials'](mesh)
        mods = []
        for mod in ob.linked('modifiers', 'modifier'):
            item = {'name':mod.sub('modifier').string('name'), 'type':mod.typ}
            if mod.typ == 'SolidifyModifierData':
                item.update(thickness_m=mod.read('offset','f')[0], offset=mod.read('offset_fac','f')[0],
                            material_offset=mod.integer('mat_ofs'))
            mods.append(item)
        report['objects'][name] = dict(vertices=mesh.integer('totvert'), polygons=mesh.integer('totpoly'),
            keys=[k.string('name') for k in keys.linked('block')] if keys else [],
            key_drivers=drivers(keys), object_drivers=drivers(ob), mesh_drivers=drivers(mesh),
            materials=[m.sub('id').string('name')[2:] for m in mats], modifiers=mods)
        for mat in mats:
            nm = mat.sub('id').string('name')[2:]
            if nm in report['materials']:
                continue
            tree = mat.ref('nodetree')
            nodes = []
            for node in tree.linked('nodes'):
                item = dict(name=node.string('name'),type=node.string('idname'))
                if item['type']=='ShaderNodeTexImage':
                    im = node.ref('id')
                    path = im.string('name')
                    resolved = (lib['SOURCE'].parent / path[2:] if path.startswith('//') else Path(path))
                    item.update(image=im.sub('id').string('name')[2:], path=path,
                                packed=bool(im.sub('packedfiles').ptr('first') or im.ptr('packedfile')),
                                external_available=resolved.is_file())
                nodes.append(item)
            report['materials'][nm] = dict(surface_method_raw=mat.integer('surface_render_method'),
                nodes=nodes, material_drivers=drivers(mat), node_drivers=drivers(tree))
    path = ROOT/'92_実物一覧.json'
    path.write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print('保存データからの部品・材質一覧', path)


inspect()

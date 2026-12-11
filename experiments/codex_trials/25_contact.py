"""最終Blendの立ち姿で実際に交差する三角面の組数を記録する。"""
import json
from pathlib import Path

import bpy
from mathutils.bvhtree import BVHTree

out = Path('out/25_色と不具合の直し')
deps = bpy.context.evaluated_depsgraph_get()

def tree(obj):
    evaluated = obj.evaluated_get(deps)
    mesh = evaluated.data
    mesh.calc_loop_triangles()
    coords = [evaluated.matrix_world @ v.co for v in mesh.vertices]
    return BVHTree.FromPolygons(coords,[list(t.vertices) for t in mesh.loop_triangles],all_triangles=True)

body = tree(bpy.data.objects['旧H1・F06 ＋ B-A_2'])
shirt = tree(bpy.data.objects['依頼20 シャツ候補3'])
hood = tree(bpy.data.objects['依頼23 前開きパーカー'])
hair = [tree(o) for o in bpy.context.scene.objects if o.type=='MESH' and o.name.startswith('tripo_part_') and not o.hide_render]
shoes = [o for o in bpy.context.scene.objects if o.type=='MESH' and 'ローファー' in o.name and not o.hide_render]
counts = {
    '髪×パーカー':sum(len(h.overlap(hood)) for h in hair),
    '髪×シャツ':sum(len(h.overlap(shirt)) for h in hair),
    'シャツ×パーカー':len(shirt.overlap(hood)),
    '表示中の足×靴':{o.name:len(body.overlap(tree(o))) for o in shoes},
    '定義':'最終版の片足荷重時の三角面ペア。足は表示マスク適用後。交差ゼロだけではすき間なしを示さない。'
}
with (out/'交差計測.json').open('x') as f:
    json.dump(counts,f,ensure_ascii=False,indent=2)

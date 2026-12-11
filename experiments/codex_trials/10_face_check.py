"""Compare the face above the join in saved F06 and the new Blend."""
import json
import sys
from pathlib import Path

import bpy
import numpy as np

sys.dont_write_bytecode = True
sys.path.insert(0,str(Path(__file__).resolve().parent))
from assemble_parts_09 import render

reference, joined, output = map(Path,sys.argv[sys.argv.index('--')+1:])
output.mkdir()
poses = {'通常':{},'笑み':{'happy':1},'閉眼笑み':{'closedSmile':1},
         **{k:{k:1} for k in ('lookLeft','lookRight','lookUp','lookDown')}}
snapshots = []
for tag, source, body_name in [('F06',reference,'身体・着せ替え用'),('接合後',joined,'旧H1・F06 ＋ B-A_2')]:
    bpy.ops.wm.open_mainfile(filepath=str(source.resolve()))
    scene=bpy.context.scene
    body=bpy.data.objects[body_name]
    face = [o for o in scene.objects if o.type=='MESH' and
            (o==body or o.name.startswith(('F03 ','F05 ほお','A・'))) and
            (not o.hide_render or o.name.startswith('F03 閉じ目アトラス'))]
    stored={}
    for obj in face:
        if obj == body or not obj.data.shape_keys:
            continue
        stored[obj.name]={key.name:np.array([obj.matrix_world@v.co for v in key.data])
                          for key in obj.data.shape_keys.key_blocks}
    snapshots.append(stored)
    for obj in scene.objects:
        if obj.type=='MESH' and obj not in face and not obj.name.startswith('tripo_part_'):
            obj.hide_render=True
    cheek = bpy.data.objects['F05 ほお 0'].data.materials[0]
    alpha = next(n for n in cheek.node_tree.nodes if n.type=='MATH' and n.operation=='MULTIPLY')
    scene.render.resolution_x=scene.render.resolution_y=1000
    scene.render.resolution_percentage=100
    scene.render.film_transparent=True
    scene.render.image_settings.file_format='PNG'
    scene.camera.data.type='ORTHO'
    for name,values in poses.items():
        for obj in face:
            for key in list(obj.data.shape_keys.key_blocks)[1:] if obj.data.shape_keys else ():
                key.value=values.get(key.name,0)
            if obj.name.startswith('F03 閉じ目アトラス'):
                obj.hide_render=name!='閉眼笑み'
            if obj.name.startswith('F03 貼りまつ毛'):
                obj.hide_render=name=='閉眼笑み'
        alpha.inputs[1].default_value=.22+.32*values.get('happy',0)+.6*values.get('closedSmile',0)
        bpy.context.view_layer.update()
        render(scene.camera,output,f'{tag}_{name}_', [('正面',0,0),('斜め45度',45,0)],(0,0,1.605),.30)
a,b=snapshots
result={key:max(float(np.linalg.norm(a[n][key]-b[n][key],axis=1).max()*1000)
                for n in a.keys() & b.keys() if key in a[n] and key in b[n])
        for key in {k for n in a.keys() & b.keys() for k in a[n].keys() & b[n].keys()}}
(output/'部品100%差mm.json').write_text(json.dumps(result,ensure_ascii=False,indent=2))

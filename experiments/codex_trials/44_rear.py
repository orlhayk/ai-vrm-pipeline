"""Probe the remaining dark vertical line from the rear orthographic render."""
import bpy
import json
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from collections import Counter
from pathlib import Path

wig=next(o for o in bpy.context.scene.objects if o.name.startswith("C候補1"))
p=[wig.matrix_world@v.co for v in wig.data.vertices]
faces=[tuple(f.vertices) for f in wig.data.polygons]
tree=BVHTree.FromPolygons(p,faces)
uses=Counter(tuple(sorted((i,j))) for f in faces for i,j in zip(f,f[1:]+f[:1]))
samples=[]
# Picked from the lower dark segment of hair02_1 at 500 px.
for u,v in [(183,158),(185,156),(186,151),(188,148),(191,143),(195,139),(199,135),(178,158),(191,158)]:
    x=(.5-u/500)*.48
    z=1.46+(.5-v/500)*.48
    q,n,i,_=tree.ray_cast(Vector((x,2,z)),Vector((0,-1,0)),4)
    boundary=any(uses[e]==1 for e in uses if e[0] in faces[i] and e[1] in faces[i]) if i is not None else False
    samples.append([u,v,round(q.y*1000,2) if q else None,round(n.y,3) if n else None,boundary])
path=Path(bpy.data.filepath).parent/"後頭の視線.json"
path.write_text(json.dumps(samples,indent=2))

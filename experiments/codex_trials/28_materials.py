import bpy
for m in bpy.data.materials:
    if any(s in m.name for s in ('ベージュ','首色','体の肌','眼球 0')):
        print('MAT',m.name,m.diffuse_color[:],[(n.type,n.label,n.name) for n in m.node_tree.nodes] if m.node_tree else [])

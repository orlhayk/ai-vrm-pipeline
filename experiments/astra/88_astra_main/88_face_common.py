"""依頼87のMCP台本が共用する、86の顔への投影・UV・材質。"""
import json
from pathlib import Path


ROOT = Path('./work/mcp_workspace/88_astra_main')
PXM = 1 / (1024 * 3.0788)
PZM = 1 / (1024 * 2.9124)


def data(path):
    return json.loads(path.read_text())


def image(path):
    import bpy
    pic = bpy.data.images.load(str(path), check_existing=True)
    pic.reload()
    return pic


class Face:
    def __init__(self):
        import bpy, bmesh
        from mathutils.bvhtree import BVHTree
        body = bpy.data.objects['候補6 v3 段1 仕上げ直し']
        mesh = bmesh.new()
        try:
            mesh.from_mesh(body.data)
            mesh.transform(body.matrix_world)
            bmesh.ops.triangulate(mesh, faces=list(mesh.faces))
            mesh.normal_update()
            self.bvh = BVHTree.FromBMesh(mesh)
        finally:
            mesh.free()

    def point(self, u, v, offset):
        from mathutils import Vector
        x = (u / 1024 - 0.49996) / 3.0788
        z = (1 - v / 1024 + 3.7467) / 2.9124
        hit, normal, _, _ = self.bvh.ray_cast(Vector((x,-1,z)), Vector((0,1,0)))
        if hit is None or hit.y > -0.035:
            return None
        return hit + normal * (offset if normal.y < 0 else -offset)


def make_layer(face, name, grid, box, offset, *, extend=False):
    # Grid rows run top to bottom. Mirrored eye columns run from nose to temple.
    import bpy
    x0,y0,x1,y1 = box
    reverse = grid[0][0][0] > grid[0][-1][0]
    verts, uvs, idx, faces = [], [], {}, []
    for j,row in enumerate(grid):
        for i,(x,y) in enumerate(row):
            p = face.point(x,y,offset)
            if p is None and extend and (j,i-3) in idx and (j,i-1) in idx:
                a,b = verts[idx[j,i-3]], verts[idx[j,i-1]]
                p = b + (b-a)*0.3
            if p is None:
                continue
            idx[j,i] = len(verts)
            verts.append(p)
            uvs.append(((x-x0)/(x1-x0), 1-(y-y0)/(y1-y0)))
            corners = [(j-1,i-1),(j,i-1),(j,i),(j-1,i)]
            if all(k in idx for k in corners):
                a,b,c,d = [idx[k] for k in corners]
                # 右の a-c 対角線を保存。左は各三角形の winding のみ反転する。
                faces.extend(((a,c,b),(a,d,c)) if reverse else ((a,b,c),(a,c,d)))
    if not faces:
        raise ValueError(f'{name}: 顔に面を投影できません')
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    uv = mesh.uv_layers.new(name=name+'_UV')
    for loop in mesh.loops:
        uv.data[loop.index].uv = uvs[loop.vertex_index]
    for poly in mesh.polygons:
        poly.use_smooth = True
    ob = bpy.data.objects.new(name+'_作成中', mesh)
    ob.visible_shadow = False
    ob['格子'] = [len(grid),len(grid[0])]
    return ob, idx


def key(face, ob, idx, name, grid, offset, miss=None):
    from mathutils import Vector
    if ob.data.shape_keys is None:
        ob.shape_key_add(name='Basis', from_mix=False).value = 0.0
    block = ob.shape_key_add(name=name, from_mix=False)
    block.value = 0.0
    for (j,i), vi in idx.items():
        p = face.point(*grid[j][i], offset)
        if p is not None:
            block.data[vi].co = p
        elif miss is not None:
            block.data[vi].co += Vector(miss)


def material(ob, path, reference, name):
    # Copy the working 86 material graph, including its normal ramp and alpha handling.
    import bpy
    src = bpy.data.objects[reference].data.materials[0]
    # 前回のドライバーを使い回さず、右の実材質を原型に作る。
    mat = src.copy()
    mat.name = name
    mat['依頼88生成'] = True
    nodes = mat.node_tree.nodes
    tex, = [node for node in nodes if node.type == 'TEX_IMAGE']
    uv, = [node for node in nodes if node.type == 'UVMAP']
    tex.image = image(path)
    uv.uv_map = ob.data.uv_layers.active.name
    ob.data.materials.append(mat)


def install(layers, collection_name):
    # Swap only after all new geometry, keys and textures have been prepared.
    import bpy
    col = bpy.data.collections.get(collection_name)
    if col is None:
        col = bpy.data.collections.new(collection_name)
    if col.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(col)
    for name, ob in layers:
        old = bpy.data.objects.get(name)
        if old is not None:
            old_mesh = old.data
            old_mats = list(old_mesh.materials)
            bpy.data.objects.remove(old, do_unlink=True)
            if old_mesh.users == 0:
                bpy.data.meshes.remove(old_mesh)
            for mat in old_mats:
                if mat and mat.users == 0 and mat.get('依頼88生成'):
                    bpy.data.materials.remove(mat)
        ob.name = name
        ob.data.name = name
        col.objects.link(ob)


def use_clean_face():
    import bpy
    mat = bpy.data.materials['色_肌_顔']
    tex = mat.node_tree.nodes['貼り_tex']
    clean = image(ROOT / '入力' / 'face_paste_front_noeyeRL.png')
    if tex.image and tex.image != clean and '依頼87の前の顔画像' not in mat:
        mat['依頼87の前の顔画像'] = tex.image.name
    tex.image = clean


def left_grids(curve, closed_line):
    from bisect import bisect_right
    top, bottom = [[(float(x), y) for x,y in sorted(curve[k].items(), key=lambda item: float(item[0]))]
                   for k in ('top','bot')]
    closed = [tuple(p) for p in closed_line]

    def at(table, x):
        i = bisect_right(table, (x, float('inf')))
        if i == 0 or i == len(table):
            return table[0 if i == 0 else -1][1]
        (a,ya),(b,yb) = table[i-1:i+1]
        return ya+(yb-ya)*(x-a)/(b-a)

    def series(a,b,step):
        return [a+i*step for i in range(int((b-a)/step)+1)]

    def rect(a,b,t,d,step,dx=0,dy=0):
        # Input coordinates run from nose to temple in the right-eye frame.
        return [[(1024-x+dx,y+dy) for x in series(a,b,step)] for y in series(t,d,step)]

    yt,yb = curve['box'][1]+1,curve['box'][3]-1
    def lid_rows(x, blink):
        t = at(top,x)
        b = max(t,at(bottom,x))
        c = min(b,max(t,at(closed,x)))
        rows = []
        for j in range(19):
            y = yt+(t-yt)*j/18
            d = t-y
            w = max(0,min(1,1-(d-22)/max(1,t-yt-22)))
            w *= w*(3-2*w)
            shift = c-t+d*0.6 if d <= 22 else (c-t+22*0.6)*w
            rows.append((x,y+shift*blink))
        for j in range(1,9):
            y = t+(b-t)*j/8
            rows.append((x,y+(c-y)*blink))
        for j in range(1,9):
            y = b+(yb-b)*j/8
            w = max(0,1-(y-b)/28)
            rows.append((x,y-(b-c)*w*w*(3-2*w)*blink))
        return rows

    def lid_grid(blink):
        return list(zip(*(lid_rows(1024-x,blink) for x in series(546,785,2))))

    return lid_grid, rect

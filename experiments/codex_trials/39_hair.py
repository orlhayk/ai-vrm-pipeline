"""Extract original scan triangles and compare two scalp settings."""
from pathlib import Path
from collections import Counter, defaultdict
from mathutils.kdtree import KDTree

# Reuse the exact registration and Workbench camera setup from brief 38.
prior_script = Path(__file__).with_name("38_fit.py")
exec(compile(prior_script.read_text().split("metrics = {}")[0], str(prior_script), "exec"))
source = out
out = root / "out/39_髪を素体に載せる"
metrics = {}

def islands(faces):
    adjacent = defaultdict(list)
    for i, face in enumerate(faces):
        for v in face:
            adjacent[v].append(i)
    unseen = set(range(len(faces)))
    while unseen:
        stack = [unseen.pop()]
        component = []
        seen_vertices = set()
        while stack:
            i = stack.pop()
            component.append(i)
            for v in faces[i]:
                if v not in seen_vertices:
                    seen_vertices.add(v)
                    for j in adjacent[v]:
                        if j in unseen:
                            unseen.remove(j)
                            stack.append(j)
        yield component

def mesh_object(name, points, faces, material):
    used = sorted({i for f in faces for i in f})
    remap = {v:i for i,v in enumerate(used)}
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points[used].tolist(), [], [[remap[v] for v in f] for f in faces])
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    scene.collection.objects.link(obj)
    mesh.materials.append(material)
    for poly in mesh.polygons:
        poly.use_smooth = True
    return obj, used

dark = bpy.data.materials.new("頭皮の撮影用灰")
dark.diffuse_color = (.38,.38,.38,1)
cap_faces = []
body_coords = np.array([list(v) for v in base])
normals = (body.matrix_world.to_3x3().inverted().transposed())
cap_points = np.array([list(p + .0015*(normals @ v.normal).normalized())
                       for p,v in zip(base,body.data.vertices)])
def inside_hairline(p):
    x,y,z = p
    return z > np.interp(y, [-.10,-.035,0,.06,.12], [1.535,1.515,1.459,1.39,1.39])
for poly in body.data.polygons:
    if all(inside_hairline(base[i]) for i in poly.vertices):
        cap_faces.append(list(poly.vertices))
cap, _ = mesh_object("頭皮の帽子 1.5mm", cap_points, cap_faces, palette["灰"])
body.color = (.56,.56,.56,1)
cap.color = dark.diffuse_color
shade.color_type = "OBJECT"
bpy.context.preferences.filepaths.save_version = 0

for index in (1,4):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(source/"tripo"/f"髪_{index}.glb"))
    imported = sorted(set(bpy.data.objects)-before, key=lambda o:o.name)
    points, faces = [], []
    for obj in imported:
        if obj.type == "MESH":
            start = len(points)
            points.extend(list(obj.matrix_world @ v.co) for v in obj.data.vertices)
            faces.extend([start+i for i in f.vertices] for f in obj.data.polygons)
    for obj in reversed(imported):
        bpy.data.objects.remove(obj,do_unlink=True)
    aligned, transform = fit(np.array(points))
    centers = np.array([aligned[f].mean(axis=0) for f in faces])
    def skin_candidate(p):
        x,y,z = p
        if 1.402 < z < 1.437 and .037 < abs(x) < .087 and y < -.046:
            return True
        if z < 1.367 and abs(x) < .043 and y < .068:
            return True
        if z < 1.31:
            return True
        hit = surface.find_nearest(Vector(p))
        gap = signed(p, hit)
        if z < 1.389 and abs(x) < .045 and y < .040:
            return True
        if z < 1.447 and -.044 < y < .038 and abs(x)<.058 and gap < .009:
            return True
        if y > .018 or z >= 1.52:
            return False
        side = abs(x)
        # The front outline rises into the temples. Protect forward fringe
        # tips where a frontal ray finds clear separation from the base.
        if y < -.024 and side < .070:
            height = np.interp(side,[0,.043,.070],[1.456,1.463,1.418])
            front, _, _, _ = surface.ray_cast(Vector((x,-.4,z)),Vector((0,1,0)))
            in_front = front is not None and front.y-y > .025
            return z < height and not (z > 1.426 and in_front)
        return side < .079 and z < 1.438 and gap < .009
    skin = [skin_candidate(p) for p in centers]
    extracted = []
    scan_islands = list(islands(faces))
    for island in scan_islands:
        if not any(skin[i] for i in island):
            extracted.extend(faces[i] for i in island)
        else:
            extracted.extend(faces[i] for i in island if not skin[i])
    hair, used = mesh_object(f"候補{index} 髪", aligned, extracted, palette["灰"])
    hair.color = (.56,.56,.56,1)
    positions = aligned[used]
    def clearances():
        return np.array([signed(v.co,surface.find_nearest(v.co)) for v in hair.data.vertices])
    depths = clearances()
    moved = []
    for v,depth in zip(hair.data.vertices,depths):
        if depth < -.003:
            hit = surface.find_nearest(v.co)
            delta = hit[0] + hit[1]*.001 - v.co
            v.co += delta
            moved.append(delta.length*1000)
    after = clearances()
    group_names = ("前髪","左の横髪","右の横髪","後ろ髪","アホ毛")
    groups = {name: [] for name in group_names}
    for v in hair.data.vertices:
        x,y,z = v.co
        name = ("アホ毛" if z>1.595 else "後ろ髪" if y>.026 else
                "左の横髪" if x>.063 else "右の横髪" if x<-.063 else "前髪")
        groups[name].append(v.index)
    for name, ids in groups.items():
        hair.vertex_groups.new(name=name).add(ids,1,"REPLACE")
    tuft = set(groups["アホ毛"])
    scalp_vertices = [v for v in hair.data.vertices if v.index not in tuft]
    tree = KDTree(len(scalp_vertices))
    for v in scalp_vertices:
        tree.insert(v.co, v.index)
    tree.balance()
    edge_counts = Counter(tuple(sorted(e)) for p in hair.data.polygons for e in p.edge_keys)
    boundary = [list((hair.data.vertices[a].co+hair.data.vertices[b].co)/2)
                for (a,b),n in edge_counts.items() if n==1]
    connected = any((a in tuft)!=(b in tuft) for a,b in edge_counts)
    back = positions[positions[:,1]>.025]
    head = body_coords[body_coords[:,2]>1.39]
    deviation = max((body.matrix_world@v.co-p).length for v,p in zip(body.data.vertices,base))
    metrics[str(index)] = dict(位置合わせ=transform, 頂点=len(used), 面=len(extracted),
        元の島=len(scan_islands), 島=len(list(islands(extracted))), 肌候補として除いた面=len(faces)-len(extracted),
        裏面として除いた面=0, 境界辺=len(boundary), 境界辺中点_m=boundary,
        めり込み_mm_前後=[max(0.,-float(a.min())*1000) for a in (depths,after)],
        浮き最大_mm=max(0.,float(after.max())*1000), 動かした頂点=len(moved),
        頂点移動_mm_最大中央値=[max(moved,default=0),median(moved) if moved else 0],
        横幅比=float(np.ptp(positions[:,0])/np.ptp(head[:,0])),
        えり足_mm=max(0.,float((1.335-back[:,2].min())*1000)),
        前髪の目への重なり比=None, 素体最大ずれ_mm=deviation*1000,
        アホ毛グループが他の頂点と接続=connected,
        アホ毛グループ最近傍_mm=(0 if connected else
            min((tree.find(hair.data.vertices[i].co)[2]*1000 for i in tuft),default=None)),
        頂点グループ={n:len(g) for n,g in groups.items()})
    (out/"計測.json").write_text(json.dumps(metrics,ensure_ascii=False,indent=2))
    cap.hide_set(True)
    cap.hide_render = True
    bpy.ops.wm.save_as_mainfile(filepath=str(out/f"候補6_v3_素体と髪_候補{index}.blend"),compress=True)
    folder = out/"frames"/str(index)
    head_faces = [list(poly.vertices) for poly in body.data.polygons
                  if all(base[i].z > 1.34 for i in poly.vertices)]
    head_render, _ = mesh_object("輪郭撮影用の頭", body_coords, head_faces, palette["灰"])
    head_render.color = body.color
    body.hide_render = True
    for view,yaw in (("正面",0),("右",-90),("後ろ",180)):
        frame(folder/"頭と髪",view,yaw,0)
    bpy.data.objects.remove(head_render,do_unlink=True)
    for mode in ("なし","あり","髪だけ"):
        body.hide_render = mode=="髪だけ"
        cap.hide_render = mode!="あり"
        for view,yaw,pitch in views:
            frame(folder/mode,view,yaw,pitch)
    body.hide_render = False
    cap.hide_render = True
    for view,yaw in (("正面",0),("真横",90)):
        frame(folder/"全身",view,yaw,0,(0,0,.81),1.87)
    for view,yaw,pitch,center in (
            ("生えぎわ",0,15,(0,-.055,1.478)),("もみあげ",60,0,(.06,-.025,1.43)),
            ("耳",90,0,(.07,0,1.42)),("えり足",180,-15,(0,.05,1.36)),
            ("分け目",0,80,(0,0,1.54))):
        for mode in ("なし","あり"):
            cap.hide_render = mode=="なし"
            frame(folder/f"寄り{mode}",view,yaw,pitch,center,.24)
    cap.hide_render = True
    wire = hair.modifiers.new("撮影用ワイヤー","WIREFRAME")
    wire.thickness = .00022
    wire.use_replace = True
    hair.color = (.13,.13,.13,1)
    body.hide_render = True
    for view,yaw in (("正面",0),("後ろ",180),("右",-90)):
        frame(folder/"線",view,yaw,0)
    body.hide_render = False
    bpy.data.objects.remove(hair,do_unlink=True)

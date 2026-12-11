import bpy, json, bmesh, math
from pathlib import Path
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from collections import Counter
from statistics import median
import sys

root = Path(__file__).resolve().parents[1]
out = root/'out/41_髪_候補1_前髪を束で作る'
sys.path.insert(0,str(root.parent/'vtuber-shiro-orange/scripts'))
from lib import shoot
scene = bpy.context.scene
hair = next(o for o in scene.objects if '候補1 髪' == o.name)
cap = next(o for o in scene.objects if '帽子' in o.name)
body = next(o for o in scene.objects if o.type=='MESH' and o not in (hair,cap))
body_start = [v.co.copy() for v in body.data.vertices]
cam = scene.camera
cap.hide_set(False)
cap.hide_render = False
face = BVHTree.FromPolygons([body.matrix_world@v.co for v in body.data.vertices],
                            [list(p.vertices) for p in body.data.polygons])
def render(folder,name,yaw,pitch,center,scale):
    folder.mkdir(parents=True,exist_ok=True)
    shoot(cam,folder/(name+'.png'),yaw,pitch,center,scale)

views = [('正面',0,0),('左',90,0),('右',-90,0),('左斜め',45,0),
         ('右斜め',-45,0),('見上げ',0,-35),('後ろ',180,0),('真上',0,90)]
def capture(stage):
    folder = out/'frames'/stage
    for name,yaw,pitch in views:
        render(folder/'chest',name,yaw,pitch,(0,0,1.43),.51)
    for name,yaw,pitch in views[:6]:
        render(folder/'close',name,yaw,pitch,(0,0,1.455),.345)
    for name,yaw in [('正面',0),('真横',-90)]:
        render(folder/'whole',name,yaw,0,(0,0,.81),1.87)
    body.hide_render = cap.hide_render = True
    for name,yaw,pitch in views:
        render(folder/'hair',name,yaw,pitch,(0,0,1.47),.36)
    meshes = [o for o in scene.objects if o.type=='MESH' and o not in (body,cap)]
    wires = [(o,o.modifiers.new('撮影用','WIREFRAME')) for o in meshes]
    for o,m in wires:
        m.thickness = .00022
    for name,yaw,pitch in [views[i] for i in (0,2,6,7)]:
        render(folder/'wire',name,yaw,pitch,(0,0,1.47),.36)
    for o,m in wires:
        o.modifiers.remove(m)
    body.hide_render = cap.hide_render = False

original_faces = Counter(tuple(sorted(tuple(hair.data.vertices[i].co) for i in p.vertices))
                         for p in hair.data.polygons
                         if all(hair.data.vertices[i].co.y > .026 or
                                hair.data.vertices[i].co.z > 1.595 or
                                abs(hair.data.vertices[i].co.x) > .09 for i in p.vertices))
def pixel(p):
    return (500+p.x/.00032,500+(1.48-p.z)/.00032)

# Trace only the eyelash/skin ledge and cheek/nape remnants on the
# frontal shell. Depth ordering excludes side/back locks behind them.
patches = [
 [(252,629),(315,557),(391,510),(502,512),(598,510),(674,562),(748,629),(770,708),(236,708)],
 [(201,718),(233,711),(283,757),(263,795),(292,849),(275,882),
  (232,854),(213,799)],
 [(787,715),(810,740),(785,815),(751,880),(706,925),(691,903),
  (720,838),(738,785)],
 [(317,914),(392,964),(393,1025),(336,1012)],
 [(661,917),(612,963),(611,1020),(675,1002)]
]
def inside(x,y,poly):
    return sum((a[1]>y)!=(b[1]>y) and
               x < (b[0]-a[0])*(y-a[1])/(b[1]-a[1])+a[0]
               for a,b in zip(poly,poly[1:]+poly[:1])) % 2

bm = bmesh.new()
bm.from_mesh(hair.data)
scan_surface = BVHTree.FromPolygons([v.co for v in hair.data.vertices],
                                    [list(p.vertices) for p in hair.data.polygons])
bm.faces.ensure_lookup_table()
selected = set()
for poly in patches:
    for x in range(min(p[0] for p in poly),max(p[0] for p in poly),3):
        for y in range(min(p[1] for p in poly),max(p[1] for p in poly),3):
            if not inside(x,y,poly):
                continue
            start = Vector(((x-500)*.00032,-1,1.48+(500-y)*.00032))
            hit,normal,index,d = scan_surface.ray_cast(start,Vector((0,1,0)))
            if hit is not None and hit.y < -.026 and abs(hit.x)<.09:
                selected.add(index)

def signed(point):
    hit, normal, _, distance = face.find_nearest(point)
    return distance if (point-hit).dot(normal)>=0 else -distance

def path_point(px, py):
    x, z = (px-500)*.00032, 1.48+(500-py)*.00032
    hit, _, _, _ = face.ray_cast(Vector((x,-1,z)), Vector((0,1,0)))
    if hit is None:
        hit = face.find_nearest(Vector((x,-.085,z)))[0]
    return Vector((x,hit.y,z))

def make_lock(name, group, guides, width, thickness):
    from mathutils.geometry import interpolate_bezier
    guides = list(guides)
    if group == '前髪':
        x,y = guides[0]
        guides[0] = (x + (500-x)*.12,y-82)
    else:
        x,y = guides[0]
        guides[0] = (x + (x-500)*.05,y-66)
    controls = [path_point(x,y) for x,y in guides]
    if group != '前髪':
        # Keep cheek paths away from the abrupt depth jump at the ear rim.
        for i, point in enumerate(controls):
            point.y = -.045 - .016 * math.sin(math.pi*i/(len(controls)-1))
    tangents = [(controls[min(i+1,len(controls)-1)]-controls[max(0,i-1)])/6
                for i in range(len(controls))]
    path = []
    for i in range(len(controls)-1):
        a,b = controls[i:i+2]
        path.extend(interpolate_bezier(a,a+tangents[i],b-tangents[i+1],b,7)[:-1])
    path.append(controls[-1])
    points, faces = [], []
    sides = 12
    for i, center in enumerate(path[:-1]):
        t = i/(len(path)-1)
        tangent = path[i+1]-path[max(0,i-1)]
        across = Vector((-tangent.z,0,tangent.x)).normalized()
        taper = (1-t**2.6)**.85
        for j in range(sides):
            angle = math.tau*j/sides
            point = center+across*(width/2*taper*math.cos(angle))
            if group == '前髪':
                sampled = path_point(500+point.x/.00032,500+(1.48-point.z)/.00032)
                point.y = .70*center.y + .30*sampled.y
            point.y -= .004 + thickness*taper*max(0,math.sin(angle)) + .0007*taper*min(0,math.sin(angle))
            distance = signed(point)
            target = .0036
            for _ in range(5):
                if distance >= target-.00001:
                    break
                point.y -= max(.0002,target-distance)
                distance = signed(point)
            points.append(point)
    tip = path[-1].copy()
    tip.y -= .0045
    if signed(tip)<.0035:
        hit,normal,_,_ = face.find_nearest(tip)
        tip = hit+normal*.0036
    points.append(tip)
    faces.append(tuple(reversed(range(sides))))
    rings = len(path)-1
    for i in range(rings):
        for j in range(sides):
            a,b = i*sides+j,i*sides+(j+1)%sides
            faces.append((a,b,b+sides,a+sides) if i<rings-1 else (a,b,len(points)-1))
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(points,[],faces)
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm,faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(obj)
    obj.color = hair.color
    for material in hair.data.materials:
        mesh.materials.append(material)
    obj.vertex_groups.new(name=group).add(list(range(len(points))),1,'REPLACE')
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    return obj

def central():
    return make_lock('前髪 中央','前髪',[(498,470),(492,512),(496,556),(507,610),(524,668),(558,728)],.019,.005)

if '--one' in sys.argv:
    obj = central()
    hair.hide_render = cap.hide_render = True
    for name,yaw,pitch in [views[i] for i in (0,3,2,5)]:
        render(out/'frames/one',name,yaw,pitch,(0,0,1.455),.345)
    sys.exit()

# Include skin-like layers behind the first ray hit at temples and cheeks.
for polygon in bm.faces:
    if any(v.co.y > .026 or v.co.z > 1.595 or abs(v.co.x) > .09 for v in polygon.verts):
        continue
    center = polygon.calc_center_median()
    x,y = pixel(center)
    if center.y < .006 and y > 689 and 185 < x < 815 and (x < 345 or x > 655):
        distance = signed(center)
        if distance < .010:
            selected.add(polygon.index)
removed = [bm.faces[i] for i in sorted(selected)]
removed_count = len(removed)
bmesh.ops.delete(bm,geom=removed,context='FACES')
# Isolate upper crown holes from the large intentional open scalp rim.
upper = {e for e in bm.edges if e.is_boundary and min(v.co.z for v in e.verts)>1.535}
pending = set(upper)
closed = []
while pending:
    stack = [pending.pop()]
    component = []
    while stack:
        e = stack.pop()
        component.append(e)
        for v in e.verts:
            for connected in v.link_edges:
                if connected in pending:
                    pending.remove(connected)
                    stack.append(connected)
    degree = Counter(v for e in component for v in e.verts)
    if 3 <= len(component) <= 80 and all(n==2 for n in degree.values()) and all(
        sum(e.is_boundary for e in v.link_edges)==2 for v in degree
    ):
        closed.extend(bmesh.ops.holes_fill(bm,edges=component,sides=80)['faces'])
if closed:
    bmesh.ops.recalc_face_normals(bm,faces=closed)
    for f in closed:
        f.smooth = True
boundary = [list((e.verts[0].co+e.verts[1].co)/2) for e in bm.edges if e.is_boundary]
bm.to_mesh(hair.data)
bm.free()


added = [central()]
fringe = [
 [(370,475),(350,518),(330,562),(304,607),(263,656)],
 [(407,458),(380,510),(364,560),(346,603),(316,676)],
 [(441,460),(412,514),(401,556),(389,605),(371,649)],
 [(469,462),(452,513),(444,562),(451,612),(463,697)],
 [(530,466),(544,520),(552,565),(567,615),(600,687)],
 [(560,461),(582,514),(599,561),(621,603),(652,653)],
 [(593,465),(622,516),(649,558),(668,609),(697,680)],
 [(626,476),(655,522),(682,563),(703,608),(737,656)],
]
for i, guides in enumerate(fringe,1):
    added.append(make_lock(f'前髪 {i:02}','前髪',guides,.019 if i%2 else .020,.005))
temple = [
 [(245,613),(239,654),(238,692),(252,731),(286,756)],
 [(223,658),(226,703),(239,752),(257,790),(293,812)],
 [(219,709),(223,748),(236,796),(247,834),(226,867)],
]
for group,mirror in [('右横',False),('左横',True)]:
    for i,guides in enumerate(temple,1):
        pts = [(1000-x,y+5) for x,y in guides] if mirror else guides
        added.append(make_lock(f'{group} {i:02}',group,pts,.014,.005))
prior=json.loads(next((root/'out').glob('39*/計測.json')).read_text())['1']
all_hair=[hair,*added]
deviation=max((a.co-b).length for a,b in zip(body.data.vertices,body_start))
retained = Counter(tuple(sorted(tuple(hair.data.vertices[i].co) for i in p.vertices))
                   for p in hair.data.polygons)
gaps = [signed(v.co)*1000 for o in added for v in o.data.vertices]
stats=dict(
    保護領域の元面=sum(original_faces.values()),
    保護領域の消失面=sum((original_faces-retained).values()),
    保護領域定義='各頂点が後ろ y>26mm、アホ毛 z>1595mm または外側 |x|>90mm',
    目への重なり比=dict(手本='約0.06（外側の毛先3px / 目の高さ50px）',
                       今回='約0.5（正面画像の画面右、x≒675で上縁y≒560・毛先y≒592・目の高さ約60px。上縁は目視推定）'),
    頭頂所見='頭頂付近に実際の開口辺が65本あり、閉じたループを穴埋め。残る暗線が開口・重なり・陰影のどれかは未確定。',

    追加束={o.name:[len(o.data.vertices),len(o.data.polygons)] for o in added},
    前髪の束数=dict(粘土='正面で約7（外はねを除く概数）',手本='正面で約8（外はねを除く概数）',今回=9),
    横の束数=[3,3],
    追加束最大侵入_mm=max(0,-min(gaps)),
    頭頂開口辺_処理前=len(upper),
    境界辺_部位別=dict(Counter('頭頂' if z>1.535 else 'えり足・首周辺' if z<1.35 else
                               '前・顔側' if y<-.026 else '側頭・後頭側' for x,y,z in boundary)),
    素体頂点=len(body.data.vertices),素体最大ずれ_mm=deviation*1000,
    除去面=removed_count,頭頂の閉じた面=len(closed),
    境界辺_前=prior['境界辺'],境界辺_今=len(boundary),境界辺中点_m=boundary,
    追加束全頂点のすき間_mm_最小中央値=[min(gaps),median(gaps)],
    頂点でのめり込み最大_mm=max(0,-1000*min(signed(o.matrix_world@v.co)
                                     for o in all_hair for v in o.data.vertices)),
    髪頂点_前=prior['頂点'],髪面_前=prior['面'],
    髪頂点_今=sum(len(o.data.vertices) for o in all_hair),
    髪面_今=sum(len(o.data.polygons) for o in all_hair))
(out/'計測.json').write_text(json.dumps(stats,ensure_ascii=False,indent=2))
bpy.context.preferences.filepaths.save_version=0
bpy.ops.wm.save_as_mainfile(filepath=str(out/'候補6_v3_素体と髪.blend'),compress=True)
capture('after')
# A separate head-only plate gives a comparable silhouette to the drawing.
verts=[body.matrix_world@v.co for v in body.data.vertices]
headmesh=bpy.data.meshes.new('撮影用頭')
headmesh.from_pydata(verts,[],[list(p.vertices) for p in body.data.polygons
                               if min(verts[i].z for i in p.vertices)>1.319])
head=bpy.data.objects.new('撮影用頭',headmesh)
scene.collection.objects.link(head)
head.color=body.color
body.hide_render=True
for name,yaw in [('正面',0),('右',-90)]:
    render(out/'frames'/'outline',name,yaw,0,(0,0,1.47),.39)

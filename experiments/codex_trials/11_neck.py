"""Background Blender: section-based neck correction and matched evidence."""
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import bmesh
from assemble_parts_09 import bpy, np, Matrix, Vector, coords, triangles, cut, VIEWS, REAR, shoot

out = Path(sys.argv[-1]).resolve()
frames = out / '素材'
frames.mkdir(exist_ok=True)
scene = bpy.context.scene
body = bpy.data.objects['旧H1・F06 ＋ B-A_2']
hair = [o for o in scene.objects if o.name.startswith('tripo_part_')]
parts = [o for o in scene.objects if o.type == 'MESH' and o != body]
mat = body.matrix_world.copy()
inv = mat.inverted()
keys = list(body.data.shape_keys.key_blocks)
original = [np.array([mat @ v.co for v in key.data]) for key in keys]
worlds = {o:o.matrix_world.copy() for o in parts}
levels = np.arange(1429,1473)
frame = np.arange(1.4251,1.466,.002)
pivot = Vector((0, .01, 1.447))

def section(surface, z):
    value = cut(surface,z)
    if value:
        return [*value['center'][:2],value['width'],value['depth']]
    starts, ends = surface, np.roll(surface,-1,axis=1)
    crossing = (starts[:,:,2]<z)!=(ends[:,:,2]<z)
    a,b = starts[crossing],ends[crossing]
    xy = (a+(b-a)*((z-a[:,2])/(b[:,2]-a[:,2]))[:,None])[:,:2]*1000
    lo,hi=xy.min(axis=0),xy.max(axis=0)
    return [*((lo+hi)/2),*(hi-lo)]

def capture():
    surface = triangles(body)
    profile = [section(surface,z/1000) for z in levels]
    line = np.asarray([section(surface,z)[1] for z in frame])
    bend = np.max(abs(np.diff(np.degrees(np.arctan2(np.diff(line),2)))))
    bm = bmesh.new()
    bm.from_mesh(body.data)
    edges = [(mat@e.verts[0].co).z for e in bm.edges if e.is_boundary]
    bins = {'1.429m未満':sum(z<1.429 for z in edges),
            '首1.429〜1.462m':sum(1.429<=z<=1.462 for z in edges),
            '1.462m超':sum(z>1.462 for z in edges)}
    bm.free()
    return dict(断面=profile,折れ度=float(bend),開いた辺=bins,
                全開いた辺=len(edges))

def apply(points):
    for vertices, data in zip([body.data.vertices]+[k.data for k in keys],
                              [points[0]]+points):
        for vertex, point in zip(vertices,data):
            vertex.co = inv @ Vector(point)
    body.data.update()
    bpy.context.view_layer.update()

if '--sections-only' in sys.argv:
    surface=triangles(body)
    (out/'体断面.json').write_text(json.dumps({str(z):[section(surface,(z+i)/1000) for i in range(-20,21)]
      for z in (1210,1020,780)},ensure_ascii=False,default=float))
    sys.exit(0)

before = capture()
grid = np.asarray(before['断面'])
# Blend measured section centers and radii into a straight interpolation
# between untouched sections immediately above and below the join.
low, high = (1443,1458) if out.name=='試行2' else (1435,1461)
a,b = grid[low-levels[0]],grid[high-levels[0]]
fixed = []
for points in original:
    new = points.copy()
    z = points[:,2]*1000
    mask = (z>low)&(z<high)
    zz = z[mask]
    measured = np.stack([np.interp(zz, levels, grid[:,i]) for i in range(4)],axis=1)
    t = (zz-low)/(high-low)
    if out.name=='試行2':
        # Hermite interpolation preserves the slopes at both ends.
        m0=(a-grid[low-levels[0]-1])*(high-low)
        m1=(grid[high-levels[0]+1]-b)*(high-low)
        t=t[:,None]
        target=(2*t**3-3*t*t+1)*a+(t**3-2*t*t+t)*m0+(-2*t**3+3*t*t)*b+(t**3-t*t)*m1
    else:
        target = a+(b-a)*t[:,None]
    weight = 1 if out.name=='試行2' else np.minimum(1,np.minimum((zz-low)/5,(high-zz)/5))[:,None]
    moved = target[:,:2]+(points[mask,:2]*1000-measured[:,:2])*target[:,2:]/measured[:,2:]
    new[mask,:2] += weight*(moved/1000-points[mask,:2])
    fixed.append(new)
apply(fixed)
after = capture()
def save(suffix):
    path = out / ('候補6_v2_頭と体_依頼11'+suffix+'.blend')
    if path.exists():
        raise FileExistsError(path)
    bpy.ops.wm.save_as_mainfile(filepath=str(path))

save('')
top, chin = 1.727,1.470
bottom = float(fixed[0][:,2].min())
factor = (chin-bottom)/(5.25*(top-chin))
center = np.array([0,.01,chin])
scaled = []
for points in fixed:
    t = np.clip((points[:,2]-1.433)/(.037),0,1)
    scaled.append(points+(factor-1)*(points-center)*(t*t*(3-2*t))[:,None])
apply(scaled)
turn = Matrix.Translation(Vector(center)) @ Matrix.Scale(factor,4) @ Matrix.Translation(-Vector(center))
for o,world in worlds.items():
    o.matrix_world = turn @ world
bpy.context.view_layer.update()
adjusted_worlds = {o:o.matrix_world.copy() for o in parts}
adjusted = capture()
save('_頭身合わせ')
measure = dict(断面高さmm=levels.tolist(),前=before,首補正=after,頭身合わせ=adjusted,
               頭頂推定mm=top*1000,あご推定mm=chin*1000,足底mm=bottom*1000,
               頭倍率=factor,頭身前=(top-bottom)/(top-chin),頭身後=6.25)
(out/'計測.json').write_text(json.dumps(measure,ensure_ascii=False,indent=2))
untouched = original[0][:,2]>1.462
deltas = {k.name:float(np.max(np.linalg.norm(a[untouched]-b[untouched],axis=1))*1000)
          for k,a,b in zip(keys,original,fixed)}
face = {}
for obj in parts:
    if obj.data.shape_keys:
        delta = max(float((turn.inverted() @ obj.matrix_world @ v.co - worlds[obj] @ v.co).length)*1000
                    for key in obj.data.shape_keys.key_blocks for v in key.data)
        face[obj.name] = dict(キー=[k.name for k in obj.data.shape_keys.key_blocks],逆拡大最大差mm=delta)
(out/'10_顔が同じか.json').write_text(json.dumps(dict(接合前後の頭部差mm=deltas,
    頭倍率版の顔部品=face,F06再実行=None,同カメラ差=None),ensure_ascii=False,indent=2))

scene.render.engine = 'BLENDER_WORKBENCH'
scene.render.resolution_percentage = 100
scene.render.film_transparent = True
scene.render.image_settings.file_format = 'PNG'
shade = scene.display.shading
shade.light = 'STUDIO'
shade.show_cavity = True
shade.cavity_type = 'WORLD'
shade.single_color = (.65,.65,.65)
shade.show_shadows = True
cam = scene.camera
cam.data.type = 'ORTHO'
def photo(prefix, view, target, scale, size=1024):
    scene.render.resolution_x=scene.render.resolution_y=size
    name,yaw,pitch=view
    shoot(cam,frames/f'{prefix}{name}.png',yaw,pitch,target=target,scale=scale)

for tag, points, transforms in [('前',original,worlds),('後',fixed,worlds),('頭身',scaled,adjusted_worlds)]:
    apply(points)
    for obj,world in transforms.items():
        obj.matrix_world=world
    shade.color_type='SINGLE'
    for hair_obj in hair:
        hair_obj.hide_render=False
    for view in (VIEWS[0],VIEWS[2]):
        photo(tag+'重ね',view,(0,0,.88),2)
    if tag=='頭身':
        continue
    for hair_obj in hair:
        hair_obj.hide_render=True
    for style in ('形','側光'):
        shade.studiolight_rotate_z = 1.4 if style=='側光' else 0
        shade.studio_light = 'paint.sl' if style=='側光' else 'basic.sl'
        for view in (VIEWS[2],VIEWS[4],REAR,VIEWS[0]):
            photo(tag+style,view,(0,.01,1.446),.16)
    for axis,angles,view in [('X',(-20,20),VIEWS[2]),('Y',(-15,15),VIEWS[0]),('Z',(-30,30),REAR)]:
        for angle in angles:
            t=np.clip((points[0][:,2]-1.424)/.042,0,1)
            radians=np.radians(angle*t*t*(3-2*t))
            i,j={'X':(1,2),'Y':(2,0),'Z':(0,1)}[axis]
            moved=[]
            for key in points:
                p=key.copy()
                x,y=key[:,i]-pivot[i], key[:,j]-pivot[j]
                p[:,i]=pivot[i]+x*np.cos(radians)-y*np.sin(radians)
                p[:,j]=pivot[j]+x*np.sin(radians)+y*np.cos(radians)
                moved.append(p)
            apply(moved)
            rotation=Matrix.Translation(pivot) @ Matrix.Rotation(np.radians(angle),4,axis) @ Matrix.Translation(-pivot)
            for obj,world in transforms.items():
                obj.matrix_world=rotation@world
            photo(f'{tag}{axis}{angle:+}',view,(0,.01,1.446),.24)

apply(scaled)
for obj,world in adjusted_worlds.items():
    obj.matrix_world=world
shade.studio_light='basic.sl'
for mode, color in [('形だけ','SINGLE'),('色つき','TEXTURE')]:
    shade.color_type=color
    for tag,show in [('髪あり',True),('髪なし',False)]:
        for obj in hair:
            obj.hide_render=not show
        bpy.context.view_layer.update()
        points=np.concatenate([coords(o) for o in [body]+(hair if show else [])])
        for view in VIEWS:
            name,yaw,pitch=view
            az,el=np.radians([yaw,pitch])
            vertical=np.array([-np.sin(az)*np.sin(el),np.cos(az)*np.sin(el),np.cos(el)])
            if abs(pitch)==90:
                vertical=np.array([0,1,0])
            horizontal=np.array([np.cos(az),np.sin(az),0])
            v,h=points@vertical,points@horizontal
            target=vertical*(v.max()+v.min())/2+horizontal*(h.max()+h.min())/2
            photo(f'06_門_{mode}_{tag}_',view,target,max(np.ptp(v),np.ptp(h))/.90,1600)
        for view in VIEWS[:4]:
            photo(f'上半身{mode}{tag}',view,(0,0,1.56),.52)
for label,view,z in [('胸下',VIEWS[0],1.21),('背腰',VIEWS[3],1.02),('太もも',VIEWS[0],.78)]:
    shade.color_type='SINGLE'
    photo(label,view,(0,0,z),.32)
surface=triangles(body)
(out/'体断面.json').write_text(json.dumps({str(z):[section(surface,(z+i)/1000) for i in range(-20,21)]
  for z in (1210,1020,780)},ensure_ascii=False,default=float))

"""依頼24の原本から、顔の追従・表情合成・衣装を比較する。"""
from pathlib import Path

exec(Path('scripts/24_model.py').read_text().split("\nif not (out/")[0])
old = out
out = Path('out/25_色と不具合の直し')
frames = out/'撮影'
def setup(suffix):
    global rig, scene, camera, hood, shirt, skirt, parts, face, body, garments
    bpy.ops.wm.open_mainfile(filepath=str((old/f'候補6_v2_服と色{suffix}_足調整.blend').resolve()))
    scene = bpy.context.scene
    rig = bpy.data.objects['人型骨']
    hood, shirt, skirt = [bpy.data.objects[n] for n in ('依頼23 前開きパーカー','依頼20 シャツ候補3','依頼23 プリーツスカート')]
    camera = scene.camera
    camera.data.type = 'ORTHO'
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = 'PNG'
    scene.render.engine = 'BLENDER_EEVEE'
    scene.render.film_transparent = False
    scene.eevee.taa_render_samples = 4
    parts = [o for o in objects() if o.data.shape_keys]
    face = [o for o in objects() if o.name.startswith(('A・','F03 ','F05 ')) and not o.hide_get()]
    body = bpy.data.objects['旧H1・F06 ＋ B-A_2']
    garments = [o for o in objects() if o in (hood,shirt,skirt) or '靴下' in o.name or 'ローファー' in o.name]
frames.mkdir(exist_ok=True)
views = {'正面':(0,-1,0),'斜め':(1,-1,0),'横':(1,0,0),'背面':(0,1,0),'斜め後ろ':(1,1,0)}
def photo(name, view='正面', size=640, scale=1.91, z=.87, x=0):
    path = frames/(name+'.png')
    if path.exists():
        return
    target = Vector((x,0,z))
    camera.location = target + 3*Vector(views[view])
    camera.rotation_euler = (target-camera.location).to_track_quat('-Z','Y').to_euler()
    camera.data.ortho_scale = scale
    scene.render.resolution_x = scene.render.resolution_y = size
    scene.render.filepath = str(path.resolve())
    bpy.ops.render.render(write_still=True)

def fix_face():
    for obj in face:
        if not any(m.type=='ARMATURE' for m in obj.modifiers):
            obj.vertex_groups.new(name='head').add(list(range(len(obj.data.vertices))),1,'REPLACE')
            obj.modifiers.new('25 頭骨追従','ARMATURE').object = rig

def expression(values, fixed):
    # 開口の各キーは同じ閉口Basisから展開する。加算で外挿しない。
    if fixed:
        keys = ('aa','ih','ou','ee','oh','openSmile','surprised','happy','cornerLift','closedSmile')
        scale = max(1,sum(values.get(k,0) for k in keys))
        values = {k:v/scale if k in keys else v for k,v in values.items()}
    for obj in parts:
        for key in list(obj.data.shape_keys.key_blocks)[1:]:
            key.value = values.get(key.name,0)
    for i in range(2):
        atlas = bpy.data.objects[f'F03 閉じ目アトラス {i}']
        atlas.hide_render = values.get('closedSmile',0)<.82
        bpy.data.objects[f'F03 貼りまつ毛 {i}'].hide_render = not atlas.hide_render
    bpy.context.view_layer.update()

settings = Path('scripts/F05_motion.py').read_text()
exec(settings[settings.index('poses=['):settings.index('reference =')])
poses = [(t, ({'openSmile':1, **v} if 4.5<=t<=6.32 else {} if t>=6.9 else v), a) for t,v,a in poses]

def movement(i,fixed):
    t = i/8
    standing(True)
    a,b = next((a,b) for a,b in zip(poses,poses[1:]) if a[0]<=t<=b[0])
    mix = (t-a[0])/(b[0]-a[0])
    mix = mix*mix*(3-2*mix)
    values = {k:(1-mix)*a[1].get(k,0)+mix*b[1].get(k,0) for k in a[1].keys()|b[1].keys()}
    phase = t*math.tau/5
    turn('chest',(1,0,0),math.sin(2*phase))
    turn('spine',(0,1,0),-2+1.4*math.sin(phase))
    turn('neck',(0,0,1),a[2]*(1-mix)+b[2]*mix)
    lift = max(0,1-abs(t-4)/.55)
    arm = rig.pose.bones['upper_arm.L']
    arm.rotation_quaternion = Quaternion(arm.bone.matrix_local.to_quaternion().inverted()@Vector((0,1,0)), math.radians(-30*lift)) @ arm.rotation_quaternion
    expression(values,fixed)

def distances():
    deps = bpy.context.evaluated_depsgraph_get()
    obj = body.evaluated_get(deps)
    mesh = obj.data
    coords = [obj.matrix_world@v.co for v in mesh.vertices]
    polys = [tuple(p.vertices) for p in mesh.polygons if all(any(mesh.vertices[i].groups[j].group == body.vertex_groups['head'].index and mesh.vertices[i].groups[j].weight > .999 for j in range(len(mesh.vertices[i].groups))) for i in p.vertices)]
    bvh = BVHTree.FromPolygons(coords,polys)
    result = {}
    for part in face:
        evaluated = part.evaluated_get(deps)
        ds = [bvh.find_nearest(evaluated.matrix_world@v.co)[3]*1000 for v in evaluated.data.vertices]
        if ds:
            result[part.name] = {'min':min(ds),'max':max(ds),'mean':sum(ds)/len(ds)}
    return result

colors = {'シャツ':(243,229,225),'スカート':(224,205,196),'パーカー':(206,169,166),
          '靴下':(250,249,245),'靴':(153,107,93)}
def label(o):
    return 'シャツ' if o==shirt else 'スカート' if o==skirt else 'パーカー' if o==hood else '靴下' if '靴下' in o.name else '靴'

def clothes(smooth, crisp, weak, brighten):
    for o in garments:
        tag = label(o)
        rgb = (colors if brighten else palette)[tag]
        m = material('25 '+tag,rgb)
        ramp = next(n.color_ramp for n in m.node_tree.nodes if n.type=='VALTORGB')
        ramp.elements[0].color = (*(linear(v)*(.84 if weak else .60) for v in rgb),1)
        ramp.elements[1].position = .36
        if crisp:
            ramp.elements[1].position = .23
        o.data.materials.clear()
        o.data.materials.append(m)
        for p in o.data.polygons:
            if smooth:
                p.use_smooth = True

def socks():
    # 足首と同じ面・同じウェイトを使い、既存のずれた重ね面を非表示にする。
    for o in garments:
        if label(o) == '靴下':
            o.hide_render = True
            o.hide_set(True)
    sock = material('25 足首の白い靴下',colors['靴下'])
    ramp = next(n.color_ramp for n in sock.node_tree.nodes if n.type=='VALTORGB')
    ramp.elements[0].color = (*(linear(v)*.86 for v in colors['靴下']),1)
    body.data.materials.append(sock)
    material_index = len(body.data.materials)-1
    for poly in body.data.polygons:
        center = sum((body.data.vertices[i].co for i in poly.vertices), Vector()) / len(poly.vertices)
        z = (body.matrix_world @ center).z
        if .042 < z < .157:
            poly.material_index = material_index

def fingers():
    for bone in rig.pose.bones:
        if bone.name.startswith(('index_','middle_','ring_','little_')):
            angle = 14 if '_intermediate' in bone.name else 12
            turn(bone.name,(0,1,0),angle if bone.name.endswith('.L') else -angle)
    bpy.context.view_layer.update()

setup('')
standing(True)
for view in ('正面','斜め'):
    photo('元_'+view,view,1600)
photo('影_元',size=800,scale=.76,z=1.15)
photo('靴_元','斜め',900,.45,.18)
for view in ('正面','背面'):
    photo('指_元_'+view,view,900,.33,.89,.27)
hood.hide_render = True
photo('えり_元',size=1000,scale=.56,z=1.32)
hood.hide_render = False
motion = {'前':[],'後':[]}
for fixed in (False,True):
    if fixed:
        fix_face()
    for i in range(64):
        movement(i,fixed)
        motion['後' if fixed else '前'].append(distances())
        if i==45:
            photo('口_'+('後' if fixed else '前'),size=1000,scale=.36,z=1.55)
with (out/'01_口の部品が飛ぶ_原因と前後.json').open('x') as f:
    json.dump(motion,f,ensure_ascii=False)

head_test = {}
keys = expressions()
for name,values in [('通常',{}),*((k,{k:1}) for k in keys),('まばたき＋あ',{'blink':1,'aa':1}),('笑み＋あ',{'happy':1,'aa':1})]:
    standing(True)
    expression(values,True)
    baseline = distances()
    error = {}
    for axis,deg in [((1,0,0),30),((1,0,0),-30),((0,0,1),30),((0,0,1),-30),((0,1,0),20),((0,1,0),-20)]:
        turn('head',axis,deg)
        bpy.context.view_layer.update()
        for k,v in distances().items():
            error[k] = max(error.get(k,0),*(abs(v[m]-baseline[k][m]) for m in v))
    head_test[name] = error

standing(True)
expression({},True)
flags = {o.name:[p.use_smooth for p in o.data.polygons] for o in garments}
for tag, settings in [('a',(True,False,False)),('b',(False,True,False)),('c',(False,False,True)),('全部',(True,True,True))]:
    for o in garments:
        for poly, smooth in zip(o.data.polygons, flags[o.name]):
            poly.use_smooth = smooth
    clothes(*settings,False)
    photo('影_'+tag,size=800,scale=.76,z=1.15)
clothes(True,True,True,True)
socks()
fingers()
save('候補6_v2_依頼25.blend')
for view in list(views)[:4]:
    photo('全身_'+view,view,1600)
for view in ('正面','斜め'):
    hood.hide_render = True
    photo('パーカーなし_'+view,view,1600)
hood.hide_render = False
photo('靴_後','斜め',900,.45,.18)
for view in ('正面','背面'):
    photo('指_後_'+view,view,900,.33,.89,.27)
hood.hide_render = True
photo('えり_後',size=1000,scale=.56,z=1.32)
hood.hide_render = False
for view in ('背面','斜め後ろ','横'):
    photo('髪_'+view,view,1000,.80,1.33)
for tag,value in [('ふだん',{}),('笑み',{'happy':1}),('閉じ目の笑み',{'closedSmile':1}),('開口笑顔',{'openSmile':1})]:
    expression(value,True)
    for view in ('正面','斜め'):
        photo(f'顔_{tag}_{view}',view,1200,.68,1.44)

for suffix in ('_A原本','_T基準'):
    setup(suffix)
    fix_face()
    clothes(True,True,True,True)
    socks()
    save(f'候補6_v2_依頼25{suffix}.blend')
with (out/'計測.json').open('x') as f:
    json.dump({'頭の回転_距離差mm':head_test,'材質明部の指定sRGB':colors,'全コマ':64,'fps':8},f,ensure_ascii=False,indent=2)

blend = out/'候補6_v2_依頼25.blend'
bpy.ops.wm.open_mainfile(filepath=str(blend.resolve()))
scene = bpy.context.scene
camera = scene.camera
rig = bpy.data.objects['人型骨']
parts = [o for o in objects() if o.data.shape_keys]
scene.eevee.taa_render_samples = 2
for i in range(64):
    movement(i,True)
    fingers()
    for view in ('正面','斜め'):
        photo(f'動き_全身_{view}_{i:02}',view,480)
        photo(f'動き_胸から上_{view}_{i:02}',view,520,.78,1.39)

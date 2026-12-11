import bpy, json, math, sys
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np
from mathutils import Vector, kdtree
from mathutils.bvhtree import BVHTree

sys.path.insert(0,str(Path(__file__).parent))
from importlib import import_module
from_probe = import_module('28_probe')
root, sources, load, vrm_json = (getattr(from_probe,k) for k in ('root','sources','load','vrm_json'))
out = root/'out/28_VRoid見本の中身'
old = root/'out/26_首まわりの切り分け'
views = [(0,0),(90,0),(45,0),(0,-30)]

def coords(ob):
    return np.array([ob.matrix_world @ v.co for v in ob.data.vertices])

def skin_faces(ob):
    return [p for p in ob.data.polygons if 'SKIN' in ob.data.materials[p.material_index].name]

def ids(faces):
    return sorted({i for p in faces for i in p.vertices})

def sections(tri, levels):
    result = {}
    edges = np.roll(tri,-1,axis=1)
    for z in levels:
        crossing = (tri[:,:,2]<z)!=(edges[:,:,2]<z)
        a,b = tri[crossing],edges[crossing]
        xy = (a+(b-a)*((z-a[:,2])/(b[:,2]-a[:,2]))[:,None])[:,:2]
        if len(xy):
            result[int(round(z*1000))] = [xy.min(0).tolist(),xy.max(0).tolist()]
    return result

def measure(scene,name,path):
    sample = name != '候補6'
    sign = -1 if name == 'A' else 1
    face = scene.objects['Face'] if sample else scene.objects['旧H1・F06 ＋ B-A_2']
    body = scene.objects['Body'] if sample else face
    visible = [o for o in scene.objects if o.type=='MESH' and not o.hide_render and o.name!='Icosphere']
    hair = [o for o in visible if o.name.lower().startswith(('hair','tripo_part'))]
    points = {o:coords(o) for o in visible}
    hairless = np.concatenate([points[o] for o in visible if o not in hair])
    crest = float(hairless[:,2].max())
    bottom = float(hairless[:,2].min())
    face_p = skin_faces(face) if sample else [p for p in face.data.polygons if p.material_index==1]
    fxyz = points[face][ids(face_p)]
    if sample:
        chin_v = fxyz[fxyz[:,2] <= fxyz[:,2].min()+.007]
        chin = chin_v[np.argmin(sign*chin_v[:,1])]
        crest = float(fxyz[:,2].max())
    else:
        prior=json.loads(next(root.glob('out/12*/計測.json')).read_text())
        chin=np.array(prior['保存後実測点mm']['あご'])/1000
        crest=prior['保存後実測点mm']['頭頂'][2]/1000
    if not sample:
        face_p=[p for p in face_p if all(points[face][i,2]>=chin[2] for i in p.vertices)]
        fxyz=points[face][ids(face_p)]
    head = crest-chin[2]
    body.data.calc_loop_triangles()
    skin = skin_faces(body) if sample else list(body.data.polygons)
    skin_ids = set(p.index for p in skin)
    tri=points[body][[tuple(t.vertices) for t in body.data.loop_triangles if t.polygon_index in skin_ids]].copy()
    tri[:,:,:2]*=sign
    lines=sections(tri,np.arange(round((chin[2]-.50*head)*1000),round((chin[2]+.05*head)*1000)+1)/1000)
    z = [round((chin[2]-head*f)*1000) for f in (.12,.06,.18,.20)] if sample else [1445,1454,1441,1427]
    def width(mm,axis):
        return lines[mm][1][axis]-lines[mm][0][axis] if mm in lines else None
    ratios={}
    w,d=width(z[0],0),width(z[0],1)
    # Side silhouette was the denominator in request 26.
    depth=float(np.ptp(fxyz[fxyz[:,2]>=chin[2],1]))
    def center(mm):
        return sum(p[1] for p in lines[mm])/2
    ratios['首幅÷頭高']=w/head if w is not None else None
    ratios['首奥行き÷頭奥行き']=d/depth if d is not None and depth else None
    ratios['首前の後退÷頭高']=(lines[z[0]][0][1]-sign*chin[1])/head if z[0] in lines else None
    ratios['首傾き（度）']=math.degrees(math.atan2(center(z[1])-center(z[2]),(z[1]-z[2])/1000)) if all(k in lines for k in z[1:3]) else None
    ratios['見える首の長さ÷頭高']=None
    ratios['首付け根幅÷肩幅']=None
    ratios['あご裏の角度（度）']=None
    if not sample:
        ratios['首付け根幅÷肩幅']=width(1427,0)*1000/(prior['肩先代理点mm'][1][0]-prior['肩先代理点mm'][0][0])
        ratios['あご裏の角度（度）']=math.degrees(math.atan2(7,100))
    mats={m for o in visible for m in o.data.materials if m}
    images={n.image for m in mats if m.node_tree for n in m.node_tree.nodes if n.type=='TEX_IMAGE' and n.image}
    parts={}
    shapes=defaultdict(list)
    for o in visible:
        polys=o.data.polygons
        parts[o.name]={'頂点':len(o.data.vertices),'面':len(polys),'面の頂点数':dict(Counter(len(p.vertices) for p in polys)),
            '材質別面数':dict(Counter(o.data.materials[p.material_index].name for p in polys if len(o.data.materials) and o.data.materials[p.material_index]))}
        if o.data.shape_keys:
            base=o.data.shape_keys.reference_key
            for key in o.data.shape_keys.key_blocks:
                if key==base:
                    continue
                delta=np.array([o.matrix_world.to_3x3()@(a.co-b.co) for a,b in zip(key.data,base.data)])
                distances=np.linalg.norm(delta,axis=1)
                idx=int(np.argmax(distances))
                shapes[key.name].append({'部品':o.name,'最大mm':float(distances[idx]*1000),'動く頂点数':int((distances>1e-6).sum()),'最大点XYZ_mm':(points[o][idx]*1000).tolist()})
                key.value=0
    bones={}
    for o in scene.objects:
        if o.type=='ARMATURE':
            for b in o.data.bones:
                a,c=(o.matrix_world@v for v in (b.head_local,b.tail_local))
                bones[b.name]={'親':b.parent.name if b.parent else None,'始点mm':[v*1000 for v in a],'終点mm':[v*1000 for v in c]}
                if any(k in b.name.lower() for k in ('neck','head')):
                    bones[b.name]['あご基準高さ÷頭高']=(a.z-chin[2])/head
                    bones[b.name]['傾き（鉛直から）']=math.degrees(math.atan2(math.hypot(c.x-a.x,c.y-a.y),c.z-a.z))
    groups={g.index:g.name for g in body.vertex_groups}
    weights={}
    for i in ids(skin):
        x,y,h=points[body][i]
        if abs(x-chin[0])>.25*head or not chin[2]-.34*head<=h<=chin[2]:
            continue
        bucket=weights.setdefault(round(h*1000/5)*5,[])
        weight={groups[g.group].lower():g.weight for g in body.data.vertices[i].groups}
        bucket.append([sum(v for k,v in weight.items() if k.endswith(term)) for term in ('neck','head')])
    ext, mtoon, spring={}, {}, {}
    seam=None
    cloth=[]
    if sample:
        raw=vrm_json(path)
        ext=raw['extensions']
        if 'VRM' in ext:
            spring=ext['VRM'].get('secondaryAnimation',{})
            mtoon={m.get('name',str(i)):m for i,m in enumerate(ext['VRM'].get('materialProperties',[]))}
        else:
            spring=ext.get('VRMC_springBone',{})
            mtoon={m.get('name',str(i)):m.get('extensions',{}).get('VRMC_materials_mtoon') for i,m in enumerate(raw['materials'])}
        nodes=raw['nodes']
        node_names=[n.get('name',str(i)) for i,n in enumerate(nodes)]
        spring={'設定':spring,'ノード名':node_names,'ノード平行移動':[n.get('translation',[0,0,0]) for n in nodes]}
        # Coincident vertices across the two skin meshes, after import.
        tree=kdtree.KDTree(len(ids(skin)))
        for i in ids(skin):
            tree.insert(points[body][i],i)
        tree.balance()
        match=[]
        for i in ids(face_p):
            _,j,distance=tree.find(points[face][i])
            if distance<.0001:
                n1=face.matrix_world.to_3x3()@face.data.vertices[i].normal
                n2=body.matrix_world.to_3x3()@body.data.vertices[j].normal
                match.append([float(points[face][i,2]*1000),distance*1000,math.degrees(n1.angle(n2,0))])
        seam={'0.1mm未満の対応数':len(match),'高さmm・距離mm・頂点法線差度':match}
        skin_tree=BVHTree.FromPolygons(points[body].tolist(),[list(p.vertices) for p in skin])
        for i,m in enumerate(body.data.materials):
            if 'CLOTH' not in m.name:
                continue
            polys=[p for p in body.data.polygons if p.material_index==i]
            distances=[skin_tree.find_nearest(points[body][j])[3]*1000 for j in ids(polys)]
            cloth.append({'材質':m.name,'面数':len(polys),'肌面までの符号なし最近接距離mm':[min(distances),float(np.median(distances))]})
    if sample:
        for item in cloth:
            mat_id=body.data.materials.find(item['材質'])
            polys=[p for p in body.data.polygons if p.material_index==mat_id]
            tree=BVHTree.FromPolygons(points[body].tolist(),[list(p.vertices) for p in skin])
            hits=0
            for poly in polys:
                center=body.matrix_world@poly.center
                normal=body.matrix_world.to_3x3()@poly.normal
                _,_,_,distance=tree.ray_cast(center,-normal,.06)
                hits+=distance is not None
            item['裏向き60mm以内で肌面に当たった面数']=hits
    result={'入力':str(path),'読込':'glTF（VRMを直接指定）' if sample else 'Blender原本','頭高mm':head*1000,
        '首計測高さmm':z,'首の比':ratios,'断面':lines,'頭身':(crest-bottom)/head,
        '全頂点':sum(p['頂点'] for p in parts.values()),'全面':sum(p['面'] for p in parts.values()),
        '材質数':len(mats),'画像':{im.name:list(im.size) for im in images},'部品':parts,
        '顔肌':{'頂点':len(ids(face_p)),'面':len(face_p),'四角面率':sum(len(p.vertices)==4 for p in face_p)/len(face_p)},
        '顔オブジェクト':face.name,'髪部品':{o.name:parts[o.name] for o in hair},'表情形状':dict(shapes),
        '骨':bones,'重み5mm区間（首・頭・頂点数）':{z:[*np.mean(rows,axis=0).tolist(),len(rows)] for z,rows in sorted(weights.items())},
        '首境界':seam,'服':cloth,'揺れ':spring,'MToon':mtoon}
    (out/f'{name}_実測.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,default=float))
    return visible,hair,face,body,chin,crest,bottom,head,sign

def render(scene,name,result):
    visible,hair,face,body,chin,crest,bottom,head,sign=result
    for ob in scene.objects:
        if ob.type=='MESH':
            ob.hide_render=ob not in visible
    camdata=bpy.data.cameras.new('計測カメラ')
    cam=bpy.data.objects.new('計測カメラ',camdata)
    scene.collection.objects.link(cam)
    scene.camera=cam
    camdata.type='ORTHO'
    scene.render.engine='BLENDER_WORKBENCH'
    scene.display.shading.light='FLAT'
    scene.display.shading.show_shadows=False
    scene.display.shading.show_cavity=False
    scene.display.shading.show_specular_highlight=False
    scene.display.shading.color_type='TEXTURE' if name!='候補6' else 'MATERIAL'
    scene.render.film_transparent=False
    scene.render.resolution_x=scene.render.resolution_y=480
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='JPEG'
    scene.render.image_settings.quality=86
    scene.view_settings.view_transform='Standard'
    scene.eevee.taa_render_samples=8
    for material in {m for ob in visible for m in ob.data.materials if m and m.node_tree}:
        tree=material.node_tree
        for node in list(tree.nodes):
            if node.type=='SHADERTORGB':
                white=tree.nodes.new('ShaderNodeRGB')
                white.outputs[0].default_value=(1,1,1,1)
                for link in list(node.outputs[0].links):
                    tree.links.new(white.outputs[0],link.to_socket)
            elif node.type=='BSDF_PRINCIPLED':
                base=node.inputs['Base Color']
                emission=node.inputs['Emission Color']
                if base.is_linked:
                    tree.links.new(base.links[0].from_socket,emission)
                else:
                    emission.default_value=base.default_value
                node.inputs['Emission Strength'].default_value=1
    wire_ob=[]
    for o in {face,body}:
        wire=o.copy()
        wire.data=o.data.copy()
        scene.collection.objects.link(wire)
        material=bpy.data.materials.new('面の線')
        material.diffuse_color=(.015,.024,.035,1)
        for i in range(len(wire.data.materials)):
            wire.data.materials[i]=material
        mod=wire.modifiers.new('面の線','WIREFRAME')
        mod.thickness=.00036
        mod.offset=.75
        mod.use_boundary=True
        wire_ob.append(wire)
    center_y=float(chin[1])+sign*.035
    for key,target_z,scale in [('全身',(crest+bottom)/2,(crest-bottom)*1.14),('胸上',crest-head*.87,head*2.45),
            ('首',chin[2]-head*.05,head*1.12),('首線',chin[2]-head*.05,head*1.12),('顔線',crest-head*.47,head*1.19)]:
        is_wire=key.endswith('線')
        for o in hair:
            o.hide_render=key not in ('全身','胸上')
        for o in wire_ob:
            o.hide_render=not is_wire
        scene.render.engine='BLENDER_WORKBENCH' if is_wire else 'BLENDER_EEVEE'
        scene.display.shading.color_type='MATERIAL'
        for light in scene.objects:
            if light.type=='LIGHT':
                light.hide_render=True
        if scene.world:
            scene.world.use_nodes=True
            background=next((n for n in scene.world.node_tree.nodes if n.type=='BACKGROUND'),None)
            if background:
                background.inputs['Strength'].default_value=0
        camdata.ortho_scale=scale
        for number,(yaw,pitch) in enumerate(views):
            yaw,pitch=math.radians(yaw),math.radians(pitch)
            direction=Vector((sign*math.sin(yaw)*math.cos(pitch),-sign*math.cos(yaw)*math.cos(pitch),math.sin(pitch)))
            center=Vector((float(chin[0]),center_y,target_z))
            cam.location=center+direction*3
            cam.rotation_euler=(-direction).to_track_quat('-Z','Y').to_euler()
            filepath=out/f'{name}_{key}_{number}.jpg' if is_wire else out/f'{name}_{key}_{number}_平光.jpg'
            if not filepath.exists():
                scene.render.filepath=str(filepath)
                bpy.ops.render.render(write_still=True)

for name,path in sources:
    scene=load(path)
    result=measure(scene,name,path)
    render(scene,name,result)

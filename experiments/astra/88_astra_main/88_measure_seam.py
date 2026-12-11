"""依頼87/88の顔の面の外周。正面と45度の開眼・閉眼を各1回撮影。RGBは保存PNGの8bit表示値。"""
from pathlib import Path
from collections import Counter, defaultdict
import json
import math
import struct
import zlib

ROOT = Path('./work/mcp_workspace/88_astra_main')
PARTS = ['目84_まぶた','目84_二重','目84_白目','目84_黒目','目85_閉じ目',
         '目87L_まぶた','目87L_二重','目87L_白目','目87L_黒目','目87L_閉じ目',
         'まゆ87_R','まゆ87_L','口86_絵']


def png(path, array):
    """RGB8を二重の色変換なしで書く。array の原点は左上。"""
    def chunk(tag,data):
        return struct.pack('>I',len(data))+tag+data+struct.pack('>I',zlib.crc32(tag+data))
    h,w = array.shape[:2]
    rows = b''.join(b'\0'+r.tobytes() for r in array)
    path.write_bytes(b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',w,h,8,2,0,0,0))
                     +chunk(b'IDAT',zlib.compress(rows))+chunk(b'IEND',b''))


def read_png(path):
    import bpy
    import numpy as np
    im = bpy.data.images.load(str(path),check_existing=False)
    try:
        im.colorspace_settings.name = 'Non-Color'
        w,h = im.size
        a = np.empty(w*h*4,np.float32)
        im.pixels.foreach_get(a)
        return np.rint(a.reshape(h,w,4)[::-1,:,:3]*255).clip(0,255).astype(np.uint8)
    finally:
        bpy.data.images.remove(im)


class Surface:
    def __init__(self, ob, with_uv):
        import numpy as np
        from mathutils.bvhtree import BVHTree
        self.name = ob.name
        mesh = ob.data
        positions = [v.co.copy() for v in mesh.vertices]
        if with_uv and mesh.shape_keys:
            for key in mesh.shape_keys.key_blocks[1:]:
                if key.mute or abs(key.value)<1e-7:
                    continue
                if key.vertex_group or not mesh.shape_keys.use_relative:
                    raise ValueError(ob.name+' のキーに個別ウェイトまたは絶対キーがあります')
                for i,point in enumerate(positions):
                    point += (key.data[i].co-key.relative_key.data[i].co)*key.value
        self.vertices = [ob.matrix_world @ co for co in positions]
        mesh.calc_loop_triangles()
        self.tris = [tuple(t.vertices) for t in mesh.loop_triangles]
        self.bvh = BVHTree.FromPolygons(self.vertices,self.tris,all_triangles=True)
        if not with_uv:
            return
        uv = mesh.uv_layers.active.data
        self.uvs = [[tuple(uv[k].uv) for k in tri.loops] for tri in mesh.loop_triangles]
        edges = defaultdict(list)
        for a,b,c in self.tris:
            for u,v,w in ((a,b,c),(b,c,a),(c,a,b)):
                edges[tuple(sorted((u,v)))].append(w)
        self.border = [(a,b,inside[0]) for (a,b),inside in edges.items() if len(inside)==1]
        textures = [n for n in ob.data.materials[0].node_tree.nodes if n.type=='TEX_IMAGE']
        # 口88を先に試した時も、無表情での口86テクスチャを使う。
        tex = next((t for t in textures if t.image and 'mouth86' in t.image.name),textures[0])
        im = tex.image
        w,h = im.size
        raw = np.empty(w*h*4,np.float32)
        im.pixels.foreach_get(raw)
        self.alpha = raw.reshape(h,w,4)[:,:,3].copy()

    def opacity(self, hit):
        from mathutils import Vector
        from mathutils.geometry import barycentric_transform
        pos,_,index,_ = hit
        verts = [self.vertices[k] for k in self.tris[index]]
        uv = [Vector((u,v,0)) for u,v in self.uvs[index]]
        u,v,_ = barycentric_transform(pos,*verts,*uv)
        h,w = self.alpha.shape
        return float(self.alpha[min(h-1,max(0,int(v*h))),min(w-1,max(0,int(u*w)))]) if 0<=u<=1 and 0<=v<=1 else 0.


def measure(scene,cam,path,body,parts):
    import numpy as np
    from bpy_extras.object_utils import world_to_camera_view
    from mathutils import Vector

    rgb = read_png(path)
    h,w = rgb.shape[:2]
    heat = rgb.copy()
    hottest = np.full((h,w),-1.)
    def screen(point):
        v = world_to_camera_view(scene,cam,point)
        return np.array((v.x*w,(1-v.y)*h))
    # 画素中心からの正投影レイ。view_frameにはカメラシフトと画素縦横比が反映される。
    frame = cam.data.view_frame(scene=scene)
    x0,x1 = min(v.x for v in frame),max(v.x for v in frame)
    y0,y1 = min(v.y for v in frame),max(v.y for v in frame)
    direction = cam.matrix_world.to_quaternion() @ Vector((0,0,-1))
    cache = {}
    def hits(p):
        if p not in cache:
            x,y = p
            origin = cam.matrix_world @ Vector((x0+(x+.5)/w*(x1-x0),y1-(y+.5)/h*(y1-y0),0))
            hit = body.bvh.ray_cast(origin,direction)
            depth = hit[3] if hit[0] is not None else math.inf
            painted = {}
            for s in parts:
                hit = s.bvh.ray_cast(origin,direction)
                if hit[0] is not None and hit[3] < depth+1e-6:
                    painted[s.name] = (hit[3],s.opacity(hit))
            cache[p] = depth,painted
        return cache[p]

    def stats(colors):
        if not colors:
            return {'pairs':0,'mean_abs_RGB':None,'max_abs_RGB':None,'mean_abs':None,'max_abs':None}
        a=np.asarray(colors)
        return {'pairs':len(a),'mean_abs_RGB':a.mean(axis=0).round(3).tolist(),
                'max_abs_RGB':a.max(axis=0).tolist(),'mean_abs':round(float(a.mean()),3),'max_abs':int(a.max())}
    results = {}
    for part in parts:
        points=[screen(v) for v in part.vertices]
        values,inked,skin,contacts = [],[],[],set()
        skipped = Counter()
        for a,b,c in part.border:
            start,end = points[a],points[b]
            line=end-start
            length=float(np.linalg.norm(line))
            if length<.05:
                continue
            normal=np.array((-line[1],line[0]))/length
            if np.dot(normal,points[c]-start)<0:
                normal=-normal
            n=math.ceil(length)
            for j in range(n):
                mid=start+line*((j+.5)/n)
                pairs=[(tuple(np.floor(mid+normal*d).astype(int)),tuple(np.floor(mid-normal*d).astype(int))) for d in (.5,1.5,2.5)]
                # 同じピクセルを共有する対、フレーム外・顔輪郭・他の面で隠れた対を除く。
                for inn,out in pairs:
                    if inn==out or (inn,out) in contacts:
                        continue
                    contacts.add((inn,out))
                    if any(not (0<=x<w and 0<=y<h) for x,y in (inn,out)):
                        skipped['outside_frame']+=1
                        continue
                    depth,inside=hits(inn)
                    other_depth,outside=hits(out)
                    if not math.isfinite(depth) or not math.isfinite(other_depth):
                        skipped['face_silhouette']+=1
                        continue
                    if part.name not in inside or part.name in outside:
                        skipped['occluded_or_no_crossing']+=1
                        continue
                    z,alpha=inside[part.name]
                    if any(zz<z-1e-6 and aa>=.5 for name,(zz,aa) in inside.items() if name!=part.name):
                        skipped['covered_by_layer']+=1
                        continue
                    ix,iy=inn
                    ox,oy=out
                    diff=np.abs(rgb[iy,ix].astype(int)-rgb[oy,ox])
                    values.append(diff)
                    if not any(aa>=.5 for _,aa in outside.values()):
                        skin.append(diff)
                    if alpha>=.1:
                        inked.append(diff)
                    peak=diff.max()
                    for x,y in (inn,out):
                        if peak>hottest[y,x]:
                            hottest[y,x]=peak
                            heat[y,x]=((48,170,120) if peak<=2 else (237,184,65) if peak<=8 else (223,71,53))
        results[part.name]={'mesh_edge':stats(values),'inner_alpha_at_least_0.1':stats(inked),
                            'outer_without_painted_layer':stats(skin),'excluded':dict(skipped)}
    png(path.with_name(path.stem+'_色差.png'),heat)
    return results


def run():
    import bpy
    from mathutils import Vector
    out=ROOT/'88_seam'
    out.mkdir(exist_ok=True)
    sc=bpy.context.scene
    r=sc.render
    fmt=r.image_settings
    hair=bpy.data.objects['C候補1 髪']
    obs=[bpy.data.objects[k] for k in PARTS]
    if any(ob.modifiers for ob in obs):
        raise ValueError('面にモディファイアがあります。Basisの外周で測定できません。')
    keys=[k for ob in obs if ob.data.shape_keys for k in ob.data.shape_keys.key_blocks[1:]
          if not k.name.startswith('曲面補正_')]
    saved=[(k,k.value) for k in keys]
    original=(sc.camera,r.resolution_x,r.resolution_y,r.resolution_percentage,r.filepath,r.use_border,
              fmt.file_format,fmt.color_mode,fmt.color_depth,hair.hide_render,r.use_file_extension)
    ref=bpy.data.objects.get('cam84')
    camera_data=ref.data.copy() if ref else bpy.data.cameras.new('計測88')
    cam=bpy.data.objects.new('計測88',camera_data)
    sc.collection.objects.link(cam)
    try:
        sc.camera=cam
        cam.data.type='ORTHO'
        cam.data.ortho_scale=.26
        cam.data.clip_start,cam.data.clip_end=.01,5
        hair.hide_render=True
        r.resolution_x,r.resolution_y,r.resolution_percentage=760,560,100
        r.use_file_extension=True
        r.use_border=False
        fmt.file_format,fmt.color_mode,fmt.color_depth='PNG','RGBA','8'
        for k in keys:
            k.value=0
        bpy.context.view_layer.update()
        body=Surface(bpy.data.objects['候補6 v3 段1 仕上げ直し'],False)
        report={'unit':'8-bit display RGB; absolute per-channel differences',
                'sampling':'Projected mesh perimeter; nearest pixels at +/- 0.5, 1.5, 2.5 px; same-image pairs, unique per plane.',
                'limits':'Relative shape-key geometry; undeformed body occluder. Nearest original texture alpha; other listed face layers with alpha >=0.5 mask nearer samples. Includes native gradients and transparent borders. Clothing/outline modifiers not ray-tested.',
                'heat':'per-pixel maximum absolute channel delta: green 0..2, yellow 3..8, red 9..255',
                'views':{}}
        for state,blink in [('開',0),('閉',1)]:
            for key in keys:
                key.value=blink if key.name=='まばたき' else 0
            bpy.context.view_layer.update()
            # 88の左の閉じ目だけは閉じ切って表示。右は85の深度による切替。
            # 開眼時に頭の中で待機する閉じ目は、閉眼側で測る。
            def included(ob):
                if ob.hide_render:
                    return False
                if not blink:
                    return not ob.name.endswith('閉じ目')
                if ob.name.startswith('目87L_'):
                    return ob.name.endswith('閉じ目')
                return True
            active=[Surface(ob,True) for ob in obs if included(ob)]
            for label,d in [('正面',(0,-1,0)),('45度',(.707,-.707,0))]:
                dv=Vector(d).normalized()
                cam.location=Vector((0,-.075,1.43))+dv
                cam.rotation_euler=(-dv).to_track_quat('-Z','Y').to_euler()
                bpy.context.view_layer.update()
                path=out/(label+'_'+state+'.png')
                r.filepath=str(path)
                bpy.ops.render.render(write_still=True)
                rows=measure(sc,cam,path,body,active)
                for ob in obs:
                    if ob.name not in rows:
                        rows[ob.name]={'pairs':0,'reason':'この表情で非表示'}
                report['views'].setdefault(label,{})[state]=rows
        target=out/'色差.json'
        temp=target.with_suffix('.tmp')
        temp.write_text(json.dumps(report,ensure_ascii=False,indent=2))
        temp.replace(target)
        print(target)
    finally:
        (sc.camera,r.resolution_x,r.resolution_y,r.resolution_percentage,r.filepath,r.use_border,
         fmt.file_format,fmt.color_mode,fmt.color_depth,hair.hide_render,r.use_file_extension)=original
        for k,v in saved:
            k.value=v
        bpy.data.objects.remove(cam,do_unlink=True)
        bpy.data.cameras.remove(camera_data)

run()

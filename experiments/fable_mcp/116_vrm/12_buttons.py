# 修正17番: ブラウスの前のボタン（島5つ）を、前立ての上へ正しく乗せ直す。
#  原因: ボタンごとに、かたむきと深さがばらばらで、前立ての布にしずんでいた（4番目だけ正しく乗っていた）。
#  やる事: 各ボタンを、面の向き(主成分)を布の向きへ回し、うしろの面が布の表面より 0.3mm 中になる位置へ動かす。厚みは3mmまで。
import bpy,numpy as np
from mathutils import Vector,Matrix
from mathutils.bvhtree import BVHTree
OBJ='ブラウス候補3'
def islands(me):
    n=len(me.vertices); par=list(range(n))
    def f(a):
        while par[a]!=a: par[a]=par[par[a]]; a=par[a]
        return a
    for e in me.edges:
        a,b=f(e.vertices[0]),f(e.vertices[1])
        if a!=b: par[a]=b
    comp={}
    for i in range(n): comp.setdefault(f(i),[]).append(i)
    return list(comp.values())
def seat_buttons(thick=0.003,sink=0.0003):
    o=bpy.data.objects[OBJ]; me=o.data; MW=o.matrix_world; MI=MW.inverted()
    P=[MW@v.co for v in me.vertices]; isl=islands(me)
    def size(ids):
        q=np.array([P[i] for i in ids]); return q.max(0)-q.min(0),q.mean(0)
    front=[];cuff=[];rest=[]
    for ids in isl:
        s,c=size(ids)
        if len(ids)<700 and s[0]<0.02 and s[2]<0.02:
            (front if abs(c[0])<0.02 else cuff).append(ids)
        else: rest+=ids
    rs=set(rest)
    polys=[tuple(p.vertices) for p in me.polygons if all(v in rs for v in p.vertices)]
    bvh=BVHTree.FromPolygons(P,polys)
    rep=[]
    for ids in front:
        q=np.array([P[i] for i in ids]); c=q.mean(0)
        w,v=np.linalg.eigh(np.cov((q-c).T)); nb=Vector(v[:,0])       # 一番うすい向き = ボタンの面の向き
        if nb.y>0: nb=-nb
        h=bvh.ray_cast(Vector((c[0],-0.6,c[2])),Vector((0,1,0)),1.0)
        if h[0] is None: rep.append(('当たらず',round(float(c[2]),3))); continue
        ns=h[1].normalized()
        if ns.y>0: ns=-ns
        R=nb.rotation_difference(ns).to_matrix()
        C=Vector(c); pts=[R@(Vector(p)-C) for p in q]                 # 中心まわりに回す
        d=[p.dot(ns) for p in pts]; t=max(d)-min(d); k=min(1.0,thick/t) if t>1e-9 else 1.0
        back=min(d)                                                   # ns は外向き。うしろ = 一番小さい
        out=[]
        for p,dd in zip(pts,d):
            p2=p+ns*((dd-back)*k-dd)                                  # うしろの面を0にして厚みを縮める
            out.append(p2)
        base=Vector(h[0])-ns*sink                                     # 布の表面より少し中
        cen_plane=Vector((C.x,C.y,C.z));
        # 中心の横位置(x,z)は保ち、奥行きだけ布へ合わせる
        for i,p2 in zip(ids,out):
            wpt=Vector((C.x,0,C.z))+Vector((p2.x,0,p2.z))+Vector((0,base.y+p2.y,0))
            me.vertices[i].co=MI@wpt
        rep.append((round(float(c[2]),3),'かたむき(度)',round(float(np.degrees(nb.angle(ns))),1),'厚み(mm)',round(t*1000,1),'→',round(t*k*1000,1),'奥行きの動き(mm)',round((base.y-min(pp[1] for pp in q))*1000,1)))
    me.update()
    return rep,front,cuff
def button_material(front,cuff,base=None,shade=None,width=0.0004):
    o=bpy.data.objects[OBJ]; me=o.data
    src=o.material_slots[0].material
    m=bpy.data.materials.get('色_ブラウス_ボタン') or src.copy(); m.name='色_ブラウス_ボタン'
    if m.name not in [s.material.name for s in o.material_slots]: me.materials.append(m)
    idx=[s.material.name for s in o.material_slots].index(m.name)
    ids=set(i for g in front+cuff for i in g)
    for p in me.polygons:
        if all(v in ids for v in p.vertices): p.material_index=idx
    e=m.vrm_addon_extension.mtoon1; x=e.extensions.vrmc_materials_mtoon
    if base: e.pbr_metallic_roughness.base_color_factor=(*base,1.0)
    if shade: x.shade_color_factor=shade
    x.outline_width_factor=width
    return m.name,idx

# ---- やり直し（採用する方）: 形の良いボタン（厚み3mmの1つ）を写して、5か所へ置き直す。
#  seat_buttons() だけでは、上の3つは形がうすすぎて(0.3〜1.1mm)布のでこぼこにしずんだまま（失敗）。
import bmesh,math
from mathutils.kdtree import KDTree
def replace_buttons(sink=0.0003,rim=0.007):
    o=bpy.data.objects[OBJ]; me=o.data; MW=o.matrix_world; MI=MW.inverted()
    P=[MW@v.co for v in me.vertices]; isl=islands(me)
    front=[];rest=[]
    for ids in isl:
        q=np.array([P[i] for i in ids]); s=q.max(0)-q.min(0); c=q.mean(0)
        if len(ids)<700 and s[0]<0.02 and s[2]<0.02 and abs(c[0])<0.02: front.append((ids,c,s))
        elif not (len(ids)<700 and s[0]<0.02 and s[2]<0.02): rest+=ids
    rs=set(rest)
    bvh=BVHTree.FromPolygons(P,[tuple(p.vertices) for p in me.polygons if all(v in rs for v in p.vertices)])
    tmpl=max(front,key=lambda t:t[2][1])          # 一番厚い物 = 形が良い物
    def site(cx,cz):
        ys=[];ns=Vector()
        for k in range(9):
            a=k*math.pi/4; r=0 if k==8 else rim
            h=bvh.ray_cast(Vector((cx+r*math.cos(a),-0.6,cz+r*math.sin(a))),Vector((0,1,0)),1.0)
            if h[0] is not None: ys.append(h[0].y); ns+=h[1]
        ns.normalize()
        if ns.y>0: ns=-ns
        return min(ys),ns
    bm=bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table(); dl=bm.verts.layers.deform.verify()
    tv=[bm.verts[i] for i in tmpl[0]]; tset=set(tv)
    tc=Vector(tmpl[1]); ty,tn=site(tc.x,tc.z)
    tq=[MW@v.co for v in tv]; tback=max(p.y for p in tq)                   # うしろ = y が一番大きい
    local=[Vector((p.x-tc.x,p.y-tback,p.z-tc.z)) for p in tq]              # うしろの面の中心を原点に
    tfaces=[f for f in bm.faces if all(v in tset for v in f.verts)]
    sites=[(Vector(c).x,Vector(c).z) for ids,c,s in front]
    # 他の4つを消す
    dead=[bm.verts[i] for ids,c,s in front if ids is not tmpl[0] for i in ids]
    made=[]
    for cx,cz in sites:
        y0,ns=site(cx,cz); R=tn.rotation_difference(ns).to_matrix()
        if abs(cx-tc.x)<1e-4 and abs(cz-tc.z)<1e-4:
            for v,l in zip(tv,local): v.co=MI@(Vector((cx,y0+sink,cz))+R@l)
            made.append(tv); continue
        r=bmesh.ops.duplicate(bm,geom=tv+tfaces+[e for e in bm.edges if all(v in tset for v in e.verts)])
        vm=r['vert_map']; nv=[vm[v] for v in tv]
        for v,l in zip(nv,local): v.co=MI@(Vector((cx,y0+sink,cz))+R@l)
        made.append(nv)
    bmesh.ops.delete(bm,geom=dead,context='VERTS')
    # 重み: 近い布の点から写す
    bm.verts.ensure_lookup_table()
    btn=set(v for g in made for v in g)
    cloth=[v for v in bm.verts if v not in btn]
    kd=KDTree(len(cloth))
    for i,v in enumerate(cloth): kd.insert(v.co,i)
    kd.balance()
    for v in btn:
        co,i,d=kd.find(v.co); src=cloth[i][dl]; v[dl].clear()
        for k,w in src.items(): v[dl][k]=w
    bm.normal_update(); bm.to_mesh(me); bm.free(); me.update()
    return dict(sites=[(round(a,3),round(b,3)) for a,b in sites],verts=len(me.vertices),template_z=round(tc.z,3))

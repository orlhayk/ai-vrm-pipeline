# 依頼116 修正15番: 顔の肌の「口の切れ目」（頭の形に元からある口の袋）を、配信用の写しだけふさぐ。
#  - 袋の中の面を消して、できた穴を肌で埋める。新しい面のUVは、となりの肌の点から写す（顔の絵の肌色になる）。
#  - leak_test(): 2.5mm格子の板を肌の後ろ 1.2mm に置いた時、肌より前へ出る点を数える（0 が合格）。
import bpy,bmesh,math,json
from mathutils import Vector
from mathutils.bvhtree import BVHTree
BODY='候補6 v3 段1 仕上げ直し'
def _bvh():
    b=bpy.data.objects[BODY]; vs=[b.matrix_world@v.co for v in b.data.vertices]
    return BVHTree.FromPolygons(vs,[tuple(p.vertices) for p in b.data.polygons])
def fill_slit(box=(-0.02,0.02,1.372,1.405),inner=0.002):
    b=bpy.data.objects[BODY]; me=b.data; bvh=_bvh()
    def front(x,z):
        ys=[]
        for dx in (-0.006,-0.004,0.004,0.006):
            h=bvh.ray_cast(Vector((x+dx,-0.6,z)),Vector((0,1,0)),1.0)
            if h[0] is not None: ys.append(h[0].y)
        return min(ys) if ys else None
    bm=bmesh.new(); bm.from_mesh(me); bm.verts.ensure_lookup_table()
    uvl=bm.loops.layers.uv.active
    inside=set()
    for v in bm.verts:
        p=b.matrix_world@v.co
        if box[0]<p.x<box[1] and box[2]<p.z<box[3] and p.y<-0.03:
            f=front(p.x,p.z)
            if f is not None and p.y>f+inner: inside.add(v)
    dead=[f for f in bm.faces if all(v in inside for v in f.verts)]
    rim_mat=None
    for f in bm.faces:
        if f not in dead and any(v in inside for v in f.verts): rim_mat=f.material_index; break
    n_dead=len(dead)
    bmesh.ops.delete(bm,geom=dead,context='FACES')
    edges=[e for e in bm.edges if e.is_boundary and all(box[0]<(b.matrix_world@v.co).x<box[1] and box[2]<(b.matrix_world@v.co).z<box[3] for v in e.verts)]
    r=bmesh.ops.holes_fill(bm,edges=edges,sides=0)
    new=r['faces']
    for f in new:
        f.smooth=True
        # となりの面から材質とUVを写す
        nb=None
        for e in f.edges:
            for g in e.link_faces:
                if g not in new: nb=g; break
            if nb: break
        if nb: f.material_index=nb.material_index
        if uvl:
            for l in f.loops:
                src=None
                for l2 in l.vert.link_loops:
                    if l2.face not in new: src=l2; break
                if src: l[uvl].uv=src[uvl].uv.copy()
    bmesh.ops.recalc_face_normals(bm,faces=new)
    # 袋の残り（ふちの面にぶら下がった点）も消えるように、浮いた点を消す
    loose=[v for v in bm.verts if not v.link_faces]
    bmesh.ops.delete(bm,geom=loose,context='VERTS')
    bm.to_mesh(me); bm.free(); me.update()
    return dict(inside=len(inside),deleted=n_dead,boundary=len(edges),filled=len(new),loose=len(loose))
def leak_test(D=0.0012,STEP=0.0025):
    bvh=_bvh(); cards=json.load(open('./work/mcp_workspace/116_vrm/face/cards.json')); res={}
    for nm in ('口_ふつう','目P_白目','目M_白目','まゆP','まゆM'):
        x0,x1,z0,z1,ymin=cards[nm]['reg']
        def sy(x,z):
            h=bvh.ray_cast(Vector((x,ymin-0.3,z)),Vector((0,1,0)),1.0); return h[0].y if h[0] else None
        nx=math.ceil((x1-x0)/STEP); nz=math.ceil((z1-z0)/STEP); dx=(x1-x0)/nx; dz=(z1-z0)/nz; cnt=0; worst=0.0; tot=0
        for j in range(nz):
            for i in range(nx):
                c=[sy(x0+dx*(i+a),z0+dz*(j+b)) for a,b in ((0,0),(1,0),(1,1),(0,1))]
                if None in c: continue
                for u in (0.25,0.5,0.75):
                    for v in (0.25,0.5,0.75):
                        s=sy(x0+dx*(i+u),z0+dz*(j+v))
                        if s is None: continue
                        card=c[0]*(1-u)*(1-v)+c[1]*u*(1-v)+c[2]*u*v+c[3]*(1-u)*v
                        d=s-card; tot+=1
                        if d>D: cnt+=1; worst=max(worst,d)
        res[nm]=(tot,cnt,round(worst*1000,2))
    return res

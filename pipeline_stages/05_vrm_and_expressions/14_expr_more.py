# 修正23番: 怒り・困りの顔に、目と口の形を足す。
#  顔の部品_VRM は「絵の板」。今ある板（開いた目・ふつうの口）を、顔の面の上で回す・つぶす・上下を返す形のキーを足す。
#  - eye_angry: 目を外上がりに回して少し細く（つり目）  - eye_sad: 外下がりに回して少し細く・少し下へ（たれ目）
#  - mouth_he: ふつうの口（ω）を上下に返して少しせまく（むっとした口）  - mouth_komari: 上下に返して平たく・少し下へ
#  途中の値(0〜1)でも板は前後に動かないので、消えない（まばたき等のキーとはちがう）。
import bpy,numpy as np,math
from mathutils import Vector
from mathutils.bvhtree import BVHTree
FACE='顔の部品_VRM'; BODY='候補6 v3 段1 仕上げ直し'; D=0.0012
LAYER={'白目':0,'黒目':1,'まぶた':2,'口_ふつう':2}
def _cards(f):
    me=f.data; out={}
    for p in me.polygons:
        nm=me.materials[p.material_index].name[2:]
        out.setdefault(nm,set()).update(p.vertices)
    return {k:sorted(v) for k,v in out.items()}
def _ink_center(f,nm,idx,B):
    """板の絵の、色がある所のまん中（世界の x,z）。板は x,z の四角で、絵は左下が (x0,z0)"""
    img=next(n.image for n in bpy.data.materials['V_'+nm].node_tree.nodes if n.type=='TEX_IMAGE' and n.image)
    W,H=img.size; a=np.array(img.pixels[:],dtype=np.float32).reshape(H,W,4)[:,:,3]
    ys,xs=np.where(a>0.3); P=B[idx]; x0,x1,z0,z1=P[:,0].min(),P[:,0].max(),P[:,2].min(),P[:,2].max()
    uc=(xs.min()+xs.max())/2/W; vc=(ys.min()+ys.max())/2/H
    return x0+(x1-x0)*uc, z0+(z1-z0)*vc, (xs.max()-xs.min())/W*(x1-x0), (ys.max()-ys.min())/H*(z1-z0)
def build():
    f=bpy.data.objects[FACE]; body=bpy.data.objects[BODY]; me=f.data; kb=me.shape_keys.key_blocks; n=len(me.vertices)
    MW=np.array(f.matrix_world); assert np.allclose(MW,np.eye(4),atol=1e-6),'顔の部品の位置がずれている'
    bv=[body.matrix_world@v.co for v in body.data.vertices]; T=BVHTree.FromPolygons(bv,[tuple(p.vertices) for p in body.data.polygons])
    def skin_y(x,z,y0):
        best=None
        for ox,oz in ((0,0),(0.003,0),(-0.003,0),(0,0.003),(0,-0.003)):
            h=T.ray_cast(Vector((x+ox,y0,z+oz)),Vector((0,1,0)),1.0)
            if h[0] is not None and (best is None or h[0].y<best): best=h[0].y
        return best
    B=np.zeros(n*3,dtype=np.float32); kb['Basis'].data.foreach_get('co',B); B=B.reshape(-1,3).astype(np.float64)
    C=_cards(f); rep={}
    def newkey(name):
        if name in kb: f.shape_key_remove(kb[name])
        k=f.shape_key_add(name=name,from_mix=False); k.data.foreach_set('co',B.ravel().astype(np.float32)); return k
    def apply(k,nm,layer,fn):
        idx=C[nm]; co=B.copy()
        for i in idx:
            x,z=fn(B[i,0],B[i,2]); y=skin_y(x,z,B[i,1]-0.3)
            co[i]=(x,(y-(D+0.0003*layer)) if y is not None else B[i,1],z)
        cur=np.zeros(n*3,dtype=np.float32); k.data.foreach_get('co',cur); cur=cur.reshape(-1,3); cur[idx]=co[idx]; k.data.foreach_set('co',cur.ravel())
    for name,ang,sz,dz in (('eye_angry',9.0,0.86,0.0),('eye_sad',-8.0,0.90,-0.0012)):
        k=newkey(name)
        for S in ('P','M'):
            xc,zc,w,h=_ink_center(f,'目%s_まぶた'%S,C['目%s_まぶた'%S],B); s=1.0 if xc>0 else -1.0; ph=math.radians(ang)*s
            def fn(x,z,xc=xc,zc=zc,ph=ph,sz=sz,dz=dz):
                dx,dzz=x-xc,z-zc
                return xc+math.cos(ph)*dx-math.sin(ph)*dzz, zc+(math.sin(ph)*dx+math.cos(ph)*dzz)*sz+dz
            for part in ('白目','黒目','まぶた'): apply(k,'目%s_%s'%(S,part),LAYER[part],fn)
            rep[name+S]=(round(xc,4),round(zc,4),round(w,4),round(h,4))
    xc,zc,w,h=_ink_center(f,'口_ふつう',C['口_ふつう'],B); rep['mouth']=(round(xc,4),round(zc,4),round(w,4),round(h,4))
    for name,sx,sz,dz in (('mouth_he',0.82,-1.0,0.0),('mouth_komari',1.0,-0.6,-0.001)):
        k=newkey(name)
        apply(k,'口_ふつう',LAYER['口_ふつう'],lambda x,z,sx=sx,sz=sz,dz=dz:(xc+(x-xc)*sx, zc+(z-zc)*sz+dz))
    # 上下を返した板は裏向きになるので、口の材質を両面に
    bpy.data.materials['V_口_ふつう'].vrm_addon_extension.mtoon1.double_sided=True
    me.update(); return rep
# 修正23番の続き: オーナー「目をつり目にするのではなく、眉毛をもっと怒りの感じで。角度をめちゃくちゃつける」
#  brow_kiri: まゆの板を、内がわを下・外がわを上へ ANG 度回し、DZ だけ下げる（前髪の下から見える所へ）。
def build_brow(ANG=28.0,DZ=-0.004,DXIN=0.002):
    f=bpy.data.objects[FACE]; body=bpy.data.objects[BODY]; me=f.data; kb=me.shape_keys.key_blocks; n=len(me.vertices)
    bv=[body.matrix_world@v.co for v in body.data.vertices]; T=BVHTree.FromPolygons(bv,[tuple(p.vertices) for p in body.data.polygons])
    B=np.zeros(n*3,dtype=np.float32); kb['Basis'].data.foreach_get('co',B); B=B.reshape(-1,3).astype(np.float64)
    C=_cards(f); rep={}
    if 'brow_kiri' in kb: f.shape_key_remove(kb['brow_kiri'])
    k=f.shape_key_add(name='brow_kiri',from_mix=False); co=B.copy()
    for S in ('P','M'):
        nm='まゆ'+S; idx=C[nm]; xc,zc,w,h=_ink_center(f,nm,idx,B); s=1.0 if xc>0 else -1.0; ph=math.radians(ANG)*s
        for i in idx:
            dx,dz=B[i,0]-xc,B[i,2]-zc
            x=xc+math.cos(ph)*dx-math.sin(ph)*dz-s*DXIN; z=zc+math.sin(ph)*dx+math.cos(ph)*dz+DZ
            hit=None
            for ox,oz in ((0,0),(0.003,0),(-0.003,0),(0,0.003),(0,-0.003)):
                r=T.ray_cast(Vector((x+ox,B[i,1]-0.3,z+oz)),Vector((0,1,0)),1.0)
                if r[0] is not None and (hit is None or r[0].y<hit): hit=r[0].y
            co[i]=(x,(hit-(D+0.0003*4)) if hit is not None else B[i,1],z)
        rep[nm]=(round(xc,4),round(zc,4),round(w,4),round(h,4))
    k.data.foreach_set('co',co.ravel().astype(np.float32)); me.update(); return rep
def bind():
    arm=bpy.data.objects['候補6_骨_106']; ex=arm.data.vrm_addon_extension.vrm1.expressions
    def setb(e,spec):
        for i in reversed(range(len(e.morph_target_binds))):
            if e.morph_target_binds[i].index not in spec: e.morph_target_binds.remove(i)
        have={b.index:b for b in e.morph_target_binds}
        for key,w in spec.items():
            b=have.get(key)
            if b is None:
                b=e.morph_target_binds.add(); b.node.mesh_object_name=FACE; b.index=key
            b.weight=w
    setb(ex.preset.angry,{'brow_angry':1.0,'eye_angry':1.0,'mouth_he':1.0})
    setb(ex.preset.sad,{'brow_sad':1.0,'eye_sad':1.0,'mouth_komari':1.0})
    return {n:[(b.index,round(b.weight,2)) for b in getattr(ex.preset,n).morph_target_binds] for n in ('angry','sad')}

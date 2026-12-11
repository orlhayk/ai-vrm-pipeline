# 依頼116 段5: 顔の部品を「板」として作り直す。
#  - 表情ごとの見た目を正面から撮る（06_face_bake.py の shoot）
#  - 板は、撮った四角を 2.5mm の格子にして、顔の肌へ +Y の光線で乗せる。肌の前 D が「見える」、肌の後ろ D が「かくれる」。
#  - 形のキー(シェイプキー)で板を前後に動かす。キーが 0.5 をこえると肌をまたいで切りかわる。
import bpy,json,math
from mathutils import Vector
from mathutils.bvhtree import BVHTree
from mathutils.kdtree import KDTree
exec(open('./work/mcp_workspace/116_vrm/06_face_bake.py').read())
exec(open('./work/mcp_workspace/116_vrm/01_flat_mtoon.py').read())
BODY='候補6 v3 段1 仕上げ直し'
D=0.0012; STEP=0.0025; OBJ='顔の部品_VRM'
HIDE=0.03   # かくす板は肌の後ろ3cm（頭の中）。肌のすぐ後ろだと、口や目のすき間から見える（修正15番）
EYE={'P':{'白目':'目84_白目','黒目':'目84_黒目','まぶた':['目84_まぶた','目84_二重'],'all':PARTS['目R']},
     'M':{'白目':'目87L_白目','黒目':'目87L_黒目','まぶた':['目87L_まぶた','目87L_二重'],'all':PARTS['目L']}}
MOUTH=('あ','い','う','え','お','にっこり')
def union(a,b): return (min(a[0],b[0]),max(a[1],b[1]),min(a[2],b[2]),max(a[3],b[3]),min(a[4],b[4]))
def bake_all():
    """絵を全部撮る。戻り値 cards: name -> dict(reg, tex, layer, kind)"""
    prep_scene(); cards={}
    for S,e in EYE.items():
        set_face(); R=region(e['all'])
        for st in ('まばたき','笑い目','じと目','おどろき'):
            set_face(**{st:1.0}); R=union(R,region(e['all']))
        set_face()
        for nm,show,layer in (('白目',[e['白目']],0),('黒目',[e['黒目']],1),('まぶた',e['まぶた'],2)):
            p,_=shoot('目%s_%s'%(S,nm),show,R); cards['目%s_%s'%(S,nm)]=dict(reg=R,tex=p,layer=layer,kind='open',side=S)
        for st in ('まばたき','笑い目','じと目','おどろき'):
            set_face(**{st:1.0}); p,_=shoot('目%s_%s'%(S,st),e['all'],R); cards['目%s_%s'%(S,st)]=dict(reg=R,tex=p,layer=3,kind=st,side=S)
        set_face()
    set_face(); R=region(PARTS['口'])
    for st in MOUTH:
        set_face(**{st:1.0}); R=union(R,region(PARTS['口']))
    set_face(); p,_=shoot('口_ふつう',PARTS['口'],R); cards['口_ふつう']=dict(reg=R,tex=p,layer=2,kind='mouth0')
    for st in MOUTH:
        set_face(**{st:1.0}); p,_=shoot('口_'+st,PARTS['口'],R); cards['口_'+st]=dict(reg=R,tex=p,layer=3,kind=st)
    set_face()
    for S,nm in (('P','まゆ87_R'),('M','まゆ87_L')):
        R=region([nm],margin=0.008); p,_=shoot('まゆ'+S,[nm],R); cards['まゆ'+S]=dict(reg=R,tex=p,layer=4,kind='brow',side=S,src=nm)
    json.dump(cards,open(FDIR+'cards.json','w'),ensure_ascii=False,indent=1)
    return cards
def eval_pts(name):
    dg=bpy.context.evaluated_depsgraph_get(); e=bpy.data.objects[name].evaluated_get(dg)
    return [e.matrix_world@v.co for v in e.data.vertices]
def measure():
    """視線とまゆの動きを、今の部品から測る"""
    prep_scene(); M={'look':{},'brow':{}}
    for S,e in EYE.items():
        set_face(); a=eval_pts(e['黒目'])
        for k in ('視線_外','視線_内','視線_上','視線_下'):
            set_face(**{k:1.0}); b=eval_pts(e['黒目'])
            if len(a)==len(b):
                d=sum(((q-p) for p,q in zip(a,b)),Vector())/len(a); M['look'][S+k]=(d.x,d.z)
    for S,nm in (('P','まゆ87_R'),('M','まゆ87_L')):
        set_face(); a=eval_pts(nm)
        for k in ('まゆ_上げ','まゆ_下げ','まゆ_怒り','まゆ_困り'):
            set_face(**{k:1.0}); b=eval_pts(nm)
            if len(a)==len(b): M['brow'][S+k]=([(p.x,p.z) for p in a],[(q.x-p.x,q.z-p.z) for p,q in zip(a,b)])
    set_face(); return M
def build(cards,M):
    body=bpy.data.objects[BODY]
    vs=[body.matrix_world@v.co for v in body.data.vertices]
    bvh=BVHTree.FromPolygons(vs,[tuple(p.vertices) for p in body.data.polygons])
    def skin_y(x,z,y0):
        # 肌の位置。口の切れ目や目のくぼみ（幅2mmほどの深い穴）へ板が落ちないよう、まわり3mmで一番手前を取る（修正15番）
        best=None
        for ox,oz in ((0,0),(0.003,0),(-0.003,0),(0,0.003),(0,-0.003)):
            h=bvh.ray_cast(Vector((x+ox,y0,z+oz)),Vector((0,1,0)),1.0)
            if h[0] is not None and (best is None or h[0].y<best): best=h[0].y
        return best
    old=bpy.data.objects.get(OBJ)
    if old: bpy.data.objects.remove(old)
    V=[];F=[];UV=[];MI=[];info=[]     # info: 頂点ごとの (card名, 肌のy)
    names=list(cards.keys())
    for ci,nm in enumerate(names):
        c=cards[nm]; x0,x1,z0,z1,ymin=c['reg']
        nx=max(2,int(math.ceil((x1-x0)/STEP))); nz=max(2,int(math.ceil((z1-z0)/STEP))); base=len(V)
        last=None
        for j in range(nz+1):
            for i in range(nx+1):
                u=i/nx; v=j/nz; x=x0+(x1-x0)*u; z=z0+(z1-z0)*v
                ys=skin_y(x,z,ymin-0.3)
                if ys is None: ys=(last if last is not None else ymin)
                last=ys
                V.append(Vector((x,ys,z))); info.append((nm,ys));
        for j in range(nz):
            for i in range(nx):
                a=base+j*(nx+1)+i; F.append((a,a+1,a+nx+2,a+nx+1)); MI.append(ci)
                UV.append([(i/nx,j/nz),((i+1)/nx,j/nz),((i+1)/nx,(j+1)/nz),(i/nx,(j+1)/nz)])
    me=bpy.data.meshes.new(OBJ); me.from_pydata([tuple(v) for v in V],[],F); me.update()
    uv=me.uv_layers.new(name='vrm_uv')
    for p,uvs,mi in zip(me.polygons,UV,MI):
        p.material_index=mi; p.use_smooth=True
        for li,t in zip(p.loop_indices,uvs): uv.data[li].uv=t
    o=bpy.data.objects.new(OBJ,me); bpy.context.scene.collection.objects.link(o)
    # 置き場所: 見える板は 肌の前 D、かくれる板は 肌の後ろ D。層ごとに 0.3mm ずつ前へ
    def front(nm): return -(D+0.0003*cards[nm]['layer'])
    shown={nm:(cards[nm]['kind'] in ('open','mouth0','brow')) for nm in names}
    for v,(nm,ys) in zip(me.vertices,info):
        v.co.y=ys+(front(nm) if shown[nm] else HIDE)
    T=2*D+0.0012     # 動かす長さ（層のぶんの余りを足す）
    o.shape_key_add(name='Basis')
    basis=[v.co.copy() for v in me.vertices]
    def key(name):
        kb=o.shape_key_add(name=name,from_mix=False)
        for i,c in enumerate(basis): kb.data[i].co=c      # 新しいキーは前のキーの形を引きつぐので、必ず元の形へ戻す
        return kb
    def move(kb,nm,dy=0.0,dx=0.0,dz=0.0):
        for v,(n2,ys) in zip(me.vertices,info):
            if n2==nm:
                p=kb.data[v.index].co; p.y+=(math.copysign(HIDE-front(nm),dy) if dy else 0.0); p.x+=dx; p.z+=dz   # 前後の動きは「見える位置⇔頭の中」の長さ
    for S in ('P','M'):
        opens=['目%s_白目'%S,'目%s_黒目'%S,'目%s_まぶた'%S]; alts=['笑い目','じと目','おどろき']
        kb=key('blink_'+S)
        for n in opens: move(kb,n,dy=T)
        move(kb,'目%s_まばたき'%S,dy=-T)
        for a in alts: move(kb,'目%s_%s'%(S,a),dy=T)
        for a in alts:
            kb=key({'笑い目':'smile_','じと目':'jito_','おどろき':'wide_'}[a]+S)
            for n in opens: move(kb,n,dy=T)
            move(kb,'目%s_%s'%(S,a),dy=-T)
    eng={'あ':'aa','い':'ih','う':'ou','え':'ee','お':'oh'}
    for st in ('あ','い','う','え','お'):
        kb=key(eng[st]); move(kb,'口_ふつう',dy=T); move(kb,'口_にっこり',dy=T); move(kb,'口_'+st,dy=-T)
    kb=key('nikkori'); move(kb,'口_ふつう',dy=T); move(kb,'口_にっこり',dy=-T)
    # 視線: 黒目の板を横・たてへ。キャラの左(+x)を見る = Pの目は外、Mの目は内
    for name,(kp,km) in {'lookLeft':('視線_外','視線_内'),'lookRight':('視線_内','視線_外'),'lookUp':('視線_上','視線_上'),'lookDown':('視線_下','視線_下')}.items():
        kb=key(name)
        for S,k in (('P',kp),('M',km)):
            d=M['look'].get(S+k)
            if d:      # 動かした先でも肌に沿わせる（顔は丸いので、横へ動かすだけだと肌の下へもぐる）
                nm='目%s_黒目'%S
                for v,(n2,ys) in zip(me.vertices,info):
                    if n2==nm:
                        pt=kb.data[v.index].co; x=pt.x+d[0]; z=pt.z+d[1]
                        y2=skin_y(x,z,ys-0.3)
                        y2=(y2 if y2 is not None else ys)+front(nm)
                        pt.x=x; pt.z=z; pt.y=y2
    # まゆ: 元の部品の点の動きを、近い点から写す
    for bk,en in (('まゆ_上げ','brow_up'),('まゆ_下げ','brow_down'),('まゆ_怒り','brow_angry'),('まゆ_困り','brow_sad')):
        kb=key(en)
        for S in ('P','M'):
            d=M['brow'].get(S+bk)
            if not d: continue
            pts,dl=d; kd=KDTree(len(pts))
            for i,(x,z) in enumerate(pts): kd.insert((x,0,z),i)
            kd.balance()
            for v,(n2,ys) in zip(me.vertices,info):
                if n2=='まゆ'+S:
                    co,i,dist=kd.find((v.co.x,0,v.co.z)); w=max(0.0,1-dist/0.006)
                    p=kb.data[v.index].co; p.x+=dl[i][0]*w; p.z+=dl[i][1]*w
    # 材質
    for ci,nm in enumerate(names):
        m=bpy.data.materials.get('V_'+nm) or bpy.data.materials.new('V_'+nm); m.use_nodes=True
        img=bpy.data.images.load(cards[nm]['tex'],check_existing=True); img.reload()
        to_mtoon(m,(1,1,1),(1,1,1),0.0,(0,0,0),img=img,alpha='BLEND')
        x=m.vrm_addon_extension.mtoon1.extensions.vrmc_materials_mtoon
        x.render_queue_offset_number=cards[nm]['layer']; x.transparent_with_z_write=False
        me.materials.append(m)
    g=o.vertex_groups.new(name='head'); g.add(list(range(len(me.vertices))),1.0,'REPLACE')
    md=o.modifiers.new('骨','ARMATURE'); md.object=arm; o.parent=arm
    return o.name,len(me.vertices),[k.name for k in me.shape_keys.key_blocks]

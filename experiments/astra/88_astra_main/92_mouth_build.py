"""口92。通常Pythonで実行するとPIL素材を生成。Blenderのexecでは同じ定義で口だけを構築。"""
import json
import math
import sys
from pathlib import Path

ROOT=Path('./work/mcp_workspace/88_astra_main')
ASSETS=ROOT/'92_mouth'
NAMES=('あ','い','う','え','お','にっこり')
IDS=('a','i','u','e','o','smile')
COLS=48  # 片側の列数。中央を合わせた後は左右の最終列が同一点を共有する。
ROWS={'ink':6,'inside':16}
TEX_W=768
REST_X=((462.,507.),(517.,562.))

def smooth(x):
    x=min(1.,max(0.,x))
    return x*x*(3-2*x)

def coefficients(values):
    """スライダー合計で開きの段階、比率で行き先を決める。Blender側のドライバーも同式。"""
    total=sum(values);t=min(1.,total)
    join,opening=phases(t)
    mid=join*(1-opening)
    weights=[v/total if total else 0 for v in values]
    return (1-mid-opening,mid,opening),weights

def lerp(a,b,k):return a+(b-a)*k

def sample1(seq,x):
    x=max(0,min(len(seq)-1,x));i=int(x)
    return lerp(seq[i],seq[min(len(seq)-1,i+1)],x-i)

def lin(x):
    x=x/255
    return x/12.92 if x<=.04045 else ((x+.055)/1.055)**2.4

def srgb(x):
    x=max(0,min(1,x))
    return round(255*(12.92*x if x<.0031308 else 1.055*x**(1/2.4)-.055))

def generate_assets():
    from PIL import Image, ImageChops
    from statistics import median
    import runpy
    ASSETS.mkdir(exist_ok=True)
    old=ROOT/'90_assets';cfg=runpy.run_path(str(ROOT/'90_mouth_settings.py'))
    meta=cfg['metadata']()
    original=Image.open(old/'mouth90_neutral.png').convert('RGB')
    clean=Image.open(old/'mouth_clean_rgb.png').convert('RGB')
    erase=Image.open(old/'mouth_erase_mask.png').convert('L')
    underlying=Image.composite(clean,original,erase)
    rest_trace=[]
    for i in range(original.width):
        ys=range(132,202)
        signal=[max(0,underlying.getpixel((i,j))[1]-original.getpixel((i,j))[1]-4)**2 for j in ys]
        rest_trace.append(sum((j+.5)*w for j,w in zip(ys,signal))/sum(signal) if sum(signal)>80 else None)
    strong=[i for i,v in enumerate(rest_trace) if v is not None]
    for i,v in enumerate(rest_trace):
        if v is None:rest_trace[i]=rest_trace[min(strong,key=lambda j:abs(i-j))]
    def neutral_y(x):
        return 676+sample1(rest_trace,(x-424)*4-.5)/4
    def split_x(side,k):
        return lerp(*REST_X[side],k)
    # 不透明の唇色と被覆率を独立にして、α0の黒を絵に混ぜない。
    # 中立から肌への色差を線形光で分離すると、同じ肌に重ねた時の色が戻る。
    ink_image=Image.new('RGB',original.size)
    ink_mask=Image.new('L',original.size)
    for y in range(112,220):
        for x in range(144,570):
            c=tuple(lin(a) for a in original.getpixel((x,y)))
            b=tuple(lin(a) for a in underlying.getpixel((x,y)))
            a=max((j-i)/max(1e-6,j) if i<j else (i-j)/max(1e-6,1-j) for i,j in zip(c,b))
            if a<=.003:continue
            a=min(1,math.ceil(a*255)/255)
            ink_image.putpixel((x,y),tuple(srgb(j+(i-j)/a) for i,j in zip(c,b)))
            ink_mask.putpixel((x,y),round(a*255))
    # 安定した色を透明外へ拡張（色平均は取らない）。
    def extend(im,mask):
        for x in range(im.width):
            used=[y for y in range(im.height) if mask.getpixel((x,y))>20]
            if used:
                for y in range(im.height):
                    if mask.getpixel((x,y))<=2:
                        im.putpixel((x,y),im.getpixel((x,min(used,key=lambda j:abs(j-y)))))
    def strip(im,x,y0,y1,h):
        return im.transform((1,h),Image.Transform.AFFINE,(0,0,x,0,(y1-y0)/h,y0),Image.Resampling.BILINEAR)
    def save(name,col,alpha):
        extend(col,alpha)
        col.save(ASSETS/(name+'_rgb.png'));alpha.save(ASSETS/(name+'_mask.png'))
    for label in ('omega','pen'):
        col=Image.new('RGB',(TEX_W,80));alpha=Image.new('L',col.size)
        for i in range(TEX_W):
            u=(i+.5)/TEX_W;side=int(u>=.5);k=2*u-side
            x=split_x(side,k)
            if label=='pen':
                # 中心の切れ目をつなぐインクはωの内側の実線。端の毛筆状の細りは残す。
                x=(lerp(lerp(462,499,k),min(x,498),.55) if side==0
                   else lerp(lerp(525,562,k),max(x,526),.55))
            y=neutral_y(x)
            for src,dst in ((ink_image,col),(ink_mask,alpha)):
                dst.paste(strip(src,(x-424)*4,(y-6-676)*4,(y+6-676)*4,80),(i,0))
            if label=='pen':
                # ωの白ハイライトは中立の肌に属する。暗い口線だけを開口の縁へ運ぶ。
                sx=max(0,min(original.width-1,int((x-424)*4)))
                for j in range(80):
                    sy=round((y-6+(j+.5)*12/80-676)*4-.5)
                    contrast=underlying.getpixel((sx,sy))[1]-original.getpixel((sx,sy))[1]
                    alpha.putpixel((i,j),round(alpha.getpixel((i,j))*smooth((contrast-3)/24)))
        save(label,col,alpha)
    def bounds(mask):
        return mask.point(lambda v:255 if v>=128 else 0).getbbox()
    target={}
    for name,stem in zip(NAMES,IDS):
        directory=ROOT/'91_assets' if stem=='smile' else old
        rgb=Image.open(directory/(stem+'_rgb.png')).convert('RGB')
        alpha=Image.open(directory/(stem+'_mask.png')).convert('L')
        box=cfg['pose_box']('B',name,1,meta)
        l,top,r,bot=bounds(alpha)
        sx=(box[2]-box[0])/rgb.width;sy=(box[3]-box[1])/rgb.height
        # 外側1元絵pxの余白。幅の基準は既存口の50%輪郭。
        xmin=box[0]+l*sx-1;xmax=box[0]+r*sx+1
        lo=[];hi=[]
        for x in range(alpha.width):
            ys=[j for j in range(alpha.height) if alpha.getpixel((x,j))>=128]
            lo.append(ys[0]+.5 if ys else None);hi.append(ys[-1]+.5 if ys else None)
        good=[x for x,v in enumerate(lo) if v is not None]
        for x in range(len(lo)):
            if lo[x] is None:
                near=min(good,key=lambda j:abs(j-x))
                lo[x]=hi[x]=(lo[near]+hi[near])/2
        teeth=[]
        for x,(first,last) in enumerate(zip(lo,hi)):
            candidates=[]
            if stem in ('a','i','e'):
                for j in range(int(first),min(rgb.height,math.ceil(lerp(first,last,.72)))):
                    r0,g0,b0=rgb.getpixel((x,j))
                    if g0>215 and max(r0,g0,b0)-min(r0,g0,b0)<32:
                        candidates.append(j+.5)
            fallback={'a':.19,'i':.52,'e':.23}.get(stem,.34)
            teeth.append(max(candidates) if candidates else lerp(first,last,fallback))
        teeth=[sum(w*sample1(teeth,i+d) for d,w in [(-1,.2),(0,.6),(1,.2)]) for i in range(len(teeth))]
        lip={}
        if stem in ('u','o'):
            for x in good:
                ys=[y+.5 for y in range(int(lo[x]),int(hi[x])+1)
                    if rgb.getpixel((x,y))[1]<170 and alpha.getpixel((x,y))>=128]
                if ys:lip[x]=ys[0]
        def target_col(u):
            gx=lerp(xmin,xmax,u)
            ix=(gx-box[0])/sx
            y0=box[1]+sample1(lo,ix-.5)*sy;y1=box[1]+sample1(hi,ix-.5)*sy
            boundary=min(y1+.95,max(y0-.95,box[1]+sample1(teeth,ix-.5)*sy))
            return gx,y0,y1,ix,boundary
        cols=[];h=160
        if stem!='smile':
            pic=Image.new('RGB',(TEX_W,h));msk=Image.new('L',pic.size)
            for i in range(TEX_W):
                gx,y0,y1,ix,boundary=target_col((i+.5)/TEX_W)
                a=(y0-1.5-box[1])/sy;b=(y1+1.5-box[1])/sy
                middle=(boundary-box[1])/sy
                for src,dst in ((rgb,pic),(alpha,msk)):
                    dst.paste(strip(src,ix,a,middle,60),(i,0))
                    dst.paste(strip(src,ix,middle,b,h-60),(i,60))
                if stem=='o' and y1-y0>4:
                    # 元絵の下周には、被覆率とは別に肌へ戻る色が約5元絵px焼き付いている。
                    # 下唇の同じ列の実色を縁まで運び、最終のアンチエイリアスを1回にする。
                    column=[pic.getpixel((i,j)) for j in range(h)]
                    peak=min(range(round(.76*h),round(.94*h)),key=lambda j:column[j][1])
                    strength=smooth((y1-y0-4)/8)
                    for j in range(peak+1,h):
                        donor=column[round(peak+(j-peak)*.13)]
                        pic.putpixel((i,j),tuple(round(lerp(c,d,strength)) for c,d in zip(column[j],donor)))
            if stem=='o':
                # 「お」の下周は元マスクの低α帯が広い。50%輪郭を固定して遷移を狭める。
                msk=msk.point(lambda v:round(255*smooth((v-54)/147)))
            save(stem,pic,msk)
        for side in range(2):
            for i in range(COLS+1):
                k=i/COLS;u=(side+k)/2
                x,yt,yb,_,boundary=target_col(u)
                rx=split_x(side,k);ry=neutral_y(rx)
                if stem=='smile':
                    # ω外側の余白と内側の有効インクを対応付けて端を採用位置に戻す。
                    frac=(u-.030)/.94
                    x=lerp(xmin,xmax,frac)
                    center=(yt+yb)/2
                    mid=(x,center)
                    end=(x,center)
                else:
                    mid=(lerp(xmin-1.4,xmax+1.4,u),716.6+4.5*math.sin(math.pi*u))
                    end=(x,yt+min((yb-yt)*.21,3.8 if stem=='u' else 1.4))
                    if lip:
                        ix=lerp(min(lip)+.4,max(lip)-.4,u)
                        a=int(ix);b=min(max(lip),a+1)
                        end=(box[0]+(ix+.5)*sx,box[1]+lerp(lip[a],lip[b],ix-a)*sy)
                # inkは縦±6pxに86の実線。母音の終端では線を口内の上縁へ幾何的に畳む。
                # 内部ははじめ線の裏で高さ0、開く幅だけ色面が現れる。
                cols.append({'rest':[rx,ry],'mid':mid,'end':end,'inside_x':x,'inside':[yt-1.5,yb+1.5],'tooth':boundary})
        if stem=='smile':
            # 線幅は86のまま。実際のペンの50%縁を91の採用外寸へ合わせる。
            mask=Image.open(ASSETS/'pen_mask.png')
            edges=[]
            for i in range(TEX_W):
                stripbox=mask.crop((i,0,i+1,mask.height)).point(lambda v:255 if v>=128 else 0).getbbox()
                if not stripbox:continue
                u=(i+.5)/TEX_W;side=int(u>=.5);fi=(2*u-side)*COLS
                j=side*(COLS+1)+int(fi)
                a=cols[j]['end'];b=cols[j+1]['end']
                x=lerp(a[0],b[0],fi%1);y=lerp(a[1],b[1],fi%1)
                edges.append((x,y,-6+12*stripbox[1]/mask.height,-6+12*stripbox[3]/mask.height))
            left,right=edges[0][0],edges[-1][0]
            cx=(left+right)/2;cy=(box[1]+box[3])/2
            tx=box[0]+(l+r)*sx/2;ty=box[1]+(top+bot)*sy/2
            def ext(factor):
                return (min(factor*(y-cy)+a for x,y,a,b in edges),max(factor*(y-cy)+b for x,y,a,b in edges))
            low,high=.4,1.5
            for _ in range(18):
                scale=(low+high)/2;u,v=ext(scale)
                if v-u<(bot-top)*sy:low=scale
                else:high=scale
            for column in cols:
                x,y=column['end']
                column['end']=column['mid']=(tx+(x-cx)*(r-l)*sx/(right-left),ty+(y-cy)*scale-(u+v)/2)
        target[stem]=cols
    (ASSETS/'columns.json').write_text(json.dumps(target,separators=(',',':')))

def phases(t):
    ease=lambda v:.5-.5*math.cos(math.pi*min(1.,max(0.,v)))
    return ease(t/.32),ease((t-.22)/.78)

def bounds_for(column,part,phase,smile):
    """正面の列のx,上端y,下端y。PILと実メッシュが共用する。"""
    x,y=column[phase]
    if part=='ink':
        rad=.0001 if phase=='end' and not smile else 6.
        return x,y-rad,y+rad
    if phase=='end' and not smile:
        return column['inside_x'],*column['inside']
    return x,y-.0001,y+.0001

def row_y(col,part,phase,smile,v):
    x,top,bottom=bounds_for(col,part,phase,smile)
    if part=='inside' and phase=='end' and not smile:
        if v<=.375:return lerp(top,col['tooth'],v/.375)
        return lerp(col['tooth'],bottom,(v-.375)/.625)
    return lerp(top,bottom,v)

def build():
    import bpy,bmesh,runpy
    from hashlib import sha256
    from array import array
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    cols=json.loads((ASSETS/'columns.json').read_text())
    common=runpy.run_path(str(ROOT/'89_common.py'))
    ob=bpy.data.objects['口86_絵'];base=bpy.data.meshes['口89_86原型']
    if not base.get('依頼89原型') or ob.data.users!=1:
        raise ValueError('口86原型と単独の口メッシュが必要です')
    uvname=next(u.name for u in base.uv_layers if u.active_render)
    matrix=ob.matrix_world.copy();inv=matrix.inverted()
    wx=lambda x:(x/1024-.49996)/3.0788
    wz=lambda y:(1-y/1024+3.7467)/2.9124
    cap=BVHTree.FromPolygons([matrix@v.co for v in base.vertices],[list(p.vertices) for p in base.polygons])
    body=common['old']['Face']().bvh;ray=Vector((0,1,0))
    def face_y(x,y):
        origin=Vector((wx(x),-1,wz(y)))
        hits=[p.y for b in (cap,body) if (p:=b.ray_cast(origin,ray)[0]) is not None and p.y<-.035]
        if not hits:raise ValueError(f'口が顔の投影域外 {x:.1f} {y:.1f}')
        return min(hits)
    # ほぼ正面の支持面。固定したxでは上下に奥行き差がないので、
    # 45度の投影で「あ」が斜めにせん断されず、「お」の下端もつぶれない。
    def curve(x):return .00018*((x-512)/50)**2
    probes=[]
    for stem,columns in cols.items():
        for col in columns:
            for phase in ('mid','end'):
                for part in ROWS:
                    x,ya,yb=bounds_for(col,part,phase,stem=='smile')
                    for j in range(math.ceil((yb-ya)/2)+1):
                        y=min(yb,ya+2*j)
                        probes.append(face_y(x,y)-curve(x))
    front=min(probes)-.00050
    def position(col,part,phase,v,smile):
        x=bounds_for(col,part,phase,smile)[0];y=row_y(col,part,phase,smile,v)
        depth=face_y(x,y)-.00012 if phase=='rest' else front+curve(x)
        if part=='ink':depth-=.00007
        return inv@Vector((wx(x),depth,wz(y)))
    # 移行中の頂点が古い口のふたに潜る場合は、中間形を必要な量だけ前へ。
    # 端点の寸法・原点の口線位置は変えない。
    push=0.
    for stem,columns in cols.items():
        for col in columns[::3]:
            for part in ROWS:
                for frac in (0.,.5,1.):
                    v0,vm,ve=[matrix@position(col,part,k,frac,stem=='smile') for k in ('rest','mid','end')]
                    for t in (.08,.16,.24,.32,.48,.65,.80):
                        p,q=phases(t);b=p*(1-q)
                        v=v0*((1-p)*(1-q))+vm*b+ve*q
                        gx=(3.0788*v.x+.49996)*1024;gy=(1-v.z*2.9124+3.7467)*1024
                        need=(v.y-face_y(gx,gy)+.00006)/b
                        push=max(push,need)
    ahead=inv.to_3x3()@Vector((0,-push,0))
    mesh=base.copy();mesh.use_fake_user=False;del mesh['依頼89原型']
    work=bpy.data.objects.new('口92_準備',mesh)
    mats=[]
    varnames='abcdgf'
    total='(' + '+'.join(varnames) + ')'
    jp=f'(.5-.5*cos(pi*min(1,{total}/.32)))'
    op=f'(.5-.5*cos(pi*max(0,min(1,({total}-.22)/.78))))'
    def drive(sock,expr,prop='default_value'):
        if len(expr)>252:raise ValueError('ドライバーの式が長すぎます')
        common['drive'](sock,{v:(mesh.shape_keys,n) for v,n in zip(varnames,NAMES)},expr,prop)
    def texture(tree,uv,path,mask=False):
        return common['texture'](tree,uv,path,mask)
    def art_material(part):
        mat=bpy.data.materials.new('口92_'+part);mats.append(mat);mat['依頼92']=True
        mat.use_nodes=True;mat.surface_render_method='DITHERED'
        tree=mat.node_tree;tree.nodes.clear();new=tree.nodes.new;link=tree.links.new
        uv=new('ShaderNodeUVMap');uv.uv_map=uvname
        tr=new('ShaderNodeBsdfTransparent').outputs[0]
        def pair(stem):
            em=new('ShaderNodeEmission')
            link(texture(tree,uv.outputs[0],ASSETS/(stem+'_rgb.png')),em.inputs[0])
            mx=new('ShaderNodeMixShader')
            link(texture(tree,uv.outputs[0],ASSETS/(stem+'_mask.png'),True),mx.inputs[0])
            link(tr,mx.inputs[1]);link(em.outputs[0],mx.inputs[2]);return mx.outputs[0]
        if part=='ink':
            mx=new('ShaderNodeMixShader');drive(mx.inputs[0],f'min(1,max(0,({jp}-.70)/.30))')
            link(pair('omega'),mx.inputs[1]);link(pair('pen'),mx.inputs[2]);surface=mx.outputs[0]
            enabled=f'{total}>0 and (f>0 or {op}<.68)'
        else:
            surface=pair(IDS[0])
            for i,stem in enumerate(IDS[1:-1],1):
                mx=new('ShaderNodeMixShader')
                # 同じ正規化座標の1枚の口内。2種類混ぜても縁や舌が二重にならない。
                drive(mx.inputs[0],varnames[i]+'/max(0.000001,'+'+'.join(varnames[:i+1])+')')
                link(surface,mx.inputs[1]);link(pair(stem),mx.inputs[2]);surface=mx.outputs[0]
            enabled='(a+b+c+d+g)>0 and '+total+'>.22'
        gate=new('ShaderNodeMixShader');drive(gate.inputs[0],enabled)
        link(tr,gate.inputs[1]);link(surface,gate.inputs[2])
        link(gate.outputs[0],new('ShaderNodeOutputMaterial').inputs[0])
        return mat
    try:
        neutral=base.materials[0].copy();neutral['依頼92']=True;mats.append(neutral)
        mesh.materials[0]=neutral
        for _ in ROWS:mesh.materials.append(neutral)
        bm=bmesh.new();lookup=[]
        try:
            bm.from_mesh(mesh);uv=bm.loops.layers.uv[uvname]
            for slot,(part,rows) in enumerate(ROWS.items(),1):
                for side in (0,1):
                    vs={}
                    for i in range(COLS+1):
                        ci=side*(COLS+1)+i;col=cols['a'][ci]
                        for j in range(rows+1):
                            vs[i,j]=bm.verts.new(position(col,part,'rest',j/rows,False))
                    for i in range(COLS):
                        for j in range(rows):
                            order=((i,j),(i,j+1),(i+1,j+1),(i+1,j))
                            f=bm.faces.new([vs[k] for k in order]);f.material_index=slot;f.smooth=True
                            for lp,(u,v) in zip(f.loops,order):
                                lp[uv].uv=((side+u/COLS)/2,1-v/rows)
                    bm.verts.index_update()
                    lookup.extend((vert.index,part,side*(COLS+1)+i,j/rows) for (i,j),vert in vs.items())
            bm.to_mesh(mesh)
        finally:bm.free()
        mesh.update()
        basis=work.shape_key_add(name='Basis',from_mix=False);basis.value=0
        main={}
        for name in NAMES:
            main[name]=work.shape_key_add(name=name,from_mix=False);main[name].value=0
        for n,stem,k in zip(NAMES,IDS,varnames):
            end=main[n]
            mid=work.shape_key_add(name='つながり_'+n,from_mix=False);mid.value=0
            adjust=work.shape_key_add(name='配分_'+n,from_mix=False);adjust.value=0
            adjust.slider_min=-1;adjust.slider_max=1
            for vi,part,ci,v in lookup:
                col=cols[stem][ci]
                mid.data[vi].co=position(col,part,'mid',v,stem=='smile')+ahead
                co=position(col,part,'end',v,stem=='smile')
                end.data[vi].co=co;adjust.data[vi].co=co
            w=f'{k}/max(.000001,{total})'
            drive(mid,w+'*'+jp+'*(1-'+op+')','value')
            drive(adjust,w+'*'+op+'-'+k,'value')
        # 濃い上唇が口内の上縁に着いた時点で厚みを畳み切る。
        # 独立した細い二本目の輪郭が最後まで残るのを防ぐ。
        rim=work.shape_key_add(name='線_上縁へ',from_mix=False);rim.value=0
        for vi,part,ci,v in lookup:
            if part=='ink':
                rim.data[vi].co+=inv.to_3x3()@Vector((0,0,(2*v-1)*(6-.0001)/(1024*2.9124)))
        drive(rim,f'(a+b+c+d+g)/max(.000001,{total})*(min(1,{op}/.68)-{op})','value')
        for slot,part in enumerate(ROWS,1):mesh.materials[slot]=art_material(part)
        tree=neutral.node_tree
        imgs=[n for n in tree.nodes if n.type=='TEX_IMAGE' and n.image]
        node=next((n for n in imgs if 'mouth86' in n.image.filepath),None)
        if node is None:node,=imgs
        node.image=bpy.data.images.load(str(ROOT/'90_assets/mouth90_neutral.png'),check_existing=True)
        dest=[l.to_socket for l in node.outputs['Color'].links]
        new=tree.nodes.new;link=tree.links.new;uv=new('ShaderNodeUVMap');uv.uv_map=uvname
        clean=texture(tree,uv.outputs[0],ROOT/'90_assets/mouth_clean_rgb.png')
        erase=texture(tree,uv.outputs[0],ROOT/'90_assets/mouth_erase_mask.png',True)
        gate=new('ShaderNodeMath');gate.operation='MULTIPLY'
        link(erase,gate.inputs[0]);drive(gate.inputs[1],total+'>0')
        mx=new('ShaderNodeMixRGB');link(gate.outputs[0],mx.inputs[0]);link(node.outputs['Color'],mx.inputs[1]);link(clean,mx.inputs[2])
        for socket in dest:link(mx.outputs[0],socket)
        assert all((mesh.vertices[i].co-v.co).length<1e-7 for i,v in enumerate(base.vertices))
        assert all(v.value==0 for v in mesh.shape_keys.key_blocks)
        digest=sha256();digest.update((ASSETS/'columns.json').read_bytes())
        for f in sorted(ASSETS.glob('*.png')):digest.update(f.read_bytes())
        for block in mesh.shape_keys.key_blocks:
            buf=array('f',[0])*(3*len(block.data));block.data.foreach_get('co',buf)
            digest.update(block.name.encode());digest.update(buf.tobytes())
        buf=array('f',[0])*(2*len(mesh.loops));mesh.uv_layers[uvname].data.foreach_get('uv',buf);digest.update(buf.tobytes())
        mesh['92口_SHA256']=digest.hexdigest();mesh['90_VARIANT']='B'
        print('口92 案B',digest.hexdigest(),'前回',ob.data.get('92口_SHA256'),'支持面の最大離隔mm',round((max(probes)-front)*1000,3),'中間の追加補正mm',round(push*1000,3))
        previous=ob.data;oldm=list(previous.materials)
        ob.data=mesh
        if previous.users==0:bpy.data.meshes.remove(previous)
        for mat in oldm:
            if mat and mat.users==0 and any(mat.get(n) for n in ('依頼92','依頼90','依頼89')):bpy.data.materials.remove(mat)
        mesh.name='口92_連続発音'
        for m,n in zip(mesh.materials,('口92_肌','口92_線','口92_口内')):m.name=n
    finally:
        bpy.data.objects.remove(work,do_unlink=True)
        if mesh.users==0:bpy.data.meshes.remove(mesh)
        for m in mats:
            if m.users==0:bpy.data.materials.remove(m)

if 'bpy' in sys.modules:
    if globals().get('ROOT')==ROOT and globals().get('coefficients') is coefficients:
        build()
    else:
        import runpy
        runpy.run_path(str(ROOT/'92_mouth_build.py'))
elif __name__=='__main__':
    generate_assets()

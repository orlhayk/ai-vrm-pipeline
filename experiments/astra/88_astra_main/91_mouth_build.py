"""90の採用口に、にっこりの線と45度用の奥行き補正を適用。標準は案B。"""
def build(variant):
    import bpy, runpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree
    from array import array
    from hashlib import sha256
    c=runpy.run_path('./work/mcp_workspace/88_astra_main/91_images.py')
    root=c['ROOT']
    if variant not in ('A','B'):
        raise ValueError("VARIANT は 'A' または 'B'")
    ob=bpy.data.objects['口86_絵']
    # 採用版の座標から始める。前回の補正を次の補正の入力にしない。
    runpy.run_path(str(root/'90_mouth_build.py'),init_globals={'VARIANT':variant})
    mesh=ob.data
    updates=c['match_pair'](mesh.materials[1],'smile','smile')
    old=runpy.run_path(str(root/'88_face_common.py'))
    body=old['Face']().bvh
    matrix=ob.matrix_world.copy()
    inverse=matrix.inverted()
    base=bpy.data.meshes['口89_86原型']
    cap=BVHTree.FromPolygons([matrix@v.co for v in base.vertices],[list(p.vertices) for p in base.polygons])
    keys=mesh.shape_keys
    key=keys.key_blocks['にっこり']
    cfg=runpy.run_path(str(root/'90_mouth_settings.py'))
    box=cfg['pose_box'](variant,'にっこり',1,cfg['metadata']())
    uv=next(layer for layer in mesh.uv_layers if layer.active_render)
    grid={}
    for p in mesh.polygons:
        if p.material_index!=1: continue
        for li in p.loop_indices:
            u,v=uv.data[li].uv
            grid[round(40*u),round(36*(1-v))]=mesh.loops[li].vertex_index
    if len(grid)!=41*37:
        raise ValueError('依頼90の笑顔の格子に一致しません')
    # 90の笑顔だけは旧版の面に直接沿っていて、斜視で口角の列間隔が偏る。
    # 元の90のUVから毎回投影し直し、上下・左右の寸法を保存して奥行きのみ制限。
    dx=(box[2]-box[0])/(1024*3.0788*40)
    target={}
    max_slope=[0.,0.]
    for j in range(37):
        gy=box[1]+(box[3]-box[1])*j/36
        z=(1-gy/1024+3.7467)/2.9124
        pos=[]
        for i in range(41):
            gx=box[0]+(box[2]-box[0])*i/40
            x=(gx/1024-.49996)/3.0788
            hits=[b.ray_cast(Vector((x,-1,z)),Vector((0,1,0)))[0] for b in (body,cap)]
            depths=[p.y for p in hits if p is not None and p.y<-.035]
            if not depths:raise ValueError(f'笑顔の投影域外 {gx},{gy}')
            pos.append(min(depths)-.00055)
        slope=lambda row:max(abs(b-a)/dx for a,b in zip(row,row[1:]))
        max_slope[0]=max(max_slope[0],slope(pos))
        for i in range(1,41):pos[i]=min(pos[i],pos[i-1]+.55*dx)
        for i in range(39,-1,-1):pos[i]=min(pos[i],pos[i+1]+.55*dx)
        # 浅く平滑化。元の支持面より奥に入れない。
        padded=[pos[0]]*2+pos+[pos[-1]]*2
        sm=[sum(a*b for a,b in zip(padded[i:i+5],(1,4,6,4,1)))/16 for i in range(41)]
        offset=max(0,max(b-a for a,b in zip(pos,sm)))
        sm=[v-offset for v in sm]
        max_slope[1]=max(max_slope[1],slope(sm))
        for i in range(41):
            x=(box[0]/1024-.49996)/3.0788+i*dx
            target[grid[i,j]]=inverse@Vector((x,sm[i],z))
    for vi,co in target.items():
        key.data[vi].co=co
    # 90の正面ではどちらも鉛直。45度では上部から下部へ中心が右へ
    # ずれる。下の行が奥へ後退する分だけカメラ側に戻す（X/Z不変）。
    # 補正はあ1.4mm・お0.8mm以内。形の中間でも同じ割合を二重に足さない。
    import math
    updated_grid={}
    for p in mesh.polygons:
        if p.material_index!=2:continue
        for li in p.loop_indices:
            u,v=uv.data[li].uv
            updated_grid[round(40*u),round(36*(1-v))]=mesh.loops[li].vertex_index
    if len(updated_grid)!=41*37:raise ValueError('依頼90の四母音の格子に一致しません')
    toward=inverse.to_3x3()@Vector((0,-1,0))
    basis=keys.reference_key
    tilt={}
    for label,limit in [('あ',.0014),('お',.0008)]:
        end=keys.key_blocks[label]
        changes={}
        for t in (*cfg['STEPS'],1.):
            inter=keys.key_blocks[f'曲面_{label}_{round(t*1000)}'] if t<1 else None
            depth=[]
            for j in range(37):
                v=updated_grid[20,j]
                rest=basis.data[v].co
                co=rest.lerp(end.data[v].co,t)
                if inter:co+=inter.data[v].co-rest
                depth.append((matrix@co).y)
            top=round(36*cfg['metadata']()[label]['ink_fraction'][1])
            changes[t]=[limit*t*math.tanh(.65*max(0,d-depth[top])/(limit*t)) for d in depth]
        tilt[label]=round(1000*max(changes[1.]),3)
        for (i,j),v in updated_grid.items():
            end.data[v].co+=toward*changes[1.][j]
            for t in cfg['STEPS']:
                inter=keys.key_blocks[f'曲面_{label}_{round(t*1000)}']
                inter.data[v].co+=toward*(changes[t][j]-t*changes[1.][j])
    for node,image in updates:node.image=image
    buf=array('f',[0])*(3*len(key.data));key.data.foreach_get('co',buf)
    digest=sha256(buf.tobytes())
    for label in ('あ','お'):
        for name in (label,*(f'曲面_{label}_{round(t*1000)}' for t in cfg['STEPS'])):
            keys.key_blocks[name].data.foreach_get('co',buf)
            digest.update(buf.tobytes())
    sig=digest.hexdigest()
    print('口91',variant,'補正3形の署名',sig,'笑顔の横方向の奥行き勾配（旧・新）',max_slope,'母音奥行き補正mm',tilt)
    mesh['91口補正_SHA256']=sig
build(locals().get('VARIANT',globals().get('VARIANT','B')))

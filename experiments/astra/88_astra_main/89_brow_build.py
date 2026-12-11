def build():
    import runpy
    from math import ceil
    c=runpy.run_path('./work/mcp_workspace/88_astra_main/89_common.py')
    lib=c['old'];face=lib['Face'](); layers=[]
    for side in ('R','L'):
        box=c['G']['brows'][side]['box']
        x0,y0,x1,y1=box;nx,ny=ceil((x1-x0)/2),ceil((y1-y0)/2)
        grid=[[(x0+i*(x1-x0)/nx,y0+j*(y1-y0)/ny) for i in range(nx+1)] for j in range(ny+1)]
        name='まゆ87_'+side
        ob,idx=lib['make_layer'](face,name,grid,box,.00045)
        mat=c['art_material']('色89_'+name,ob.data.uv_layers.active.name,{'眉':'brow_'+side},None)
        ob.data.materials.append(mat)
        for kind in ('まゆ_上げ','まゆ_下げ','まゆ_怒り','まゆ_困り'):
            g=[[c['brow_xy'](kind,side,x,y,box) for x,y in row] for row in grid]
            lib['key'](face,ob,idx,kind,g,.00045)
            # 中間も顔に合わせる。額の曲率のため、端点を結ぶ直線との深さの差を補う。
            keys=ob.data.shape_keys
            base=keys.reference_key
            end=keys.key_blocks[kind]
            for t in (.25,.5,.75):
                correction=ob.shape_key_add(name=f'曲面_{kind}_{int(t*100)}',from_mix=False)
                correction.value=0
                for (j,i),vi in idx.items():
                    x,y=grid[j][i]
                    tx,ty=g[j][i]
                    p=face.point(x+t*(tx-x),y+t*(ty-y),.00045)
                    if p is not None:
                        rest=base.data[vi].co
                        correction.data[vi].co=rest+(p-rest.lerp(end.data[vi].co,t))
                c['drive'](correction,{'b':(keys,kind)},f'max(0,1-4*abs(b-{t}))','value')
        layers.append((name,ob))
    c['install'](layers,'まゆの試作_87')
build()

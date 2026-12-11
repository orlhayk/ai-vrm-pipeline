"""一つの眼につき一枚の曲面。99の元の肌の穴を同じ三角形で閉じる。"""
from importlib import import_module
import numpy as np
from PIL import Image
def append(d,src,ex,stats):
    E=import_module('102_eyes');B=E.B;G=B.B
    _,_,raised,_=E.setup()
    for side,x0,x1 in [('L',-.084,-.008),('R',.008,.084)]:
        name='102_眼'+side;scale=16/20
        # 99: x=-20..20, y=-20..40; guard a full nearest-sampler texel at each edge.
        lo=np.array([-17,-17]);nx,ny=35,51
        xx,yy=np.meshgrid(np.arange(nx)+lo[0],np.arange(ny)+lo[1]);dx=np.floor(xx/scale+.503).astype(int).clip(-21,21);dy=np.floor(yy/scale+.503).astype(int).clip(-21,41)
        positions=[];tables=[];cap=[];capix=[]
        for source,part in raised.items():
            if not source.startswith('99_眼'+side):continue
            xyz,uv,ix,colors=part;im=np.array(src.image(src.prim(source)['material']).convert('RGB'));h,w=im.shape[:2]
            for i,(u,v) in enumerate(np.floor(uv[::4]*[w,h]).astype(int)):
                rgb=im[v+dy,u+dx];mask=np.max(abs(rgb.astype('i2')-colors[i]),axis=2)>3
                if not mask.any():continue
                positions.extend(xyz[i*4:i*4+4]);tables.append(np.dstack((rgb,mask.astype('B')*255)))
            orig,_,idx=src.geo(source);capix.extend(idx+len(cap));cap.extend(orig)
        cols=min(4096//nx,int(np.ceil(np.sqrt(len(tables)*ny/nx))));rows=(len(tables)+cols-1)//cols
        atlas=np.zeros((rows*ny,cols*nx,4),'B');uv=[];faces=[]
        for j,table in enumerate(tables):
            y,x=divmod(j,cols);atlas[y*ny:(y+1)*ny,x*nx:(x+1)*nx]=table
            uv.extend([((x*nx-lo[0]+.503)/atlas.shape[1],(y*ny-lo[1]+.503)/atlas.shape[0])]*4)
            faces.extend(4*j+i for i in (0,1,2,0,2,3))
        skinmat=next(i for i,m in enumerate(d.data['materials']) if m['name']=='102_頭')
        skin=np.asarray(cap);skinuv=np.column_stack((3.0788*skin[:,0]+.49996,1-(2.9124*skin[:,1]-3.7467)))
        G.attach(d,name+'_下の肌',skin,skinuv,capix,skinmat)
        mat=G.material(d,name,Image.fromarray(atlas),'MASK',lookup=True);d.data['materials'][mat]['alphaCutoff']=.5
        G.attach(d,name,positions,uv,faces,mat)
        for k,(x,y) in B.C.old['eye_vectors'](side).items():
            ex[k]['textureTransformBinds'].append(dict(material=mat,scale=[1,1],offset=[x*scale/atlas.shape[1],y*scale/atlas.shape[0]]))
        stats[side]=dict(cells=len(tables),size=[atlas.shape[1],atlas.shape[0]],steps=16)

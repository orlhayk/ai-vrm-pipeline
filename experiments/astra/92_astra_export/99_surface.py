"""Divide original skin triangles into disjoint painted cells, retaining their exact planes."""
from collections import defaultdict
import numpy as np

def split(poly,axis,edge):
    lo=[];hi=[]
    for i,b in enumerate(poly):
        a=poly[i-1];da=a[axis]-edge;db=b[axis]-edge
        if da*db<0:
            q=a+(b-a)*(da/(da-db));q[axis]=edge
            lo.append(q);hi.append(q)
        if db<=0:lo.append(b)
        if db>=0:hi.append(b)
    return lo,hi

class Batch:
    def __init__(self):self.points=[];self.uvs=[];self.indices=[];self.vertices={}
    def polygon(self,poly,paint=None):
        if len(poly)<3:return 0.
        ids=[];area=0.
        for v in poly:
            pos=tuple(float(x) for x in v[:3]);uv=tuple(v[3:]) if paint is None else paint
            vertex=(tuple(round(x,9) for x in pos),tuple(round(float(x),9) for x in uv))
            if vertex not in self.vertices:
                self.vertices[vertex]=len(self.points);self.points.append(pos);self.uvs.append(uv)
            ids.append(self.vertices[vertex])
        for j in range(1,len(ids)-1):
            a,b,c=(np.asarray(poly[k][:3]) for k in (0,j,j+1))
            d=np.linalg.norm(np.cross(b-a,c-a))*.5
            if d>1e-17:
                self.indices.extend((ids[0],ids[j],ids[j+1]));area+=d
        return area

def clip_head(p,u,indices,charts):
    skin=Batch();painted=defaultdict(Batch);total=written=0.
    verts=np.column_stack((p,u))
    for t in np.asarray(indices).reshape(-1,3):
        tri=list(verts[t]);a,b,c=(v[:3] for v in tri);normal=np.cross(b-a,c-a)
        total+=np.linalg.norm(normal)*.5
        xy=np.asarray([v[:2] for v in tri]);low=xy.min(0);high=xy.max(0)
        chart=next((ch for ch in charts if normal[2]>0 and min(v[2] for v in tri)>.012 and
                    np.all(high>ch['lo']) and np.all(low<ch['hi'])),None)
        if chart is None:
            written+=skin.polygon(tri);continue
        lo,hi,rows,cols=chart['lo'],chart['hi'],chart['h'],chart['w']
        poly=tri
        for dim in (0,1):
            outside,poly=split(poly,dim,lo[dim]);written+=skin.polygon(outside)
            poly,outside=split(poly,dim,hi[dim]);written+=skin.polygon(outside)
        if len(poly)<3:continue
        pitch=(hi-lo)/[cols,rows]
        first=np.maximum(0,np.floor((low-lo)/pitch).astype(int))
        last=np.minimum([cols-1,rows-1],np.floor((high-lo)/pitch).astype(int))
        for j in range(first[1],last[1]+1):
            strip,poly=split(poly,1,lo[1]+(j+1)*pitch[1])
            for i in range(first[0],last[0]+1):
                cell,strip=split(strip,0,lo[0]+(i+1)*pitch[0])
                if len(cell)<3:continue
                addr=chart['addr'].get((rows-1-j,i))
                if addr is None:written+=skin.polygon(cell)
                else:
                    page,uv=addr
                    written+=painted[chart['name'],page].polygon(cell,uv)
    if abs(total-written)>total*2e-7:raise ValueError(('97 skin area',total,written))
    return skin,painted,dict(source_area_m2=total,partitioned_area_m2=written)

"""候補6・段3順3。固定入力専用。Blender 5.2 同梱 python3.13 で実行。
同じディレクトリの入力を読み、体メッシュとその必須属性だけを差し替える。
GPU 不要。Blender 5.2 の拡張 BHead と属性の構造を入力ハッシュで固定する。
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
import hashlib
import struct
import subprocess
from tempfile import TemporaryDirectory

import numpy as np

ROOT = Path(__file__).resolve().parent
SRC = ROOT / 'kouho6_82_astra_hand_in.blend'
OUT = 'kouho6_82_astra_hand.blend'
CO = 'body_hand_co_82.npy'
TRI = 'body_hand_faces_82.npy'
SOURCE_HASH = 'ade7e8f53460894c96fc28592c2f03c4c3fe80d0eb7de961b424f56df7c14d92'
NAME = '候補6 v3 段1 仕上げ直し'
COLOR = '粘土との差'
HEADER = b'BLENDER17-01v0502'
BH = struct.Struct('<4sIQQQ')
MIRROR = np.array([-1, 1, 1])


def zstd(data, compress=False):
    op = 'zstdCompressSync' if compress else 'zstdDecompressSync'
    js = f"process.stdout.write(require('node:zlib').{op}(require('node:fs').readFileSync(0)))"
    return subprocess.run(['node', '-e', js], input=data, capture_output=True, check=True).stdout


@dataclass
class Block:
    code: bytes
    sdna: int
    ptr: int
    count: int
    data: bytes

    def pack(self):
        return BH.pack(self.code, self.sdna, self.ptr, len(self.data), self.count) + self.data


def patched(data, offset, fmt, *values):
    b = bytearray(data)
    struct.pack_into(fmt, b, offset, *values)
    return bytes(b)


class File:
    def __init__(self, packed):
        raw = zstd(packed)
        assert raw.startswith(HEADER)
        self.blocks = []
        i = len(HEADER)
        while i < len(raw):
            c, t, ptr, size, count = BH.unpack_from(raw, i)
            i += BH.size
            self.blocks.append(Block(c, t, ptr, count, raw[i:i+size]))
            i += size
        assert i == len(raw) and self.blocks[-1].code == b'ENDB'
        obj, = [b for b in self.blocks if b.code == b'OB\0\0'
                and b.data[40:106].split(b'\0')[0] == ('OB'+NAME).encode()]
        self.mesh, = [b for b in self.blocks if b.code == b'ME\0\0'
                      and b.ptr == struct.unpack_from('<Q', obj.data, 560)[0]]
        self.attrs = {}
        i = self.blocks.index(self.mesh) + 1
        while self.blocks[i].code == b'DATA':
            b = self.blocks[i]
            if b.sdna == 72:
                name, array = self.blocks[i-2:i]
                key = name.data[:-1].decode()
                assert name.data[-1] == 0 and struct.unpack_from('<Q', b.data)[0] == array.ptr
                self.attrs[key] = array, b
            i += 1
        self.offsets = self.blocks[i-1]
        assert set(self.attrs) == {COLOR, 'position', '.edge_verts', '.corner_vert',
                                   '.corner_edge', 'material_index', 'sharp_face'}

    def array(self, name, dtype, width=1):
        block, info = self.attrs[name]
        a = np.frombuffer(block.data, dtype).reshape(-1, width)
        assert len(a) == struct.unpack_from('<q', info.data, 16)[0]
        return a if width > 1 else a.ravel()

    def geometry(self):
        p = self.array('position', '<f4', 3)
        cv = self.array('.corner_vert', '<i4')
        edges = self.array('.edge_verts', '<i4', 2)
        ce = self.array('.corner_edge', '<i4')
        offsets = np.frombuffer(self.offsets.data, '<i4')
        assert np.all(np.diff(offsets) >= 3) and offsets[0] == 0 and offsets[-1] == len(cv)
        assert struct.unpack_from('<4i', self.mesh.data, 432) == (len(p), len(edges), len(offsets)-1, len(cv))
        assert np.all((cv >= 0) & (cv < len(p))) and np.all((ce >= 0) & (ce < len(edges)))
        nxt = np.roll(cv, -1)
        nxt[offsets[1:]-1] = cv[offsets[:-1]]
        assert np.array_equal(np.sort(edges[ce], axis=1), np.sort(np.column_stack((cv,nxt)),axis=1))
        return p, [tuple(map(int, cv[a:b])) for a,b in zip(offsets, offsets[1:])]

    def update(self, p, faces, colors, parents):
        # Preserve untouched edges in their original order, including any loose edges.
        oldp, oldfaces = self.geometry()
        oldedges = self.array('.edge_verts', '<i4', 2)
        used = {edge(a,b) for f in oldfaces for a,b in sides(f)}
        needed = {edge(a,b) for f in faces for a,b in sides(f)}
        edges = [tuple(e) for e in oldedges if edge(*e) in needed or edge(*e) not in used]
        ids = {edge(*e):i for i,e in enumerate(edges)}
        ce = []
        for f in faces:
            for a,b in sides(f):
                k = edge(a,b)
                if k not in ids:
                    ids[k] = len(edges)
                    edges.append(k)
                ce.append(ids[k])
        cv = np.concatenate(faces).astype('<i4')
        ofs = np.r_[0, np.cumsum([len(f) for f in faces])].astype('<i4')
        arrays = {'position':p, COLOR:colors, '.edge_verts':np.asarray(edges, '<i4'),
                  '.corner_edge':np.asarray(ce,'<i4'), '.corner_vert':cv,
                  'sharp_face':self.array('sharp_face','u1')[parents],
                  'material_index':self.array('material_index','<i4')[parents]}
        for name, arr in arrays.items():
            block, info = self.attrs[name]
            block.data = arr.tobytes()
            info.data = patched(info.data,16,'<q',len(arr))
        self.offsets.data = ofs.tobytes()
        self.mesh.data = patched(self.mesh.data,432,'<4i',len(p),len(edges),len(faces),len(cv))

    def pack(self):
        return zstd(HEADER + b''.join(b.pack() for b in self.blocks), True)


def edge(a,b):
    return (a,b) if a < b else (b,a)


def sides(f):
    return zip(f, f[1:]+f[:1])


def unit(v):
    return v / np.linalg.norm(v)


def cyclic_interp(ring, theta):
    """Component-wise periodic monotone cubic through all eight original samples.
    Derivative vanishes at an extremum; the width and height stay inside their supports.
    """
    t = (theta * 8 / (2*np.pi)) % 8
    i = int(t)
    t -= i
    a,b,c,d = ring[[(i-1)%8, i%8, (i+1)%8,(i+2)%8]]
    def tangent(v,w):
        return np.divide(2*v*w,v+w,out=np.zeros_like(v),where=(v*w>0))
    return (1+2*t)*(1-t)**2*b + t*(1-t)**2*tangent(b-a,c-b) + t*t*(3-2*t)*c + t*t*(t-1)*tangent(c-b,d-c)


# Positive-hand rings recovered from the input and checked against the original cap order.
def digit_indices():
    middle = list(range(2304,2352))+[2375]+list(range(11181,11188))
    return [np.array(r).reshape(7,8) for r in (
        range(11300,11356), range(2248,2304), middle, range(11188,11244), range(11244,11300))]


class Digit:
    def __init__(self, p, ids):
        self.ids = ids
        self.rings = p[ids].astype(float)
        self.centers = self.rings.mean(axis=1)
        self.axis = unit(self.centers[-1]-self.centers[0])
        self.side = unit(np.cross([0,0,1],self.axis))
        self.up = np.cross(self.axis,self.side)
        self.frame = np.array([self.side,self.up,self.axis])
        self.local = (self.rings-self.centers[:,None,:]) @ self.frame.T

    def surface(self, t, angle, radius):
        i = min(5,int(t))
        w = t-i
        center = (1-w)*self.centers[i] + w*self.centers[i+1]
        section = (1-w)*cyclic_interp(self.local[i],angle) + w*cyclic_interp(self.local[i+1],angle)
        # A small rounded rim on the terminal cap. Its apex reaches the original axial support plane.
        recess = .00065*max(0.,4*(t-5.75))*(1-np.sqrt(max(0.,1-radius**2)))
        tip_support = (1-radius)*self.local[-1,:,2].max() if t==6 else 0.
        return center + radius*section @ self.frame + (tip_support-recess)*self.axis


def refine(p, faces, digits):
    """Two Catmull-Clark steps on one hand. Boundary edges remain unsplit.
    Each new point stores the original color interpolation lineage for both hands.
    A disk parameter is used only on the terminal cap; elsewhere angle is periodic.
    """
    # Two dissolved diagonals span distinct walls at the thumb web. Restore their
    # original quad strips before subdivision so averaging stays on the correct wall.
    patch = []
    for k,f in faces:
        if k in (26022,26663):
            assert len(f)==6
            patch.extend([(k,f[:4]),(k,(f[0],)+f[3:])])
        else:
            patch.append((k,f))
    faces = patch
    coords = {i:p[i].astype(float) for _,f in faces for i in f}
    # The original web folds back into the first thumb ring. Allow space at its
    # two palm-side anchors; the thumb ring and the finger centerline stay fixed.
    for v in (2224,2235):
        coords[v] += [.0035,.0045,0]
    wall = {2224:np.array([0.,1.]),2235:np.array([0.,0.]),
            2236:np.array([1.,1.]),2247:np.array([1.,0.])}
    st = {int(v):(d,float(t),np.exp(2j*np.pi*j/8))
          for d,digit in enumerate(digits) for t,row in enumerate(digit.ids) for j,v in enumerate(row)}
    webs = {v:(p[v,0],p[v,1]) for v in [2236,2237,2238,2239,2240,2241,2242,2245,2246,2247]}
    lineage = {}
    serial = len(p)

    def parameter(vs, cap):
        tags = [st.get(v) for v in vs]
        if any(t is None for t in tags) or len({t[0] for t in tags})!=1:
            return None
        d = tags[0][0]
        a = sum(t[2] for t in tags)/len(tags)
        if not cap:
            a /= abs(a)
        return d, sum(t[1] for t in tags)/len(tags), a

    def new(vs, point, cap=False):
        nonlocal serial
        idx = serial
        serial += 1
        coords[idx] = point
        lineage[idx] = tuple(vs)
        if all(v in wall for v in vs):
            wall[idx] = np.mean([wall[v] for v in vs],axis=0)
        if all(v in webs for v in vs) and len({webs[v][1] for v in vs})==1:
            webs[idx] = webs[vs[0]]
        tag = parameter(vs,cap)
        if tag is not None:
            st[idx] = tag
        return idx

    for _ in range(2):
        adj = defaultdict(list)
        around = defaultdict(list)
        links = defaultdict(set)
        centers = []
        caps = []
        for k,(_,f) in enumerate(faces):
            centers.append(np.mean([coords[v] for v in f],axis=0))
            caps.append(all(v in st and st[v][1]==6 for v in f))
            for v,w in sides(f):
                adj[edge(v,w)].append(k)
                around[v].append(k)
                links[v].add(w)
                links[w].add(v)
        fixed = {v for e,fs in adj.items() if len(fs)==1 for v in e}
        assert max(map(len,adj.values()))==2
        moved = {}
        for v,fs in around.items():
            if v in fixed:
                continue
            n = len(fs)
            avg_f = np.mean([centers[k] for k in fs],axis=0)
            avg_n = np.mean([coords[w] for w in links[v]],axis=0)
            # Fade the smoothing close to the fixed wrist rim.
            strength = np.clip((coords[v][0]-.500)/.022,0,1)
            moved[v] = coords[v] + strength*(avg_f+avg_n-2*coords[v])/n
        mids = {}
        for (v,w),fs in adj.items():
            if len(fs)==2:
                k,l = fs
                mids[v,w] = new([v,w],(coords[v]+coords[w]+centers[k]+centers[l])/4, caps[k] and caps[l])
        fresh = []
        for k,(parent,f) in enumerate(faces):
            c = new(f,centers[k],caps[k])
            for j,v in enumerate(f):
                w = f[(j+1)%len(f)]
                after = mids.get(edge(v,w))
                before = mids.get(edge(f[j-1],v))
                poly = tuple(i for i in (v,after,c,before) if i is not None)
                if len(poly)>=3:
                    fresh.append((parent,poly))
                if after is None:
                    fresh.append((parent,(v,w,c)))
        coords.update(moved)
        for v,(along,height) in wall.items():
            # Preserve the palm silhouette facing the thumb across the middle of
            # the rounded side. Fade into the curved web and dorsal/palmar rims.
            weight = min(1.,along*4)*(1.-(2*height-1)**4)
            target_y = p[2224,1]-.05*(coords[v][0]-.560)
            coords[v][1] += weight*(target_y-coords[v][1])
        for v,xy in webs.items():
            coords[v][:2] = xy
        for v,(d,t,a) in st.items():
            # All non-cap samples have radius one.
            coords[v] = digits[d].surface(t,np.angle(a),min(1.,abs(a)))
        faces = fresh
    return coords,faces,lineage,set(st)|set(webs),{v for v,tag in st.items() if tag[0]==0}


def triangulate(f,p):
    """Ear clipping for projected concave polygons; keep a valid quad's 0-2 diagonal."""
    if len(f)==3:
        return [f]
    pts = p[list(f)].astype(float)
    pts -= pts[0].copy()
    normal = np.cross(pts,np.roll(pts,-1,axis=0)).sum(0)
    ax = np.argmax(np.abs(normal))
    a,b = (ax+1)%3,(ax+2)%3
    x,y = pts[:,a], pts[:,b]*np.sign(normal[ax])
    def area(i,j,k):
        return (x[j]-x[i])*(y[k]-y[i])-(x[k]-x[i])*(y[j]-y[i])
    if len(f)==4:
        if area(0,1,2)>=0 and area(0,2,3)>=0:
            return [(f[0],f[1],f[2]),(f[0],f[2],f[3])]
        return [(f[1],f[2],f[3]),(f[1],f[3],f[0])]
    remaining = list(range(len(f)))
    result = []
    while len(remaining)>3:
        for k,j in enumerate(remaining):
            i,l = remaining[k-1],remaining[(k+1)%len(remaining)]
            if area(i,j,l)<=1e-16:
                continue
            if any(min(area(i,j,h),area(j,l,h),area(l,i,h))>=-1e-16 for h in remaining if h not in (i,j,l)):
                continue
            break
        else:
            # Degenerate or self-crossing projection in the input: most convex ear.
            k=max(range(len(remaining)),key=lambda s:area(remaining[s-1],remaining[s],remaining[(s+1)%len(remaining)]))
            i,j,l=remaining[k-1],remaining[k],remaining[(k+1)%len(remaining)]
        result.append((f[i],f[j],f[l]))
        del remaining[k]
    result.append(tuple(f[i] for i in remaining))
    return result


def fit_web_gaps(p, pp, source, refined, digits, protected):
    """Fit the Y silhouettes of the original webbing at fixed X, without moving
    any modeled finger ring. Cross-section points are linear in their edge endpoints.
    A small mesh Laplacian penalty spreads these local adjustments smoothly.
    """
    digit_for = {i:d for d,digit in enumerate(digits) for i in digit.ids.ravel()}
    label = {}
    for k,f in source:
        ds = {digit_for[i] for i in f if i in digit_for}
        assert len(ds)<=1
        label[k] = next(iter(ds),-1)
    def by_digit(faces, points):
        out = defaultdict(set)
        for k,f in faces:
            for t in triangulate(f,points):
                for a,b in sides(t):
                    out[label[k]].add(edge(a,b))
        return {k:np.array(sorted(es)) for k,es in out.items()}
    old = by_digit(source,p)
    new = by_digit(refined,pp)
    candidates = sorted({int(v) for es in new.values() for v in es.ravel()
                         if v not in protected and
                         (.579<pp[v,0]<.590)})
    index = {v:i for i,v in enumerate(candidates)}
    def supports(points,edges,x):
        A,B = edges.T
        ax,bx=points[A,0],points[B,0]
        hit=(ax<x)!=(bx<x)
        A,B,ax,bx=A[hit],B[hit],ax[hit],bx[hit]
        t=(x-ax)/(bx-ax)
        y=(1-t)*points[A,1]+t*points[B,1]
        return [(float(y[i]),int(A[i]),int(B[i]),float(t[i])) for i in (y.argmin(),y.argmax())]
    targets=[]
    for x in np.arange(.58012,.5902,.00032):
        for d in range(1,5):
            for bound in (0,1):
                targets.append((x,d,bound,supports(p,old[d],x)[bound][0]))
    links = defaultdict(set)
    for _,f in refined:
        for a,b in sides(f):
            links[a].add(b)
            links[b].add(a)
    regular = np.eye(len(index))*.055
    for i,v in enumerate(candidates):
        regular[i,i] += .42
        for w in links[v]:
            if w in index:
                regular[i,index[w]] -= .42/len(links[v])
    original_y=pp[candidates,1].astype(float)
    for _ in range(5):
        rows=[]; delta=[]
        for x,d,bound,goal in targets:
            y,a,b,t=supports(pp,new[d],x)[bound]
            row=np.zeros(len(index))
            if a in index: row[index[a]]+=1-t
            if b in index: row[index[b]]+=t
            if np.any(row):
                rows.append(row); delta.append(goal-y)
        A=np.vstack([rows,regular])
        b=np.r_[delta,regular@(original_y-pp[candidates,1])]
        change=np.linalg.lstsq(A,b,rcond=None)[0]
        pp[candidates,1] += .75*change

def transverse_loops(points,faces,x):
    # The curving thumb web can intersect the same X plane on two branches.
    # Follow the actual connected contours instead of using parent-face labels.
    connections=defaultdict(set)
    for _,f in faces:
        if min(points[v,0] for v in f)>=x or max(points[v,0] for v in f)<=x:
            continue
        for tri in triangulate(f,points):
            hit=[edge(a,b) for a,b in sides(tri) if (points[a,0]<x)!=(points[b,0]<x)]
            if len(hit)==2:
                a,b=hit
                connections[a].add(b)
                connections[b].add(a)
    loops=[]
    seen=set()
    for e in connections:
        if e in seen: continue
        part={e}
        todo=[e]
        while todo:
            adjacent=connections[todo.pop()]-part
            part.update(adjacent)
            todo.extend(adjacent)
        seen.update(part)
        loops.append(np.array(sorted(part)))
    assert len(loops)==2
    return sorted(loops,key=lambda es:points[es,1].mean())


def preserve_thumb_clearance(p,source,pp,cc,refined,mirror,thumb_skin):
    """Add cross sections within the free thumb web. Translate the palm-facing
    silhouette at each section by the measured gap error, fading across the palm.
    The thumb itself retains the rounded surface and all longitudinal landmarks.
    """
    def gap(points,faces,x):
        thumb,palm=transverse_loops(points,faces,x)
        def extrema(es):
            a,b=es.T
            t=(x-points[a,0])/(points[b,0]-points[a,0])
            return (1-t)*points[a,1]+t*points[b,1]
        inner=extrema(palm).min()
        outer=extrema(thumb).max()
        return inner-outer,inner,outer
    levels=np.array([.56255,.5628,.5632,.5640,.5651,.5663,.5671,.5678,.5682,
                     .5690,.5703,.5720,.5740,.5760],dtype='<f4').astype(float)
    records=[]
    old,new=p.astype(float),pp.astype(float)
    for j,x in enumerate(levels):
        if j in (0,len(levels)-1):
            records.append((0.,0.,-.001))
            continue
        before,_,_=gap(old,source,x)
        after,inner,outer=gap(new,refined,x)
        assert after>0 and before>0
        records.append((before-after,inner,outer))
    xyz=list(pp)
    col=list(cc)
    triangles=[(k,t) for k,f in refined for t in triangulate(f,pp)]
    for level in levels:
        cuts={}
        def cut(a,b):
            e=edge(a,b)
            if e not in cuts:
                pos=xyz[a].astype(float); end=xyz[b].astype(float)
                frac=(level-pos[0])/(end[0]-pos[0])
                if frac<1e-7: return a
                if frac>1-1e-7: return b
                v=len(xyz)
                cuts[e]=v
                if a in thumb_skin and b in thumb_skin:
                    thumb_skin.add(v)
                mirror[v]=v+1
                co=(pos+frac*(end-pos)).astype('<f4')
                co[0]=level
                xyz.extend([co,(co*MIRROR).astype('<f4')])
                for u,w in ((a,b),(mirror[a],mirror[b])):
                    col.append(((1-frac)*col[u]+frac*col[w]).astype('<f4'))
            return cuts[e]
        fresh=[]
        for k,t in triangles:
            if min(xyz[v][0] for v in t)>=level or max(xyz[v][0] for v in t)<=level:
                fresh.append((k,t))
                continue
            low=[]; high=[]
            for a,b in sides(t):
                ax,bx=xyz[a][0],xyz[b][0]
                if ax<=level: low.append(a)
                if ax>=level: high.append(a)
                if min(ax,bx)<level<max(ax,bx):
                    v=cut(a,b)
                    low.append(v); high.append(v)
            for poly in (low,high):
                cleaned=list(dict.fromkeys(poly))
                if len(cleaned)>=3:
                    fresh.append((k,tuple(cleaned)))
        triangles=fresh
    pp=np.asarray(xyz,'<f4')
    gap_delta,palm_y,thumb_y=np.array(records).T
    for a,b in mirror.items():
        x,y,_=pp[a]
        if a not in thumb_skin and levels[0]<x<levels[-1]:
            inner=np.interp(x,levels,palm_y)
            outer=np.interp(x,levels,thumb_y)
            if y>=(inner+outer)*.5:
                u=np.clip((y-inner)/.019,0,1)
                pp[a,1]+=np.interp(x,levels,gap_delta)*(1-u*u*(3-2*u))
        pp[b]=pp[a]*MIRROR
    # Triangulate strips only once, so successive cuts do not subdivide diagonals.
    triangles=[(k,t) for k,f in triangles for t in triangulate(f,pp)]
    return pp,np.asarray(col,'<f4'),triangles


def build(blend):
    p, faces = blend.geometry()
    color = blend.array(COLOR, '<f4', 4)
    pos = [(k,f) for k,f in enumerate(faces) if min(p[v,0] for v in f)>=.50]
    neg = {frozenset(f):k for k,f in enumerate(faces) if max(p[v,0] for v in f)<=-.50}
    lookup = {tuple(v):i for i,v in enumerate(p) if v[0]<=-.50}
    mirror = {i:lookup[tuple(v*MIRROR)] for i,v in enumerate(p) if v[0]>=.50}
    peer = {k:neg[frozenset(mirror[v] for v in f)] for k,f in pos}
    assert len(set(peer.values()))==len(neg)==len(pos)==379
    digits = [Digit(p,r) for r in digit_indices()]
    for digit in digits:
        assert frozenset(digit.ids[-1]) in {frozenset(f) for _,f in pos}
    coords, refined, lineage, protected, thumb_skin = refine(p,pos,digits)
    n = len(lineage)
    pp = np.empty((len(p)+2*n,3),'<f4')
    pp[:len(p)] = p
    cc = np.empty((len(pp),4),'<f4')
    cc[:len(p)] = color
    for v,old in lineage.items():
        mirror[v] = v+n
        cc[v] = np.mean(cc[list(old)],axis=0)
        cc[mirror[v]] = np.mean(cc[[mirror[i] for i in old]],axis=0)
    for v,xyz in coords.items():
        pp[v] = xyz
        pp[mirror[v]] = xyz*MIRROR
    fit_web_gaps(p,pp,pos,refined,digits,protected)
    for v,w in mirror.items():
        pp[w] = pp[v]*MIRROR
    pp,cc,refined = preserve_thumb_clearance(p,pos,pp,cc,refined,mirror,thumb_skin)
    groups = defaultdict(list)
    for k,f in refined:
        for tri in triangulate(f,pp):
            groups[k].append(tri)
            groups[peer[k]].append(tuple(mirror[i] for i in reversed(tri)))
    ff,parents = [],[]
    for k,f in enumerate(faces):
        patch = groups.get(k,[f])
        ff.extend(patch)
        parents.extend([k]*len(patch))
    assert np.array_equal(p[np.abs(p[:,0])<.50],pp[:len(p)][np.abs(p[:,0])<.50])
    assert np.min(abs(pp[len(p):,0]))>=.50
    assert all(np.array_equal(pp[i]*MIRROR,pp[j]) for i,j in mirror.items())
    blend.update(pp,ff,cc,parents)
    return pp,ff,mirror


def main():
    source = SRC.read_bytes()
    assert hashlib.sha256(source).hexdigest()==SOURCE_HASH
    model = File(source)
    pp,ff,mirror = build(model)
    tt = np.array([t for f in ff for t in triangulate(f,pp)],'<i4')
    with TemporaryDirectory(dir=ROOT,prefix='.82-save-') as tmp:
        dest=Path(tmp)
        (dest/OUT).write_bytes(model.pack())
        np.save(dest/CO,pp,allow_pickle=False)
        np.save(dest/TRI,tt,allow_pickle=False)
        reopened=File((dest/OUT).read_bytes())
        p2,f2=reopened.geometry()
        assert np.array_equal(p2,np.load(dest/CO)) and ff==f2
        assert np.array_equal(np.load(dest/TRI),[t for f in f2 for t in triangulate(f,p2)])
        original=File(source)
        allowed={id(reopened.mesh),id(reopened.offsets)}
        for pair in reopened.attrs.values():
            allowed.update(map(id,pair))
        assert len(reopened.blocks)==len(original.blocks)
        for a,b in zip(original.blocks,reopened.blocks):
            assert (a.code,a.sdna,a.ptr,a.count)==(b.code,b.sdna,b.ptr,b.count)
            if id(b) not in allowed:
                assert a.data==b.data
        assert reopened.mesh.data[:432]+reopened.mesh.data[448:]==original.mesh.data[:432]+original.mesh.data[448:]
        for name in (CO,TRI,OUT):
            (dest/name).replace(ROOT/name)
    print('vertices, polygons, triangles, mirrored pairs:',len(pp),len(ff),len(tt),len(mirror))


def contours(p,f,axis,s):
    # Intersect triangles in model space; chain matching endpoints into connected contours.
    f=f[(p[f,0].min(1)>.485)]
    P=p[f].astype(float)
    proj=P@axis-s
    use=(proj.min(1)<0)&(proj.max(1)>=0)
    P=P[use]; proj=proj[use]
    seg={}
    for X,H in zip(P,proj):
        hits=[]
        for a,b in ((0,1),(1,2),(2,0)):
            if (H[a]<0)!=(H[b]<0):
                hits.append(X[a]+H[a]/(H[a]-H[b])*(X[b]-X[a]))
        if len(hits)==2:
            a,b=hits
            ka,kb=tuple(a.round(8)),tuple(b.round(8))
            seg.setdefault(ka,set()).add(kb);seg.setdefault(kb,set()).add(ka)
    groups=[]
    seen=set()
    for k in seg:
        if k in seen:continue
        part=set([k]);stack=[k]
        while stack:
            cur=stack.pop()
            for n in seg[cur]-part:
                part.add(n);stack.append(n)
        seen.update(part); groups.append(np.array(list(part)))
    return groups

def intersections(p,T):
    T=T[p[T,0].max(1)>.495]
    V=p[T].astype(float)
    low=V.min(1); hi=V.max(1)
    order=np.argsort(low[:,0])
    low,hi,T,V=low[order],hi[order],T[order],V[order]
    hits=[]
    def pierce(seg,tri):
        # Strict transverse segment/triangle intersections, excluding coplanar contacts.
        e1=tri[:,1]-tri[:,0];e2=tri[:,2]-tri[:,0]
        hit=np.zeros(len(tri),bool)
        for a,b in [(0,1),(1,2),(2,0)]:
            ray=seg[:,b]-seg[:,a]
            h=np.cross(ray,e2)
            det=(h*e1).sum(1)
            inv=np.divide(1.,det,out=np.zeros_like(det),where=abs(det)>1e-15)
            delta=seg[:,a]-tri[:,0]
            u=inv*(delta*h).sum(1)
            cr=np.cross(delta,e1)
            v=inv*(ray*cr).sum(1)
            t=inv*(e2*cr).sum(1)
            eps=1e-7
            hit|=(u>eps)&(v>eps)&(u+v<1-eps)&(t>eps)&(t<1-eps)
        return hit
    for idx,box in enumerate(hi):
        a=idx+1; b=np.searchsorted(low[:,0],box[0],side='right')
        ids=np.nonzero(((low[a:b,1:]<=box[1:])&(hi[a:b,1:]>=low[idx,1:])).all(1))[0]+a
        if not len(ids):continue
        ids=ids[~np.any(T[ids,:,None]==T[idx,None,:],axis=(1,2))]
        if not len(ids):continue
        S=np.broadcast_to(V[idx],V[ids].shape)
        for j in ids[pierce(S,V[ids])|pierce(V[ids],S)]:
            hits.append((T[idx],T[j],(V[idx].mean(0)+V[j].mean(0))/2))
    return hits

def angles(p,t,lo,hi):
    tris=t[(p[t,0].min(1)>.49)]
    n=np.cross(p[tris[:,1]]-p[tris[:,0]],p[tris[:,2]]-p[tris[:,0]])
    n/=np.maximum(1.e-18,np.linalg.norm(n,axis=1)[:,None])
    adj=defaultdict(list)
    for k,f in enumerate(tris.tolist()):
        for a,b in sides(f):adj[edge(a,b)].append(k)
    normals=np.array([v for (a,b),v in adj.items() if lo<(p[a,0]+p[b,0])*.5<hi and len(v)==2])
    return np.quantile(np.degrees(np.arccos(np.clip((n[normals[:,0]]*n[normals[:,1]]).sum(1),-1,1))),[.5,.9,.95,.99,1])

def check_and_report():
    original = SRC.read_bytes()
    assert hashlib.sha256(original).hexdigest() == SOURCE_HASH
    old_file = File(original)
    new_file = File((ROOT/OUT).read_bytes())
    p,f = old_file.geometry()
    q,g = new_file.geometry()
    F = np.asarray([t for poly in f for t in triangulate(poly,p)],'<i4')
    G = np.load(ROOT/TRI,allow_pickle=False)
    assert np.array_equal(np.load(ROOT/CO,allow_pickle=False),q)
    assert np.array_equal(G,[t for poly in g for t in triangulate(poly,q)])
    keep = np.abs(p[:,0])<.50
    assert np.array_equal(q[:len(p)][keep].view('u4'),p[keep].view('u4'))
    def body_faces(fs,pts):
        return [v for v in fs if np.abs(pts[list(v),0]).min()<.50]
    assert body_faces(f,p)==body_faces(g,q)
    borders = []
    for faces,pts,ts in [(f,p,F),(g,q,G)]:
        incidence = Counter(edge(a,b) for poly in faces for a,b in sides(poly))
        borders.append({e:n for e,n in incidence.items() if n!=2})
        h=pts[ts,0].min(1)>=.50
        tri=pts[ts[h]].astype(float)
        assert np.all(np.linalg.norm(np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0]),axis=1)>0)
    assert borders[0]==borders[1]
    left=np.flatnonzero(q[:,0]>=.50)
    right={tuple(q[i]):i for i in np.flatnonzero(q[:,0]<=-.50)}
    mirror={i:right[tuple(q[i]*MIRROR)] for i in left}
    assert len(set(mirror.values()))==len(right)==len(left)
    def oriented(poly):
        start=poly.index(min(poly))
        return poly[start:]+poly[:start]
    plus={oriented(tuple(mirror[v] for v in reversed(poly))) for poly in g if min(q[v,0] for v in poly)>=.5}
    minus={oriented(poly) for poly in g if max(q[v,0] for v in poly)<=-.5}
    assert plus==minus
    crossings=[len(intersections(pts,ts)) for pts,ts in ((p,F),(q,G))]
    assert not crossings[1]
    hand_angle=[angles(pts,ts,.591,.620)[2] for pts,ts in ((p,F),(q,G))]
    palm_angle=[angles(pts,ts,.530,.586)[2] for pts,ts in ((p,F),(q,G))]
    # Width, depth and length are independent measurements on reread geometry.
    rows=[]
    max_thickness=0.
    max_length=0.
    for name,ids in zip(('親指','人差し指','中指','薬指','小指'),digit_indices()):
        digit=Digit(p,ids)
        assert np.array_equal(p[ids[:6]],q[ids[:6]])
        measurements=[]
        for center in digit.centers[1:6]:
            center=center+digit.axis*2e-5
            dims=[]
            for pts,ts in ((p,F),(q,G)):
                loops=contours(pts,ts,digit.axis,center@digit.axis)
                loop=min(loops,key=lambda a:np.linalg.norm(a.mean(0)-center))
                dims.append(np.ptp((loop-center)@digit.frame[:2].T,axis=0)*1000)
            measurements.append(dims)
        measurements=np.array(measurements)
        change=np.max(abs(measurements[:,0]-measurements[:,1]))
        max_thickness=max(change,max_thickness)
        length=[]
        for pts in [p,q]:
            cap=pts[np.linalg.norm(pts-digit.centers[-1],axis=1)<.0045]
            length.append(((cap-digit.centers[0])@digit.axis).max()*1000)
        max_length=max(max_length,abs(length[1]-length[0]))
        pair=[' × '.join(f'{v:.3f}' for v in dims) for dims in measurements[1]]
        cols=[name,*pair,f'{change:.4f}',f'{length[0]:.4f} → {length[1]:.4f}']
        rows.append('<tr>'+''.join('<td>'+v+'</td>' for v in cols)+'</tr>')
    assert max_thickness<.03 and max_length<.001

    def gap_sweep(start,count,expected):
        worst=0.
        minimum=float('inf')
        for x in start+np.arange(count)*.0002:
            results=[]
            for pts,ts in ((p,F),(q,G)):
                loops=sorted(contours(pts,ts,np.array([1.,0.,0.]),x),key=lambda a:a[:,1].mean())
                assert len(loops)==expected+1
                results.append(np.array([b[:,1].min()-a[:,1].max() for a,b in zip(loops,loops[1:])])*1000)
            worst=max(worst,np.max(np.abs(results[0]-results[1])))
            minimum=min(minimum,np.min(results[1]))
        return worst,minimum
    thumb=gap_sweep(.56281,61,1)
    other=gap_sweep(.58021,181,3)
    assert thumb[0]<.1 and other[0]<.02 and min(thumb[1],other[1])>0
    old_types=Counter(map(len,f))
    report=f"""<!doctype html><html lang="ja"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>候補6 v2｜両手の修正と実測</title>
<style>body{{max-width:920px;margin:48px auto;padding:0 22px;color:#242c31;font:16px/1.75 -apple-system,BlinkMacSystemFont,sans-serif}}h1{{font-size:30px}}h2{{margin-top:32px;font-size:21px}}table{{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}}td,th{{padding:8px 10px;border-bottom:1px solid #d9e0de;text-align:left}}th{{background:#eef3f0}}.scroll{{overflow-x:auto}}p{{margin:.7em 0}}code{{overflow-wrap:anywhere}}</style>
<h1>候補6 v2 · 両手の修正と実測</h1>
<p>段3・順3の手の修正版。指の断面を8点から32点に増やし、手の甲から指へ続く面と指先の縁を丸めた。元の各指の中心線に合わせ、反対の手は面の向きも含めて鏡写しにした。制作費は0円。</p>
<h2>表情制作に引き継ぐメッシュ</h2>
<p>体の頂点は <b>{len(p):,} → {len(q):,}</b>。元の頂点番号 0〜{len(p)-1:,} をすべて維持し、新規頂点を末尾に追加した。
|x| &lt; 0.500 m の {keep.sum():,} 頂点は同じ番号で座標がビット単位で一致した。この領域にかかる {len(body_faces(f,p)):,} 面は、面を構成する頂点番号・巻き順・相対順序も一致した。体以外のオブジェクトと画像等のデータブロックは入力とバイト単位で一致した。</p>
<p>入力を数えると {len(f):,} 面のうち、三角形 {old_types[3]:,}、四角形 {old_types[4]:,}、五角形以上 {sum(n for v,n in old_types.items() if v>4):,}。修正後の .blend は {len(g):,} 面。手首より内側にある元の多角面を保持した。座標配列は <code>({len(q)}, 3) float32</code> の物体ローカル座標。面配列は <code>({len(G)}, 3) int32</code> の0始まりで、多角面を台本で三角化して収録した。物体のワールド変換は入力と同一。</p>
<h2>各指の太さと長さ</h2>
<p>単位は mm。元の第1断面と末端断面の中心を結んだ線を指の軸とした。同じ平面で前後の三角形を切り、各指の断面輪郭の横幅と甲側から手のひら側への厚みを測った。表の太さは指の生成位置50%の断面。各平面を指先側へ0.020 mmずらし、頂点をちょうど通る場合の二重計数を避けた。</p>
<div class="scroll"><table><thead><tr><th>指</th><th>修正前の幅 × 厚み</th><th>修正後の幅 × 厚み</th><th>5断面の最大差</th><th>突出長（前 → 後）</th></tr></thead><tbody>{''.join(rows)}</tbody></table></div>
<p>5断面は元形状の生成位置36%、50%、66%、78%、93%。突出長は第1断面（15%）の中心を通る基準面から指先の最遠点までの軸方向距離。5本とも元の6断面の中心と軸方向が一致し、突出長の差は最大 {max_length:.5f} mm。指先の外周を軸方向に0.65 mm丸め、先端を元の到達位置に合わせた。</p>
<h2>すき間・左右差・角ばり</h2>
<p>腕に直交する断面で、隣り合う輪郭の向かい合う端の y 距離を測った。人差し指〜小指は |x| 580.21〜616.21 mm を0.20 mm刻み（181断面×3組）で比較。最大差 {other[0]:.3f} mm、修正後の最小すき間 {other[1]:.3f} mm。親指と手のひらの間は |x| 562.81〜574.81 mm の61断面。最大差 {thumb[0]:.3f} mm、修正後の最小すき間 {thumb[1]:.3f} mm。</p>
<p>片手 {len(mirror):,} 頂点の鏡像座標の最大差は0 mm。左右の対応面は頂点と巻き順が一致した。入力で親指の付け根にあった面の交差は、片側 {crossings[0]} 組から0組に減った。|x| &gt; 495 mm にかかる三角面で、頂点を共有しない面の内部を辺が横切る場合を計数した。新たな開口、3面以上が共有する辺、手の面積ゼロの三角形はいずれも0。</p>
<p>隣接面の法線の折れ角（共有辺ごとの95パーセンタイル）は、指の区間 |x| 591〜620 mm で {hand_angle[0]:.1f}° → {hand_angle[1]:.1f}°、甲から付け根の区間 530〜586 mm で {palm_angle[0]:.1f}° → {palm_angle[1]:.1f}°。いずれも形状の実測値。画面上での最終確認は司令役のMCP撮影時に行う。</p>
<h2>読戻し</h2>
<p>指定入力の SHA-256 を照合し、保存した .blend を再展開した。体の頂点・辺・面・属性の件数、各面の辺と頂点の対応、座標配列・三角面配列との全件一致を確認した。この環境ではBlender本体がMetal初期化で停止するため、アプリでの再オープンと目視は未確認。</p>
<p>再検査は Blender 5.2 同梱の python3.13 で <code>82_astra_hand.py --verify</code> を実行する。</p></html>"""
    (ROOT/'82_astra_hand_report.html').write_text(report,encoding='utf-8')
    print(f'body={keep.sum()} mirror={len(mirror)} thickness max={max_thickness:.5f} mm, '
          f'length max={max_length:.6f} mm, gap max thumb/other={thumb[0]:.5f}/{other[0]:.5f} mm, crossings={crossings}')


if __name__ == '__main__':
    import sys
    if '--verify' not in sys.argv:
        main()
    check_and_report()

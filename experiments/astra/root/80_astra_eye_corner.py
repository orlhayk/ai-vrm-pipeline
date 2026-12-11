"""候補6 v2・依頼80。Blender 5.2 の position 属性の y 成分だけを編集する。

実行: /Applications/Blender.app/Contents/Resources/5.2/python/bin/python3.13 80_astra_eye_corner.py
必要なものはローカルの NumPy と zstd 対応の Node.js。GPU、通信、外部素材は使用しない。
入力固有の ID レイアウトは SHA-256 で固定。保存後に展開し、全バイトを照合する。
"""
import hashlib
import struct
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

ROOT = Path(__file__).resolve().parent
SOURCE = ROOT / "kouho6_80_astra_in.blend"
RESULT = ROOT / "kouho6_80_astra.blend"
ARRAY = ROOT / "body_co_80_astra.npy"
HASH = "a692d74b7bc0d05dee32bdbf24d8d5ca63129427e1325e3d141cae9b4808e8dd"
BODY = "候補6 v3 段1 仕上げ直し"
BOTTOM, TOP = 1429., 1460.  # world z, mm
SIN, COS = np.sin(np.pi / 3), np.cos(np.pi / 3)
GRID = np.arange(-35., 55.01, .5)


def zstd(data, compress=False):
    op = 'zstdCompressSync' if compress else 'zstdDecompressSync'
    code = f"process.stdout.write(require('node:zlib').{op}(require('node:fs').readFileSync(0)))"
    return subprocess.run(['node', '-e', code], input=data, stdout=subprocess.PIPE,
                          check=True, cwd=ROOT).stdout


def body_arrays(raw):
    """Read the named object's data pointer and its mesh attributes in the pinned 5.2 file."""
    assert raw.startswith(b'BLENDER17-01v0502')
    blocks = []
    offset = 17
    while offset < len(raw):
        code, _, ptr, size, _ = struct.unpack_from('<4sIQQQ', raw, offset)
        offset += 32
        blocks.append((code, ptr, offset, size))
        offset += size
    assert offset == len(raw) and blocks[-1][0] == b'ENDB'

    def payload(block):
        _, _, start, size = block
        return raw[start:start + size]

    def id_name(block):
        return payload(block)[40:106].split(b'\0', 1)[0]

    obj, = [b for b in blocks if b[0] == b'OB\0\0' and id_name(b) == b'OB' + BODY.encode()]
    mesh_ptr, = struct.unpack_from('<Q', payload(obj), 560)
    zoff, = struct.unpack_from('<f', payload(obj), 752)
    assert abs(zoff - .019574186) < 1e-8
    mesh_index, = [i for i,b in enumerate(blocks) if b[:2] == (b'ME\0\0', mesh_ptr)]
    parts = []
    for b in blocks[mesh_index+1:]:
        if b[0] != b'DATA':
            break
        parts.append(b)

    def attr(name, dtype, width):
        i, = [j for j,b in enumerate(parts) if b[3] == len(name)+1 and payload(b) == name+b'\0']
        _, _, start, size = parts[i+1]
        return start, np.frombuffer(raw, dtype, size // 4, start).reshape(-1, width)

    start, co = attr(b'position', '<f4', 3)
    _, corners = attr(b'.corner_vert', '<i4', 1)
    corners = corners.ravel()
    faces = np.frombuffer(payload(parts[-1]), '<i4')
    assert faces[0] == 0 and faces[-1] == len(corners) and np.all(np.diff(faces) >= 3)
    assert co.shape == (24132, 3) and corners.min() >= 0 and corners.max() < len(co)
    # Triangulate only in scratch arrays for height measurements. No topology is written.
    triangles = []
    for k in range(2, np.diff(faces).max()):
        first = faces[:-1][np.diff(faces) > k]
        triangles.append(np.column_stack((corners[first], corners[first+k-1], corners[first+k])))
    return start, co, np.concatenate(triangles), zoff


def sample_rows(u, v, z, tri, levels):
    """Outermost mesh intersection at fixed oblique lateral position u and world height z."""
    t = tri[(z[tri].max(1) >= min(levels)) & (z[tri].min(1) <= max(levels)) &
            (v[tri].min(1) > 45)]
    rows = []
    for h in levels:
        a, b, c = t[(z[t].min(1) <= h) & (z[t].max(1) >= h)].T
        det = (u[b]-u[a])*(z[c]-z[a]) - (z[b]-z[a])*(u[c]-u[a])
        keep = np.abs(det) > 1e-10
        a, b, c, det = a[keep], b[keep], c[keep], det[keep]
        du = GRID[:,None] - u[a]
        wb = (du*(z[c]-z[a]) - (h-z[a])*(u[c]-u[a])) / det
        wc = ((u[b]-u[a])*(h-z[a]) - (z[b]-z[a])*du) / det
        inside = (wb >= -1e-8) & (wc >= -1e-8) & (wb+wc <= 1+1e-8)
        values = v[a] + wb*(v[b]-v[a]) + wc*(v[c]-v[a])
        row = np.max(np.where(inside, values, -np.inf), axis=1)
        row[~np.isfinite(row)] = np.nan
        rows.append(row)
    return np.array(rows)


def reference(u, z, rails):
    low_out, low, high, high_out = [np.interp(u, GRID, row) for row in rails]
    span = TOP-BOTTOM
    t = (z-BOTTOM)/span
    lower_tangent = (low-low_out)/4
    upper_tangent = (high_out-high)/4
    hermite = ((1-t)**2*((1+2*t)*low + t*span*lower_tangent)
               + t**2*((3-2*t)*high + (t-1)*span*upper_tangent))
    return .60*((1-t)*low + t*high) + .40*hermite


def fade(q):
    t = np.clip(q, 0, 1)
    return t**3 * (10+t*(-15+6*t))


def repair(co, triangles, zoff):
    x, y, z = co.astype(np.float64).T*1000
    z += zoff*1000
    levels = [BOTTOM-4, BOTTOM, TOP, TOP+4]
    rails = {}
    for side in (1,-1):
        u, v = COS*side*x+SIN*y, SIN*side*x-COS*y
        rails[side] = sample_rows(u, v, z, triangles, levels)
    common = (rails[1]+rails[-1])/2
    weight = (fade((abs(x)-62)/9)*fade((95-abs(x))/4)*fade((z-BOTTOM)/7)*
              fade((TOP-z)/7)*fade((-y-10)/15))
    updated = co.copy()
    for side in (1,-1):
        ids = np.flatnonzero((weight>0) & (side*x>0))
        u = COS*side*x[ids]+SIN*y[ids]
        v = SIN*side*x[ids]-COS*y[ids]
        # Share half the reference across the mirror plane, retaining the local boundary curvature.
        blend = (rails[side]+common)/2
        rows = [np.convolve(row, np.array([1,4,6,4,1])/16, mode='same') for row in blend]
        delta = np.zeros(len(ids))
        for _ in range(10):
            at = u+SIN*delta
            target = reference(at,z[ids],rows)
            slope = (reference(at+.02,z[ids],rows)-reference(at-.02,z[ids],rows))/.04
            # A grazing side wall has little y authority. Bound the step before the spatial fade.
            delta += np.clip((v-COS*delta-target)/np.maximum(COS+SIN*slope,.12),-1,1)
        updated[ids,1] = co[ids,1].astype(float) + weight[ids]*delta/1000
    assert np.isfinite(updated).all()
    return updated


def contour(co, triangles, zoff, side, angle):
    """Max outward silhouette excess over the chord connecting two untouched height slices, mm."""
    x, y, z = co.astype(float).T*1000
    x = side*x
    z += zoff*1000
    t = triangles[(x[triangles].min(1)>46) & (x[triangles].max(1)<100) &
                  (y[triangles].max(1)<0) & (z[triangles].max(1)>=BOTTOM) &
                  (z[triangles].min(1)<=TOP)]
    a,b = np.concatenate((t[:,[0,1]],t[:,[1,2]],t[:,[2,0]])).T
    rad = np.deg2rad(angle)
    outward = x*np.sin(rad)-y*np.cos(rad)
    values = []
    for h in np.arange(BOTTOM,TOP+.01,.25):
        hit = (np.minimum(z[a],z[b])<=h) & (np.maximum(z[a],z[b])>=h) & (z[a]!=z[b])
        i,j = a[hit],b[hit]
        values.append(np.max(outward[i]+(outward[j]-outward[i])*(h-z[i])/(z[j]-z[i])))
    return float(np.max(values-np.linspace(values[0],values[-1],len(values))))


def main():
    packed = SOURCE.read_bytes()
    assert hashlib.sha256(packed).hexdigest() == HASH
    raw = zstd(packed)
    start, co, triangles, zoff = body_arrays(raw)
    updated = repair(co,triangles,zoff)
    moved = updated[:,1] != co[:,1]
    changed = np.flatnonzero(moved)
    assert len(changed)>0 and np.array_equal(co[:,[0,2]],updated[:,[0,2]])
    # Check that the patch meets the earlier socket fill on both sides.
    prior = np.load(ROOT/'eye_fill_idx_76.npy',allow_pickle=False)
    assert all(np.any(moved[prior] & (s*co[prior,0]>0)) for s in (1,-1))
    t = triangles[moved[triangles].any(1)]
    normals = []
    for coords in (co,updated):
        p,q,r = coords[t].astype(float).transpose(1,0,2)
        normals.append(np.cross(q-p,r-p))
    assert np.all(np.sum(normals[0]*normals[1],axis=1)>0), 'Collapsed or flipped face'
    expected = raw[:start]+updated.tobytes()+raw[start+co.nbytes:]
    with TemporaryDirectory(dir=ROOT,prefix='.80-save-') as temp:
        blend = Path(temp)/RESULT.name
        arr = Path(temp)/ARRAY.name
        blend.write_bytes(zstd(expected, compress=True))
        np.save(arr, updated, allow_pickle=False)
        def verify(blend_path,array_path):
            reread = zstd(blend_path.read_bytes())
            assert reread == expected
            _, saved, _, _ = body_arrays(reread)
            assert np.array_equal(saved, np.load(array_path,allow_pickle=False))
        verify(blend,arr)
        # Reruns are idempotent. Refuse to overwrite an unrelated result.
        for staged, dest in ((blend,RESULT),(arr,ARRAY)):
            if dest.exists() and staged.read_bytes()!=dest.read_bytes():
                raise FileExistsError(dest)
        for staged, dest in ((blend,RESULT),(arr,ARRAY)):
            if not dest.exists():
                staged.rename(dest)
        verify(RESULT,ARRAY)
    assert hashlib.sha256(SOURCE.read_bytes()).hexdigest() == HASH
    print('Local float32 coordinates:',co.shape,'; moved:',len(changed))
    for side in (1,-1):
        mask = moved & (side*co[:,0]>0)
        print('Side',side,'vertices',mask.sum(),'max mm',
              np.max(np.abs(updated[mask,1].astype(float)-co[mask,1]))*1000)
        for angle in (45,50,55,60,65,70,75):
            print(angle, *(round(contour(c,triangles,zoff,side,angle),4) for c in (co,updated)))
    print('Read-back OK. All original bytes outside the edited coordinate values match.')


if __name__ == '__main__':
    main()

"""91専用の中立材質によるGLB試験。保存された座標・UV・相対キーを使用する。"""
from array import array
from collections import defaultdict
import io
import json
import math
from pathlib import Path
import runpy
import struct
import subprocess
import tempfile

from PIL import Image

LIB = runpy.run_path(str(Path(__file__).with_name('92_blend_read.py')))
ROOT, BODY = LIB['ROOT'], LIB['BODY']
THREE = Path('./workspace/Documents/Codex/projects/yukkuri-kaisetsu/node_modules/three/build/three.cjs')


def attribute(attrs, name, fmt, count):
    a = attrs[name].ref('data')
    view = a.raw_field('data')
    size = struct.calcsize('<'+fmt)
    if a.typ == 'AttributeSingle' or (a.typ == 'AttributeArray' and a.integer('is_single')):
        return [struct.unpack_from('<'+fmt,view)]*count
    assert a.integer('size') == count and len(view) >= size*count
    return list(struct.iter_unpack('<'+fmt, view[:count*size]))


class Document:
    def __init__(self):
        self.bin = bytearray()
        self.data = {k:[] for k in ('nodes','meshes','materials','textures','images','accessors','bufferViews')}
        self.data.update(asset={'version':'2.0','generator':'kouho6 92 / saved neutral material study'},
                         scene=0, scenes=[{'nodes':[]}], extensionsUsed=['KHR_materials_unlit'],
                         samplers=[{'wrapS':33071,'wrapT':33071}])

    def add(self, group, value):
        items = self.data[group]
        items.append(value)
        return len(items)-1

    def view(self, data, target=None):
        self.bin.extend(b'\0'*(-len(self.bin)%4))
        desc = dict(buffer=0,byteOffset=len(self.bin),byteLength=len(data))
        if target:
            desc['target'] = target
        self.bin.extend(data)
        return self.add('bufferViews',desc)

    def attr(self, rows, typ, *, bounds=False):
        indices = typ == 'SCALAR'
        packed = array('I' if indices else 'f')
        if indices:
            packed.extend(rows)
        else:
            for row in rows:
                packed.extend(row)
        item = dict(type=typ,count=len(rows),componentType=5125 if indices else 5126,
                    bufferView=self.view(packed.tobytes(),34963 if indices else 34962))
        if bounds:
            axes = list(zip(*rows))
            item.update(min=[min(axis) for axis in axes],max=[max(axis) for axis in axes])
        return self.add('accessors',item)

    def material(self, mat, part, slot):
        name = mat.sub('id').string('name')[2:]
        tex = [n.ref('id') for n in mat.ref('nodetree').linked('nodes') if n.string('idname')=='ShaderNodeTexImage']
        fixed_off = part.startswith('目89_') or (part=='口86_絵' and slot>0) or part=='目87L_閉じ目'
        pbr = dict(metallicFactor=0,roughnessFactor=1)
        mode = 'OPAQUE' if part==BODY else 'BLEND'
        if fixed_off:
            pbr['baseColorFactor'] = [1,1,1,0]
        else:
            def load(im):
                packed = next(im.linked('packedfiles'), None)
                if packed:
                    p = packed.ref('packedfile')
                    return Image.open(io.BytesIO(p.raw_field('data')[:p.integer('size')]))
                path = im.string('name')
                return Image.open(LIB['SOURCE'].parent/path[2:] if path.startswith('//') else path)
            image = load(tex[0]).convert('RGBA')
            if part.startswith('まゆ'):
                image.putalpha(load(tex[1]).convert('L'))
            elif part==BODY:
                # 正面投影の絵と肌の明部を合成。向きによる境界は面側で近似。
                cb = next(n.ref('storage') for n in mat.ref('nodetree').linked('nodes')
                          if n.string('idname')=='ShaderNodeValToRGB')
                off = cb.field('data')[0]+cb.b.sizes['CBData']
                rgb = struct.unpack_from('<3f',cb.b.raw,off)
                srgb = tuple(round(255*(1.055*x**(1/2.4)-.055 if x>.0031308 else 12.92*x)) for x in rgb)
                bg = Image.new('RGBA',image.size,srgb+(255,))
                bg.alpha_composite(image)
                image = bg.convert('RGB')
            buf = io.BytesIO()
            image.save(buf,format='PNG')
            im = self.add('images',dict(name=name,mimeType='image/png',bufferView=self.view(buf.getvalue())))
            tx = self.add('textures',dict(source=im,sampler=0))
            pbr['baseColorTexture'] = {'index':tx}
        return self.add('materials',dict(name=name,alphaMode=mode,doubleSided=True,
                         extensions={'KHR_materials_unlit':{}},pbrMetallicRoughness=pbr))

    def save(self):
        self.bin.extend(b'\0'*(-len(self.bin)%4))
        self.data['buffers'] = [dict(byteLength=len(self.bin))]
        info = json.dumps(self.data,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
        info += b' '*(-len(info)%4)
        path = ROOT/'92_顔と頭_試験.glb'
        with tempfile.NamedTemporaryFile(dir=ROOT,delete=False) as f:
            temp = Path(f.name)
            try:
                f.write(struct.pack('<4sIIII',b'glTF',2,28+len(info)+len(self.bin),len(info),0x4E4F534A))
                f.write(info)
                f.write(struct.pack('<II',len(self.bin),0x004E4942)); f.write(self.bin)
                f.flush()
            except BaseException:
                temp.unlink(missing_ok=True)
                raise
        temp.replace(path)
        print('GLB',path,path.stat().st_size)


def normal(points):
    # Newell 法。おもて判定と多角形の平面投影に使う。
    n = [0.,0.,0.]
    for a,b in zip(points,points[1:]+points[:1]):
        for i in range(3):
            j,k = (i+1)%3,(i+2)%3
            n[i] += (a[j]-b[j])*(a[k]+b[k])
    length = math.sqrt(sum(x*x for x in n))
    return [x/length for x in n] if length else n


def earcut(contours):
    if not contours:
        return {}
    js = ("const {ShapeUtils,Vector2}=require(process.argv[1]);"
          "const p=JSON.parse(require('fs').readFileSync(0,'utf8'));"
          "console.log(JSON.stringify(p.map(v=>ShapeUtils.triangulateShape(v.map(x=>new Vector2(...x)),[]))));")
    import shutil
    node = shutil.which('node') or str(sorted((Path.home()/'.nvm/versions/node').glob('*/bin/node'),reverse=True)[0])
    out = subprocess.check_output([node,'-e',js,str(THREE)],input=json.dumps(list(contours.values())).encode())
    return dict(zip(contours,json.loads(out)))


def export_object(doc,ob,name):
    mesh = ob.ref('data')
    attrs = LIB['attributes'](mesh)
    nv,nf,nl = (mesh.integer(f) for f in ('totvert','totpoly','totloop'))
    rawpos = attribute(attrs,'position','3f',nv)
    # この試験は91の親なし・無回転・等倍の16物体だけが対象。
    if (ob.ptr('parent') or ob.read('size','3f') != (1.,1.,1.) or
            any(ob.read('rot','3f')+ob.read('drot','3f')+ob.read('dloc','3f')) or ob.integer('rotmode')!=1):
        raise ValueError(f'{name}: 未対応の変換')
    tx,ty,tz = ob.read('loc','3f')
    corners = [i for i, in attribute(attrs,'.corner_vert','i',nl)]
    offsets = mesh.raw_field('poly_offset_indices').cast('i')
    assert offsets[0]==0 and offsets[-1]==nl
    slots = [i for i, in attribute(attrs,'material_index','i',nf)] if 'material_index' in attrs else [0]*nf
    materials = LIB['mesh_materials'](mesh)
    mat_names = [m.sub('id').string('name')[2:] for m in materials]
    head_slot = mat_names.index(LIB['FACE_MAT']) if name==BODY else None
    uvdata = None if name==BODY else attribute(attrs,mesh.cstring('default_uv_map_attribute'),'2f',nl)
    keys = list(mesh.ref('key').linked('block')) if mesh.ptr('key') else []
    coords = []
    for key in keys:
        assert key.integer('totelem')==nv and not key.string('vgroup')
        coords.append(list(struct.iter_unpack('<3f',key.raw_field('data')[:12*nv])))
    pos = coords[0] if keys else rawpos
    grouped = defaultdict(list)
    contours = {}
    for face,slot in enumerate(slots):
        if head_slot is not None and slot!=head_slot:
            continue
        start,end = offsets[face:face+2]
        grouped[slot].append(face)
        if end-start>4:
            points = [pos[corners[j]] for j in range(start,end)]
            axis = max(range(3),key=lambda i: abs(normal(points)[i]))
            contours[face] = [[p[(axis+1)%3],p[(axis+2)%3]] for p in points]
    extra = earcut(contours)
    prims = []
    for slot,faces in grouped.items():
        verts, uv, indices, mapping = [], [], [], {}
        for face in faces:
            start,end = offsets[face:face+2]
            front = False
            if name==BODY:
                front = normal([pos[corners[j]] for j in range(start,end)])[1]<-.15
            ids = []
            for li in range(start,end):
                vi = corners[li]
                x,_,z = pos[vi]
                if uvdata is not None:
                    u,v = uvdata[li]
                else:
                    u,v = (3.0788*(x+tx)+.49996,2.9124*(z+tz)-3.7467) if front else (0.,0.)
                token = (vi,u,v)
                if token not in mapping:
                    mapping[token] = len(verts)
                    verts.append(vi); uv.append((u,1-v))
                ids.append(mapping[token])
            tris = extra[face] if face in extra else ([(0,1,2),(0,2,3)] if len(ids)==4 else [(0,1,2)])
            # Earcut normalizes projected winding. Restore 3D source winding.
            if face in extra:
                poly = contours[face]
                area = sum(a[0]*b[1]-b[0]*a[1] for a,b in zip(poly,poly[1:]+poly[:1]))
                if area < 0:
                    tris = [(c,b,a) for a,b,c in tris]
                if not tris:
                    raise ValueError(f'頭部の多角形を三角化できません: {face}')
            indices.extend(ids[k] for tri in tris for k in tri)
        xyz = [(pos[v][0]+tx,pos[v][2]+tz,-pos[v][1]-ty) for v in verts]
        attr = dict(POSITION=doc.attr(xyz,'VEC3',bounds=True),TEXCOORD_0=doc.attr(uv,'VEC2'))
        prim = dict(attributes=attr,indices=doc.attr(indices,'SCALAR'),material=doc.material(materials[slot],name,slot))
        if keys:
            targets = []
            for ki,k in enumerate(keys[1:],1):
                base = coords[k.integer('relative')]
                co = coords[ki]
                delta = [(co[v][0]-base[v][0],co[v][2]-base[v][2],base[v][1]-co[v][1]) for v in verts]
                targets.append({'POSITION':doc.attr(delta,'VEC3',bounds=True)})
            prim['targets'] = targets
        prims.append(prim)
    label = '頭_顔の材質の面だけ' if name==BODY else name
    result = dict(name=label,primitives=prims)
    if keys:
        result.update(weights=[0.]*(len(keys)-1),extras={'targetNames':[k.string('name') for k in keys[1:]]})
    mi = doc.add('meshes',result)
    doc.data['scenes'][0]['nodes'].append(doc.add('nodes',dict(name=label,mesh=mi)))


if __name__=='__main__':
    b = LIB['Blend']()
    obs = b.ids(b'OB')
    doc = Document()
    for name in LIB['PARTS']:
        export_object(doc,obs[name],name)
    doc.save()

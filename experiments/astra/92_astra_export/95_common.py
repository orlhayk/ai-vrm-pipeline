"""95専用の入出力。Blenderと外部の撮影・検査で座標と表情を共有。"""
from pathlib import Path
import json
import struct
from tempfile import NamedTemporaryFile

ROOT = Path('./work/mcp_workspace/92_astra_export')
VRM = ROOT/'95_試験.vrm'
SOURCE = ROOT/'入力/kouho6_94.blend'
SOURCE_SHA = '2d1956e4b1765d59a2fba6bbe8739a5b6db663ecb76785c7451f5a372341fc8d'
PYTHON = Path.home()/'Studio/projects/meshy-game-demo-20261117/.venv/bin/python'
EXPRS = ('blink','blinkLeft','blinkRight','aa')
# glTF: +Z 正面、+X 本人の左。座標は関節の絶対位置、単位m。
BONES = {'hips':(None,(0,.82,0)), 'spine':('hips',(0,.99,0)), 'head':('spine',(0,1.34,0))}
for side,sign in [('left',1),('right',-1)]:
    for name,parent,xyz in [('UpperArm','spine',(.13,1.25,0)),('LowerArm','UpperArm',(.34,1.25,0)),
            ('Hand','LowerArm',(.54,1.25,0)),('UpperLeg','hips',(.08,.79,0)),
            ('LowerLeg','UpperLeg',(.08,.42,0)),('Foot','LowerLeg',(.08,.08,.015))]:
        BONES[side+name]=(parent if parent in ('hips','spine') else side+parent,(sign*xyz[0],*xyz[1:]))

def read(path):
    raw=Path(path).read_bytes()
    sig,version,size,jlen,kind=struct.unpack_from('<4sIIII',raw)
    assert sig==b'glTF' and version==2 and size==len(raw) and kind==0x4e4f534a
    blen,btype=struct.unpack_from('<II',raw,20+jlen)
    binary=memoryview(raw)[28+jlen:]
    assert btype==0x004e4942 and len(binary)==blen
    return json.loads(raw[20:20+jlen]),binary

def view(doc,binary,idx):
    v=doc['bufferViews'][idx];s=v.get('byteOffset',0)
    return binary[s:s+v['byteLength']]

def access(doc,binary,idx):
    a=doc['accessors'][idx]
    fmt={5126:'f',5125:'I',5123:'H',5121:'B'}[a['componentType']]
    arity={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4,'MAT4':16}[a['type']]
    data=view(doc,binary,a['bufferView'])
    rows=list(struct.iter_unpack('<'+fmt*arity,data))
    assert len(rows)==a['count']
    return rows

def write(path,doc,binary):
    binary=bytes(binary)+b'\0'*(-len(binary)%4)
    doc['buffers']=[{'byteLength':len(binary)}]
    info=json.dumps(doc,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
    info+=b' '*(-len(info)%4)
    with NamedTemporaryFile(dir=path.parent,prefix='.95_',delete=False) as f:
        pending=Path(f.name)
        try:
            f.write(struct.pack('<4sIIII',b'glTF',2,28+len(info)+len(binary),len(info),0x4e4f534a))
            f.write(info);f.write(struct.pack('<II',len(binary),0x004e4942));f.write(binary)
            f.flush()
        except BaseException:
            pending.unlink(missing_ok=True)
            raise
    pending.replace(path)

"""候補6・91 の保存値を読む。Blender 5.2 / 64-bit little-endian SDNA 専用。"""
import bisect
import math
import re
import shutil
import struct
import subprocess
from pathlib import Path

ROOT = Path('./work/mcp_workspace/92_astra_export')
SOURCE = ROOT / '入力' / 'kouho6_91.blend'
BODY = '候補6 v3 段1 仕上げ直し'
FACE_MAT = '色_肌_顔'
PARTS = ([BODY] + ['目84_' + s for s in ('まぶた','白目','黒目','二重')] + ['目85_閉じ目']
         + ['目87L_' + s for s in ('まぶた','白目','黒目','二重','閉じ目')]
         + ['目89_R_表情','目89_L_表情','まゆ87_R','まゆ87_L','口86_絵'])


class Blend:
    def __init__(self):
        node = shutil.which('node')
        if not node:
            bins = sorted((Path.home()/'.nvm/versions/node').glob('*/bin/node'), reverse=True)
            node = str(bins[0]) if bins else None
        if not node:
            raise RuntimeError('このMacの既存Nodeが見つかりません')
        js = ("const f=require('node:fs'),z=require('node:zlib');"
              "process.stdout.write(z.zstdDecompressSync(f.readFileSync(process.argv[1]),"
              "{maxOutputLength:256*1024*1024}));")
        self.raw = subprocess.check_output([node, '-e', js, str(SOURCE)])
        assert self.raw.startswith(b'BLENDER17-01v0502'), '想定外の保存形式'
        self.blocks, self.bycode = {}, {}
        self.local, self.starts = {}, []
        off = 17
        while off < len(self.raw):
            code, dna, ptr, size, count = struct.unpack_from('<4siQqq', self.raw, off)
            off += 32
            assert size >= 0 and off + size <= len(self.raw)
            if code != b'DATA':
                self.starts.append(off)
                scope = self.local[off] = {}
            block = (off, size, dna, count)
            scope[ptr] = block
            self.blocks[ptr] = block
            self.bycode.setdefault(code.rstrip(b'\0'), []).append(ptr)
            off += size
        off = self.blocks[self.bycode[b'DNA1'][0]][0]
        data = self.raw[off:off+self.blocks[self.bycode[b'DNA1'][0]][1]]
        assert data[:8] == b'SDNANAME'
        def names(pos):
            n, = struct.unpack_from('<I', data, pos)
            result = []
            pos += 4
            for _ in range(n):
                end = data.index(0, pos)
                result.append(data[pos:end].decode())
                pos = end+1
            return result, (pos+3) & ~3
        fields, pos = names(8)
        assert data[pos:pos+4] == b'TYPE'
        types, pos = names(pos+4)
        assert data[pos:pos+4] == b'TLEN'
        sizes = struct.unpack_from('<%dH'%len(types), data, pos+4)
        pos = (pos+4+2*len(types)+3) & ~3
        assert data[pos:pos+4] == b'STRC'
        n, = struct.unpack_from('<I', data, pos+4)
        pos += 8
        self.layout, self.types = {}, []
        for _ in range(n):
            ti, nf = struct.unpack_from('<HH', data, pos)
            pos += 4
            layout, offset = {}, 0
            for _ in range(nf):
                ft, fi = struct.unpack_from('<HH', data, pos)
                pos += 4
                field = fields[fi]
                sz = (8 if '*' in field else sizes[ft])*math.prod(map(int, re.findall(r'\[(\d+)\]', field)))
                layout[re.sub(r'\[.*|\(.*', '', field.lstrip('*'))] = (offset, types[ft], field, sz)
                offset += sz
            self.layout[types[ti]] = layout
            self.types.append(types[ti])
        self.sizes = dict(zip(types, sizes))

    def block(self, ptr, owner):
        if owner is not None:
            scope = self.starts[bisect.bisect_right(self.starts, owner)-1]
            if ptr in self.local[scope]:
                return self.local[scope][ptr]
        return self.blocks[ptr]

    def at(self, ptr, owner=None):
        off, _, i, _ = self.block(ptr, owner)
        return Record(self, self.types[i], off)

    def raw_at(self, ptr, owner=None):
        off, size, _, _ = self.block(ptr, owner)
        return memoryview(self.raw)[off:off+size]

    def ids(self, code):
        return {r.sub('id').string('name')[2:]: r for r in (self.at(p) for p in self.bycode[code])}


class Record:
    def __init__(self, blend, typ, off):
        self.b, self.typ, self.off = blend, typ, off

    def field(self, key):
        delta, typ, _, size = self.b.layout[self.typ][key]
        return self.off+delta, typ, size

    def read(self, key, fmt):
        return struct.unpack_from('<'+fmt, self.b.raw, self.field(key)[0])

    def ptr(self, key):
        return self.read(key,'Q')[0]

    def integer(self, key):
        return self.read(key,{1:'b',2:'h',4:'i',8:'q'}[self.field(key)[2]])[0]

    def ref(self, key):
        return self.b.at(self.ptr(key), self.off) if self.ptr(key) else None

    def sub(self, key):
        off, typ, _ = self.field(key)
        return Record(self.b, typ, off)

    def string(self, key):
        off, _, size = self.field(key)
        return self.b.raw[off:off+size].split(b'\0',1)[0].decode('utf8')

    def linked(self, key, base=None):
        ptr = self.sub(key).ptr('first')
        seen = set()
        while ptr:
            if ptr in seen:
                raise ValueError('ListBase cycle')
            seen.add(ptr)
            item = self.b.at(ptr, self.off)
            yield item
            ptr = (item.sub(base) if base else item).ptr('next')

    def raw_field(self, key):
        return self.b.raw_at(self.ptr(key), self.off)

    def cstring(self, key):
        return bytes(self.raw_field(key)).split(b'\0', 1)[0].decode()

def mesh_materials(mesh):
    count = mesh.integer('totcol')
    return [mesh.b.at(p, mesh.off) for p in struct.unpack_from('<%dQ'%count, mesh.raw_field('mat'))]

def attributes(mesh):
    store = mesh.sub('attribute_storage')
    base = store.ref('dna_attributes')
    result = {}
    for i in range(store.integer('dna_attributes_num')):
        a = Record(mesh.b, 'Attribute', base.off+i*mesh.b.sizes['Attribute'])
        result[a.cstring('name')] = a
    return result

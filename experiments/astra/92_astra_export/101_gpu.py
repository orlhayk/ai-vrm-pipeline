"""GPU撮影に使う一時データ。元97・以前の確認シーンからは照明のみ借りる。"""
from pathlib import Path
from array import array
import math,runpy,tempfile
ROOT=Path('./work/mcp_workspace/92_astra_export')
C=runpy.run_path(str(ROOT/'101_common.py'))
def xyz(v):return v[0],-v[2],v[1]
class CameraScene:
    def __init__(self,src,win):
        import bpy
        self.win=win;self.original=src;self.layer=win.view_layer;self.ids=[]
        self.scene=src.copy();self.scene.name='101_撮影';self.ids.append(self.scene)
        sc=self.scene
        if sc.collection==src.collection:raise RuntimeError('一時シーンの分離に失敗')
        for c in list(sc.collection.children):sc.collection.children.unlink(c)
        for ob in list(sc.collection.objects):sc.collection.objects.unlink(ob)
        for ob in src.objects:
            if ob.type=='LIGHT':sc.collection.objects.link(ob)
        vl=sc.view_layers.get('ViewLayer') or sc.view_layers[0]
        for other in sc.view_layers:other.use=(other==vl)
        vl.material_override=None;vl['97_髪なし参照']=1.
        self.vl=vl
        data=bpy.data.cameras.new('101_撮影');self.cam=bpy.data.objects.new('101_撮影',data)
        self.ids.extend([data,self.cam]);sc.collection.objects.link(self.cam);sc.camera=self.cam
        data.type='ORTHO';data.ortho_scale=.30
        r=sc.render;r.resolution_x=r.resolution_y=440;r.resolution_percentage=100
        r.pixel_aspect_x=r.pixel_aspect_y=1;r.use_border=r.use_multiview=False
        r.use_sequencer=r.use_compositing=r.use_stamp=r.film_transparent=False
        r.use_file_extension=True;r.image_settings.file_format='PNG'
    def enter(self):self.win.scene=self.scene;self.win.view_layer=self.vl
    def leave(self):self.win.scene=self.original;self.win.view_layer=self.layer
    def close(self):
        import bpy
        self.leave();bpy.data.batch_remove(ids=self.ids);self.ids=[]
    def photo(self,file,angle,wide):
        from mathutils import Vector
        import bpy
        if file.is_file():return
        file.parent.mkdir(parents=True,exist_ok=True)
        r=math.radians(angle);d=Vector((math.sin(r),-math.cos(r),0))
        self.cam.location=Vector((0,-.03,1.461))+d
        self.cam.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler()
        self.cam.data.clip_start,self.cam.data.clip_end=(.05,1000) if wide else ((.7,1.3) if wide is None else (.01,5.))
        f=file.parent/('101_pending_'+file.name);self.scene.render.filepath=str(f)
        bpy.ops.render.render(write_still=True,scene=self.scene.name)
        f.replace(file)
class Model:
    def __init__(self,sc,path,native=None):
        import bpy
        self.sc=sc;self.doc,raw=C['read'](path);d=self.doc
        ext=d['extensions']['VRMC_vrm']['expressions'];self.expr={**ext['preset'],**ext['custom']}
        self.map=d['asset']['extras'].get('selection101')
        self.keys={};self.alpha={};self.objects={};self.saved=[]
        materials={};read=lambda i:C['access'](d,raw,i)
        def own(ids):sc.ids.append(ids);return ids
        if native:sc.scene.collection.children.link(native)
        with tempfile.TemporaryDirectory(dir=ROOT,prefix='101_画像_') as tmp:
            for ni,n in enumerate(d['nodes']):
                if 'mesh' not in n:continue
                md=d['meshes'][n['mesh']];p,=md['primitives'];mi=p['material']
                if native:ob=native.objects[n['name']]
                else:
                    mesh=own(bpy.data.meshes.new('101_切分_'+n['name']));ob=own(bpy.data.objects.new(mesh.name,mesh))
                    sc.scene.collection.objects.link(ob)
                    pts=[xyz(x) for x in read(p['attributes']['POSITION'])]
                    ix=[j for j, in read(p['indices'])]
                    mesh.from_pydata(pts,[],list(zip(ix[::3],ix[1::3],ix[2::3])));mesh.update()
                    uv=read(p['attributes']['TEXCOORD_0'])
                    mesh.uv_layers.new().data.foreach_set('uv',array('f',(v for l in mesh.loops for v in (uv[l.vertex_index][0],1-uv[l.vertex_index][1]))))
                    if mi not in materials:
                        mat=own(bpy.data.materials.new('101_切分_'+d['materials'][mi]['name']));mat.use_nodes=True
                        desc=d['materials'][mi];pbr=desc['pbrMetallicRoughness'];alpha=pbr.get('baseColorFactor',[1]*4)[3]
                        t=mat.node_tree;t.nodes.clear();new=t.nodes.new;link=t.links.new
                        surf=new('ShaderNodeOutputMaterial');tex=new('ShaderNodeTexImage')
                        img=d['images'][d['textures'][pbr['baseColorTexture']['index']]['source']]
                        fp=Path(tmp)/f'101_{mi}.png';fp.write_bytes(C['view'](d,raw,img['bufferView']))
                        pic=own(bpy.data.images.load(str(fp),check_existing=False));pic.pack();pic.alpha_mode='STRAIGHT'
                        tex.image=pic;tex.extension='EXTEND';em=new('ShaderNodeEmission');link(tex.outputs['Color'],em.inputs[0]);shader=em.outputs[0]
                        if desc.get('alphaMode','OPAQUE')!='OPAQUE':
                            a=tex.outputs['Alpha']
                            if desc['alphaMode']=='MASK':
                                gate=new('ShaderNodeMath');gate.operation='MULTIPLY';gate.inputs[1].default_value=alpha;link(a,gate.inputs[0])
                                self.alpha[mi]=(gate.inputs[1],alpha);cut=new('ShaderNodeMath');cut.operation='GREATER_THAN'
                                cut.inputs[1].default_value=desc.get('alphaCutoff',.5);link(gate.outputs[0],cut.inputs[0]);a=cut.outputs[0]
                            mix=new('ShaderNodeMixShader');link(a,mix.inputs[0]);link(new('ShaderNodeBsdfTransparent').outputs[0],mix.inputs[1]);link(shader,mix.inputs[2]);shader=mix.outputs[0]
                        link(shader,surf.inputs['Surface']);materials[mi]=mat
                    mesh.materials.append(materials[mi])
                    if p.get('targets'):
                        ob.shape_key_add(name='Basis',from_mix=False);own(mesh.shape_keys)
                        for name,t in zip(md['extras']['targetNames'],p['targets']):
                            k=ob.shape_key_add(name=name,from_mix=False);k.slider_max=10
                            k.data.foreach_set('co',array('f',(a+b for pt,delta in zip(pts,read(t['POSITION'])) for a,b in zip(pt,xyz(delta)))))
                self.objects[n['name']]=ob
                if ob.data.shape_keys:
                    for i,k in enumerate(list(ob.data.shape_keys.key_blocks)[1:]):
                        self.keys[ni,i]=k
                        if native:self.saved.append((k,k.value))
        self.last=set(self.keys)
    def pose(self,raw,variant='all'):
        weights=C['resolve'](self.map,raw) if self.map else C['effective'](raw,self.expr)
        if variant.startswith('cross/'):
            # 故障注入。アプリが離散切替を補間した場合だけに起きる経路を比較する。
            _,name,frac=variant.split('/');frac=float(frac)
            rows=self.map['mouth'] if name=='aa' else self.map['eyes']['R']
            levels=sorted({r['t'] for r in rows if name=='aa' or r['group']==name})
            lo=max(t for t in levels if t<=.5);hi=min(t for t in levels if t>lo)
            left=C['resolve'](self.map,{name:lo});right=C['resolve'](self.map,{name:hi})
            weights={k:(1-frac)*left.get(k,0)+frac*right.get(k,0) for k in left.keys()|right.keys()}
        values={};opacity={}
        for name,w in weights.items():
            for b in self.expr[name]['morphTargetBinds']:
                k=b['node'],b['index'];values[k]=values.get(k,0)+w*b['weight']
            for b in self.expr[name].get('materialColorBinds',[]):
                i=b['material'];opacity[i]=opacity.get(i,0)+w*(b['targetValue'][3]-self.alpha[i][1])
        for k in self.last-values.keys():self.keys[k].value=0
        for k,v in values.items():self.keys[k].value=v
        self.last=set(values)
        for i,(sock,b) in self.alpha.items():sock.default_value=max(0,b+opacity.get(i,0))
        if not self.map:
            # 100の専用コピー。50%は段20、コマ5（笑）または1（い）。
            winner=5 if 'happy' in raw else 1
            for name,ob in self.objects.items():
                if not name.startswith('100_口_'):continue
                s,j=map(int,name.split('_')[2:])
                ob.hide_render=(variant=='no_future' and s>20 or variant=='no_past' and s<20 or
                                variant=='no_peers' and s==20 and j!=winner or variant=='stage_only' and s!=20 or variant=='winner_only' and (s,j)!=(20,winner))
        self.sc.vl.update()
    def restore(self):
        for key,value in self.saved:key.value=value

"""元97のシーン・カメラを保ち、独立した比較用シーンで一度に1条件を撮る。"""
from pathlib import Path
from array import array
import runpy,tempfile,shutil,math
ROOT=Path('./work/mcp_workspace/92_astra_export')
C=runpy.run_path(str(ROOT/'102_common.py'))
def xyz(v):return (v[0],-v[2],v[1])
class Stage:
    def __init__(self,win,src):
        import bpy
        self.win,self.src,self.layer=win,src,win.view_layer
        sc=self.scene=src.copy();sc.name='102_撮影専用';self.owned=[sc];self.restore_values=[]
        if sc.collection==src.collection:raise RuntimeError('複製シーンが分離されていません')
        for child in list(sc.collection.children):sc.collection.children.unlink(child)
        for ob in list(sc.collection.objects):sc.collection.objects.unlink(ob)
        for ob in src.objects:
            if ob.type=='LIGHT':sc.collection.objects.link(ob)
        self.vl=sc.view_layers.get('ViewLayer') or sc.view_layers[0]
        self.vl['97_髪なし参照']=1.;self.vl.material_override=None
        for vl in sc.view_layers:vl.use=vl==self.vl
        data=bpy.data.cameras.new('102_撮影専用');cam=self.cam=bpy.data.objects.new('102_撮影専用',data)
        self.owned.extend((cam,data));sc.collection.objects.link(cam);sc.camera=cam
        data.type='ORTHO';data.ortho_scale=.30
        r=sc.render;r.resolution_x=r.resolution_y=440;r.resolution_percentage=100;r.pixel_aspect_x=r.pixel_aspect_y=1
        r.use_border=r.use_multiview=r.use_compositing=r.use_sequencer=r.film_transparent=r.use_stamp=False
        r.use_file_extension=True;r.image_settings.file_format='PNG'
    def enter(self):self.win.scene=self.scene;self.win.view_layer=self.vl
    def leave(self):self.win.scene=self.src;self.win.view_layer=self.layer
    def close(self):
        import bpy
        for obj,attr,val in self.restore_values:setattr(obj,attr,val)
        self.leave();bpy.data.batch_remove(ids=self.owned)
    def photo(self,path,yaw,wide):
        import bpy
        from mathutils import Vector
        if path.is_file():return
        r=math.radians(yaw);d=Vector((math.sin(r),-math.cos(r),0))
        self.cam.location=Vector((0,-.03,1.461))+d;self.cam.rotation_euler=(-d).to_track_quat('-Z','Y').to_euler()
        self.cam.data.clip_start,self.cam.data.clip_end=(.05,1000) if wide else (.01,5)
        path.parent.mkdir(parents=True,exist_ok=True);tmp=path.with_name('102_pending_'+path.name)
        self.scene.render.filepath=str(tmp);bpy.ops.render.render(write_still=True,scene=self.scene.name);tmp.replace(path)
def load97(stage):
    import bpy
    names=runpy.run_path(str(ROOT/'92_blend_read.py'))['PARTS']
    before=set(bpy.data.user_map())
    try:
        with tempfile.TemporaryDirectory(prefix='102_参照_',dir=ROOT) as folder:
            library=Path(folder)/'102_参照.blend';shutil.copyfile(C['SOURCE'],library)
            with bpy.data.libraries.load(str(library),link=False) as (available,loaded):loaded.objects=list(names)
            objects=list(loaded.objects)
    finally:
        new=set(bpy.data.user_map())-before;stage.owned.extend(new)
    controls=[]
    for ob in objects:
        if ob not in new or ob.data not in new:raise ValueError('97の独立コピーに失敗')
        stage.scene.collection.objects.link(ob)
        keys=ob.data.shape_keys
        if not keys:continue
        if keys not in new:raise ValueError('97のキーが原本と共有されています')
        drivers={f.data_path for f in keys.animation_data.drivers} if keys.animation_data else set()
        controls.extend((ob,k) for k in list(keys.key_blocks)[1:] if k.path_from_id('value') not in drivers)
    def pose(raw):
        labels=dict(zip(C['VOWELS'],('あ','い','う','え','お','にっこり')))
        for ob,k in controls:
            side='R' if ob.name.startswith(('目84_','目85_')) else 'L' if ob.name.startswith('目87L_') else ''
            val=sum(w for n,w in raw.items() if labels.get(n)==k.name)
            if k.name=='まばたき':val+=raw.get('blink',0)+.3*raw.get('sad',0)+raw.get({'R':'blinkLeft','L':'blinkRight'}.get(side,''),0)
            for n,(eye,m,w,brow) in C['EMOTIONS'].items():
                if k.name==brow or k.name=={'happy':'笑い目','angry':'じと目','surprised':'おどろき'}.get(eye):val+=raw.get(n,0)
                if k.name==labels[m]:val+=raw.get(n,0)*w
            k.value=min(1,val)
        stage.vl.update()
    return pose
def streamed_meshes(stage,d,raw):
    import bpy
    mats=[];objects={};read=lambda i:C['access'](d,raw,i)
    def own(id):stage.owned.append(id);return id
    with tempfile.TemporaryDirectory(prefix='102_比較画像_',dir=ROOT) as tmp:
        for i,m in enumerate(d['materials']):
            mat=own(bpy.data.materials.new('102_比較_'+m['name']));mats.append(mat);mat.use_nodes=True
            t=mat.node_tree;t.nodes.clear();new=t.nodes.new;link=t.links.new
            pbr=m['pbrMetallicRoughness'];tx=d['textures'][pbr['baseColorTexture']['index']];im=d['images'][tx['source']]
            fp=Path(tmp)/f'102_{i}.png';fp.write_bytes(C['view'](d,raw,im['bufferView']))
            pic=own(bpy.data.images.load(str(fp),check_existing=False));pic.pack();pic.alpha_mode='STRAIGHT'
            tex=new('ShaderNodeTexImage');tex.image=pic;tex.extension='EXTEND';em=new('ShaderNodeEmission');link(tex.outputs['Color'],em.inputs[0])
            if d['samplers'][tx['sampler']].get('magFilter')==9728:
                tex.interpolation='Closest';shift=new('ShaderNodeVectorMath');shift.operation='ADD';shift.name='102_UV移動'
                link(new('ShaderNodeTexCoord').outputs['UV'],shift.inputs[0]);link(shift.outputs[0],tex.inputs[0])
            shader=em.outputs[0]
            if m.get('alphaMode','OPAQUE')!='OPAQUE':
                a=tex.outputs['Alpha']
                if m['alphaMode']=='MASK':
                    gate=new('ShaderNodeMath');gate.name='102_表示係数';gate.operation='MULTIPLY';gate.inputs[1].default_value=pbr.get('baseColorFactor',[1]*4)[3]
                    link(a,gate.inputs[0]);cut=new('ShaderNodeMath');cut.operation='GREATER_THAN';cut.inputs[1].default_value=m.get('alphaCutoff',.5);link(gate.outputs[0],cut.inputs[0]);a=cut.outputs[0]
                mix=new('ShaderNodeMixShader');link(a,mix.inputs[0]);link(new('ShaderNodeBsdfTransparent').outputs[0],mix.inputs[1]);link(shader,mix.inputs[2]);shader=mix.outputs[0]
            link(shader,new('ShaderNodeOutputMaterial').inputs['Surface'])
        for ni,n in enumerate(d['nodes']):
            if 'mesh' not in n:continue
            md=d['meshes'][n['mesh']];p,=md['primitives'];a=p['attributes'];pts=[xyz(q) for q in read(a['POSITION'])];ix=[q[0] for q in read(p['indices'])]
            mesh=own(bpy.data.meshes.new('102_比較_'+n['name']));mesh.from_pydata(pts,[],list(zip(ix[::3],ix[1::3],ix[2::3])));mesh.update()
            ob=own(bpy.data.objects.new(mesh.name,mesh));stage.scene.collection.objects.link(ob);objects[ni]=ob
            uv=read(a['TEXCOORD_0']);mesh.uv_layers.new().data.foreach_set('uv',array('f',(v for l in mesh.loops for v in (uv[l.vertex_index][0],1-uv[l.vertex_index][1]))))
            mesh.materials.append(mats[p['material']])
            if p.get('targets'):
                ob.shape_key_add(name='Basis',from_mix=False);own(mesh.shape_keys)
                for label,target in zip(md['extras']['targetNames'],p['targets']):
                    k=ob.shape_key_add(name=label,from_mix=False);k.slider_max=10
                    k.data.foreach_set('co',array('f',(a+b for pt,dv in zip(pts,read(target['POSITION'])) for a,b in zip(pt,xyz(dv)))))
    return mats,objects
def load_model(stage,ver):
    import bpy
    if ver=='97':return load97(stage)
    d,b=C['read'](ROOT/f'{ver}_試験.vrm')
    if ver=='102':
        collection=bpy.data.collections['102_VRM試験'];stage.scene.collection.children.link(collection)
        mats=[bpy.data.materials[m['name']] for m in d['materials']]
        objects={i:collection.objects[n['name']] for i,n in enumerate(d['nodes']) if 'mesh' in n}
    else:mats,objects=streamed_meshes(stage,d,b)
    ex=d['extensions']['VRMC_vrm']['expressions'];ex={**ex['preset'],**ex.get('custom',{})}
    ks={(ni,i):k for ni,ob in objects.items() if ob.data.shape_keys for i,k in enumerate(list(ob.data.shape_keys.key_blocks)[1:])}
    uv={};alpha={}
    for i,mat in enumerate(mats):
        nodes=mat.node_tree.nodes;shift=nodes.get('102_UV移動');gate=nodes.get('102_表示係数')
        if shift:uv[i]=shift.inputs[1]
        if gate:alpha[i]=gate.inputs[1],d['materials'][i]['pbrMetallicRoughness'].get('baseColorFactor',[1]*4)[3]
    if ver=='102':
        stage.restore_values.extend((k,'value',k.value) for k in ks.values())
        stage.restore_values.extend((sock,'default_value',tuple(sock.default_value)) for sock in uv.values())
    def pose(raw):
        vals={};offset={i:[0.,0.] for i in uv};opacity={i:b for i,(_,b) in alpha.items()}
        for n,w in C['effective'](raw,ex).items():
            for bind in ex[n]['morphTargetBinds']:
                key=bind['node'],bind['index'];vals[key]=vals.get(key,0)+w*bind['weight']
            for bind in ex[n].get('textureTransformBinds',[]):
                s=offset[bind['material']];x,y=bind['offset'];s[0]+=w*x;s[1]-=w*y
            for bind in ex[n].get('materialColorBinds',[]):
                i=bind['material'];opacity[i]+=w*(bind['targetValue'][3]-alpha[i][1])
        for key,k in ks.items():k.value=vals.get(key,0)
        for i,s in offset.items():uv[i].default_value=(*s,0.)
        for i,a in opacity.items():alpha[i][0].default_value=max(0.,a)
        stage.vl.update()
    return pose
def plan():
    rows={v:[] for v in ('102','97','99','100')}
    for k,p,w in C['cases']():
        for a in (0,45):
            for clip in ('標準','広範囲'):rows['102'].append((k,p,w,a,clip))
    for ver,jobs in rows.items():
        jobs.extend((k,p,w,70,'標準') for k,p,w in C['gallery']())
        if ver in ('97','99','102'):
            jobs.extend((k,p,{k:p/100},85,'目') for k,p in [('blink',0),('blink',50),('blink',100),('happy',50),('angry',50)])
        if ver!='102':jobs.extend([('aa',100,{'aa':1},45,'照合'),('happy',50,{'happy':.5},0,'照合')])
        if len({(k,p,a,clip) for k,p,w,a,clip in jobs})!=len(jobs):raise ValueError('撮影条件が重複')
    if sum(map(len,rows.values()))>1500:raise ValueError('依頼のGPU撮影上限1,500枚を超えます')
    return rows

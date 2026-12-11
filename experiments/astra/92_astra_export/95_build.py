"""保存された94の形と参照画像で、シーン評価を使わずにVRM1を組み立てる。"""
import hashlib
import io
import json
import math
from pathlib import Path
import runpy
import struct
import sys
from PIL import Image, ImageChops, ImageOps, ImageFilter
from importlib import import_module
C=import_module('95_common')
W=runpy.run_path(str(C.ROOT/'92_glb_writer.py'))
L=W['LIB']
L['Blend'].__init__.__globals__['SOURCE']=C.SOURCE
A=C.ROOT.parent/'88_astra_main'
LEVELS=8
DEPTH=.0016
SKIN=(254,232,226,255)

def pair(folder,stem):
    pic=Image.open(folder/(stem+'_rgb.png')).convert('RGBA')
    pic.putalpha(Image.open(folder/(stem+'_mask.png')).convert('L'))
    return pic

class Geometry(W['Document']):
    def material(self,mat,part,slot):
        return slot

def get_geom(ob,name):
    intermediate=Geometry()
    W['export_object'](intermediate,ob,name)
    mesh=intermediate.data['meshes'][0]
    def get(i):return C.access(intermediate.data,intermediate.bin,i)
    for p in mesh['primitives']:
        yield (p['material'],get(p['attributes']['POSITION']),get(p['attributes']['TEXCOORD_0']),
               [v[0] for v in get(p['indices'])],{k:get(t['POSITION']) for k,t in zip(mesh.get('extras',{}).get('targetNames',[]),p.get('targets',[]))})

def png(doc,name,pic,mode):
    buf=io.BytesIO();pic.save(buf,format='PNG')
    im=doc.add('images',dict(name=name,mimeType='image/png',bufferView=doc.view(buf.getvalue())))
    tx=doc.add('textures',dict(source=im,sampler=0))
    m=dict(name='95_'+name,doubleSided=True,alphaMode=mode,extensions={'KHR_materials_unlit':{}},
           pbrMetallicRoughness=dict(baseColorTexture={'index':tx},metallicFactor=0,roughnessFactor=1))
    if mode=='MASK':m['alphaCutoff']=.5
    return doc.add('materials',m)

def attach(doc,name,pos,uv,ix,mat,key=None,delta=None):
    n=len(pos)
    def skin_attr(fmt,typ,data):
        return doc.add('accessors',dict(componentType=fmt,type='VEC4',count=n,bufferView=doc.view(data*n,34962)))
    attrs=dict(POSITION=doc.attr(pos,'VEC3',bounds=True),TEXCOORD_0=doc.attr(uv,'VEC2'),
        JOINTS_0=skin_attr(5121,'B',bytes((list(C.BONES).index('head'),0,0,0))),
        WEIGHTS_0=skin_attr(5126,'f',struct.pack('<4f',1,0,0,0)))
    p=dict(attributes=attrs,indices=doc.attr(ix,'SCALAR'),material=mat)
    mesh=dict(name=name,primitives=[p])
    if key:
        p['targets']=[{'POSITION':doc.attr(delta,'VEC3',bounds=True)}]
        mesh.update(weights=[0.],extras={'targetNames':[key]})
    mi=doc.add('meshes',mesh); ni=doc.add('nodes',dict(name=name,mesh=mi,skin=0))
    doc.data['scenes'][0]['nodes'].append(ni)
    return ni

def tile(sheet,idx,side):
    x,y=(idx%8)*526+3,(idx//8)*294+3
    pic=sheet.crop((x,y,x+520,y+288))
    return ImageOps.mirror(pic) if side=='R' else pic

def add_eyes(doc,obs,base_skin,expr,measures):
    for side in 'LR':
        name='目89_'+side+'_表情'
        _,pos,uv,ix,_=next(get_geom(obs[name],name))
        blink='blinkLeft' if sum(x[0] for x in pos)>0 else 'blinkRight'
        sheet=Image.open(A/'94_素材'/('94_まばたき'+side+'.png')).convert('RGBA')
        box=json.loads((A/'入力'/('84_eye/eye84_curves.json' if side=='R' else '87_eyeL/curves.json')).read_text())['box']
        skin=base_skin.crop(box).resize((520,288),Image.Resampling.BICUBIC)
        pics=[]
        for k in range(LEVELS+1):
            t=k/LEVELS
            phase=min(1,t+.04*max(0,(t-.70)/.26)) if .70<t<.96 else t
            pics.append(tile(sheet,math.floor(63*phase+.5),side))
        common=pics[0].getchannel('A')
        for im in pics[1:]: common=ImageChops.lighter(common,im.getchannel('A'))
        common=common.point(lambda a:255 if a>2 else 0).filter(ImageFilter.MaxFilter(3))
        for k,frame in enumerate(pics):
            # 最大になる直線が目標の段へ順に移る。共通の不透明な被覆が後ろの線を消す。
            f=k/LEVELS
            # envelope D*(t-.5)^2 - D*.25; neutral/shut surface coincide with the source depth.
            z0=-DEPTH*f*f
            dz=DEPTH*(2*f-1)
            xyz=[(x,y,z+z0) for x,y,z in pos]
            rgba=skin.copy();rgba.alpha_composite(frame);rgba.putalpha(common)
            mat=png(doc,f'眼_{side}_{k:02}',rgba,'MASK')
            ni=attach(doc,f'95_眼_{side}_{k:02}',xyz,uv,ix,mat,'開閉',[(0,0,dz)]*len(xyz))
            for key in ('blink',blink):expr[key]['morphTargetBinds'].append(dict(node=ni,index=0,weight=1))
        measures['眼の段'][side]=[min(range(LEVELS+1),key=lambda k:abs(k/LEVELS-t)) for t in (.25,.5,.75)]

def morph_metrics(mesh,terms):
    keys=list(mesh.ref('key').linked('block'));base=keys[0]
    valid={k.string('name'):k for k in keys}
    count=base.integer('totelem')
    basis=list(struct.iter_unpack('<3f',base.raw_field('data')[:count*12]))
    vectors={}
    for name in terms:
        key=valid[name];assert key.integer('relative')==0
        co=struct.iter_unpack('<3f',key.raw_field('data')[:count*12])
        vectors[name]=[tuple(x-y for x,y in zip(p,q)) for p,q in zip(co,basis)]
    active=[i for i in range(count) if any(max(map(abs,v[i]))>1e-8 for v in vectors.values())]
    result=[]
    for t in (.25,.5,.75):
        w=[fn(t) for fn in terms.values()]
        errors=[1000*math.sqrt(sum(sum(g*v[i][j] for g,v in zip(w,vectors.values()))**2 for j in range(3))) for i in active]
        result.append(dict(rms=round(math.sqrt(sum(e*e for e in errors)/len(errors)),4),max=round(max(errors),4),vertices=len(active)))
    return result

def build(path):
    if hashlib.sha256(C.SOURCE.read_bytes()).hexdigest()!=C.SOURCE_SHA:raise ValueError('登録済みの94と異なる入力')
    b=L['Blend']();obs=b.ids(b'OB')
    d=W['Document']()
    d.data['asset']['generator']='kouho6 95 / VRM 1.0 facial expression study'
    expr={n:{'isBinary':False,'morphTargetBinds':[]} for n in C.EXPRS}
    bones={}
    inverse=[]
    for name,(parent,xyz) in C.BONES.items():
        origin=C.BONES[parent][1] if parent else (0,0,0)
        i=d.add('nodes',dict(name='95_'+name,translation=[a-b for a,b in zip(xyz,origin)]))
        bones[name]={'node':i}
        if parent:d.data['nodes'][bones[parent]['node']].setdefault('children',[]).append(i)
        else:d.data['scenes'][0]['nodes'].append(i)
        x,y,z=xyz;inverse.extend((1,0,0,0,0,1,0,0,0,0,1,0,-x,-y,-z,1))
    ib=d.add('accessors',dict(type='MAT4',componentType=5126,count=len(bones),bufferView=d.view(struct.pack('<%df'%len(inverse),*inverse))))
    d.data['skins']=[dict(name='95_試験骨',skeleton=bones['hips']['node'],joints=[v['node'] for v in bones.values()],inverseBindMatrices=ib)]
    d.data['extensionsUsed']+=['VRMC_vrm']
    d.data['extensions']={'VRMC_vrm':dict(specVersion='1.0',meta=dict(name='候補6 配信試験95',version='95',
        authors=['候補6 制作チーム'],licenseUrl='https://vrm.dev/licenses/1.0/',allowRedistribution=False),
        humanoid={'humanBones':bones},expressions={'preset':expr})}
    skin=Image.new('RGBA',(1024,1024),SKIN);skin.alpha_composite(Image.open(A/'92_ocular/face92_clean.png').convert('RGBA'))
    for name in [L['BODY'],'まゆ87_L','まゆ87_R']:
        _,p,u,ix,_=next(get_geom(obs[name],name))
        head=name==L['BODY'];label='頭' if head else name
        pic=skin if head else pair(A/'89_assets','brow_'+name[-1])
        attach(d,'95_'+label,p,u,ix,png(d,label,pic,'OPAQUE' if head else 'BLEND'))
    signatures={}
    for name in L['PARTS']:
        m=obs[name].ref('data'); h=hashlib.sha256()
        if m.ptr('key'):
            for k in m.ref('key').linked('block'):
                h.update(k.string('name').encode());h.update(k.raw_field('data')[:12*k.integer('totelem')])
        else:
            h.update(b'position');h.update(L['attributes'](m)['position'].ref('data').raw_field('data')[:12*m.integer('totvert')])
        signatures[name]=h.hexdigest()
    d.data['asset']['extras']={'sourceKeySHA256':signatures}
    metrics={'眼の段':{},'形の誤差mm':{}}
    add_eyes(d,obs,skin,expr,metrics)
    neutral=Image.open(A/'90_assets/mouth90_neutral.png').convert('RGBA')
    clean=Image.composite(Image.open(A/'90_assets/mouth_clean_rgb.png').convert('RGB'),neutral.convert('RGB'),
                          Image.open(A/'90_assets/mouth_erase_mask.png').convert('L')).convert('RGBA')
    clean.putalpha(neutral.getchannel('A'))
    pics=[clean,pair(A/'92_mouth','omega'),pair(A/'92_mouth','a')]
    for slot,p,u,ix,keys in get_geom(obs['口86_絵'],'口86_絵'):
        name=('口の肌','口の線','口内')[slot]
        mat=png(d,name,pics[slot],'BLEND')
        ni=attach(d,'95_'+name,p,u,ix,mat,'あ' if slot else None,keys['あ'] if slot else None)
        if slot:expr['aa']['morphTargetBinds'].append(dict(node=ni,index=0,weight=1))
    # 元台本の重みを単独「あ」に限って求める。本体の直線分は両方にあるので差分から除く。
    phases=runpy.run_path(str(C.ROOT/'入力/92_mouth_build.py'))['phases']
    def mid(t):
        j,o=phases(t);return j*(1-o)
    metrics['形の誤差mm']['口_あ']=morph_metrics(obs['口86_絵'].ref('data'),{
        'つながり_あ':mid,'配分_あ':lambda t:phases(t)[1]-t,
        '線_上縁へ':lambda t:min(1,phases(t)[1]/.68)-phases(t)[1]})
    metrics['形の誤差mm']['左まぶた_直線候補']=morph_metrics(obs['目87L_まぶた'].ref('data'),
        {'曲面補正_'+str(k):lambda t,f=k/100:max(0,1-4*abs(t-f)) for k in (25,50,75)})
    C.write(path,d.data,d.bin)
    (C.ROOT/'95_形の実測.json').write_text(json.dumps(metrics,ensure_ascii=False,indent=2))
    print(path,len(d.data['meshes']),'meshes',len(bones),'bones',metrics)
if __name__=='__main__':
    build(Path(sys.argv[1]) if len(sys.argv)>1 else C.VRM)

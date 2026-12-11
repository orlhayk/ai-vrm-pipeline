"""正本の保存頂点と94の同条件写真を照合。Blenderは起動しない。"""
from pathlib import Path
import runpy,struct,math,json
from array import array
from statistics import median
from PIL import Image,ImageDraw
ROOT=Path(__file__).resolve().parent
OUT=ROOT/'96_素材'
W,H=1040,400
def read():
    folder=ROOT.parent/'92_astra_export'
    lib=runpy.run_path(str(folder/'92_blend_read.py'))
    C=lib['Blend'];C.__init__.__globals__['SOURCE']=ROOT.parent/'kouho6_94.blend'
    b=C();obs=b.ids(b'OB')
    attr=runpy.run_path(str(folder/'92_glb_writer.py'))['attribute']
    def mesh(name,key=None,only_face=False):
        ob=obs[name];m=ob.ref('data');a=lib['attributes'](m)
        nv,nf,nl=[m.integer(n) for n in ('totvert','totpoly','totloop')]
        assert not ob.ptr('parent') and not any(ob.read('rot','3f')) and ob.read('size','3f')==(1.,1.,1.)
        p=attr(a,'position','3f',nv)
        if key:
            k=next(k for k in m.ref('key').linked('block') if k.string('name')==key)
            p=list(struct.iter_unpack('<3f',k.raw_field('data')[:12*nv]))
        tx,ty,tz=ob.read('loc','3f');pos=[(x+tx,y+ty,z+tz) for x,y,z in p]
        corners=[k for k, in attr(a,'.corner_vert','i',nl)]
        offsets=m.raw_field('poly_offset_indices').cast('i')
        fs=[corners[offsets[i]:offsets[i+1]] for i in range(nf)]
        if only_face:
            slots=[ma.sub('id').string('name')[2:] for ma in lib['mesh_materials'](m)]
            slot=slots.index('色_肌_顔')
            active=attr(a,'material_index','i',nf)
            fs=[face for face,(mi,) in zip(fs,active) if mi==slot]
        return pos,fs
    hair=mesh('C候補1 髪')
    return hair,mesh(lib['BODY'],only_face=True),{n:[mesh(o,k) for o,k in cases] for n,cases in {
        '笑い目':[('目89_L_表情','笑い目'),('目89_R_表情','笑い目')],
        'まばたき':[('目87L_閉じ目','まばたき'),('目85_閉じ目','まばたき')]}.items()}

def raster(meshes,angle):
    a=math.radians(angle);sn,cs=math.sin(a),math.cos(a)
    out=array('f',[-10])*(W*H)
    for verts,faces in meshes:
        v=[(W*.5+(x*cs+(y+.075)*sn)*W/.202,H*.5-(z-1.448)*W/.202,x*sn-(y+.075)*cs) for x,y,z in verts]
        for face in faces:
            for j in range(1,len(face)-1):
                (x,y,z),(u,vv,w),(r,s,t)=[v[i] for i in (face[0],face[j],face[j+1])]
                den=(u-x)*(s-y)-(r-x)*(vv-y)
                if abs(den)<1e-9:continue
                lo=max(0,math.ceil(min(x,u,r)-.5));hi=min(W-1,int(max(x,u,r)-.5))
                if hi<lo:continue
                for iy in range(max(0,math.ceil(min(y,vv,s)-.5)),min(H-1,int(max(y,vv,s)-.5))+1):
                    py=iy+.5-y
                    for ix in range(lo,hi+1):
                        px=ix+.5-x; f=(px*(s-y)-(r-x)*py)/den;g=((u-x)*py-px*(vv-y))/den
                        if min(f,g,1-f-g)<-1e-7:continue
                        d=z+f*(w-z)+g*(t-z);off=iy*W+ix
                        if d>out[off]:out[off]=d
    return out

def main():
    OUT.mkdir(exist_ok=True);hair,skin,eyes=read();report={}
    for angle,view in ((45,'45度'),(0,'正面')):
        hd=raster([hair],angle);sd=raster([skin],angle)
        for name,meshes in eyes.items():
            ed=raster(meshes,angle)
            def photo(h):return Image.open(ROOT/'94_shots'/f'94_{h}_{view}_{name}_100.png').convert('RGB')
            front,clear=photo('髪あり'),photo('髪なし')
            p,c=front.load(),clear.load(); regions={}
            for y in range(70,310):
                for x in range(35,1010):
                    off=y*W+x
                    if ed[off]<-1 or c[x,y][1]>=80:continue
                    region=('近眼' if x>=520 else '遠眼') if angle else ('画面右' if x>=520 else '画面左')
                    d=regions.setdefault(region,{'前':[],'後':[],'同色の前':[],'実写の隠れ':0,'対象':0,'目と素顔':[],'前のうちG差65超':0})
                    d['対象']+=1
                    if sd[off]>-1:d['目と素顔'].append((x,y,1000*(ed[off]-sd[off])))
                    if p[x,y][1]-c[x,y][1]>65:d['実写の隠れ']+=1
                    if hd[off]<-1:continue
                    delta=(hd[off]-ed[off])*1000
                    d['前' if delta>0 else '後'].append((x,y,delta))
                    if delta>0 and p[x,y][1]-c[x,y][1]>65:d['前のうちG差65超']+=1
                    if delta>0 and max(abs(i-j) for i,j in zip(p[x,y],c[x,y]))<=8:d['同色の前'].append((x,y,delta))
            def describe(pts):
                if not pts:return {'画素':0}
                xs,ys,ds=zip(*pts)
                return {'画素':len(pts),'撮影xy範囲':[min(xs),min(ys),max(xs),max(ys)],'奥行差mm_最小_中央値_最大':[round(f,2) for f in (min(ds),median(ds),max(ds))]}
            for reg,d in regions.items():
                report[view+name+reg]={k:describe(v) if isinstance(v,list) else v for k,v in d.items()}
    (OUT/'96_髪奥行.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    for n,d in report.items(): print(n,d['前'],d['同色の前'],d['実写の隠れ'])
if __name__=='__main__':main()

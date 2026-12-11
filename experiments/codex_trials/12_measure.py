"""Remeasure saved meshes and compare local silhouette departure from a chord."""
import json,sys
from pathlib import Path
sys.dont_write_bytecode=True
sys.path.insert(0,str(Path(__file__).parent))
from assemble_parts_09 import bpy,np,coords,triangles,cut
out=Path(sys.argv[-1])
trial=out/'試行2'
report=json.loads((trial/'計測.json').read_text())
files=[next(Path('out').glob('10*/*.blend')),next(Path('out').glob('11*/試行2/*依頼11.blend')),next(trial.glob('*依頼12.blend'))]
samples={}
for tag,path in zip(('10','11','12'),files):
    bpy.ops.wm.open_mainfile(filepath=str(path.resolve()))
    obj=bpy.data.objects['旧H1・F06 ＋ B-A_2']
    surface=triangles(obj)
    def cross(z):
        ends=np.roll(surface,-1,axis=1)
        mask=(surface[:,:,2]<z)!=(ends[:,:,2]<z)
        a,b=surface[mask],ends[mask]
        xy=(a+(b-a)*((z-a[:,2])/(b[:,2]-a[:,2]))[:,None])[:,:2]*1000
        return np.r_[xy.min(0),xy.max(0)]
    zz=np.linspace(1447,1454,29)
    outline=np.array([cross(z/1000) for z in zz])
    chord=outline[0]+(outline[-1]-outline[0])*np.linspace(0,1,len(zz))[:,None]
    band=(zz>=1449)&(zz<=1452)
    # 09's eight body sections and six head sections, applied to the
    # equivalent fitted interval on the already joined model.
    levels=np.r_[np.linspace(.940*1.515,1.4505,8),np.linspace(1.4515,1.460946,6)]
    y=np.array([(r[1]+r[3])/2 for r in map(cross,levels)])
    bend=np.max(abs(np.diff(np.degrees(np.arctan2(np.diff(y),np.diff(levels)*1000)))))
    samples[tag]=dict(帯前後左右の弦からの最大偏差mm=np.max(abs(outline[band]-chord[band]),axis=0).tolist(),
                      帯採寸高さmm=zz.tolist(),帯輪郭mm=outline.tolist(),
                      仮組み09と同じ配点の折れ度=float(bend))
    if tag!='12':
        continue
    p=coords(obj)
    chin=p[(abs(p[:,0])<.022)&(p[:,1]<-.055)&(p[:,2]>1.458)]
    chin=chin[chin[:,2].argmin()]
    foot=p[p[:,2].argmin()]
    top=p[p[:,2].argmax()]
    shoulder=[]
    for side in (-1,1):
        region=p[(abs(side*p[:,0]-.09*(.990*1.515))<.008*(.990*1.515))&(p[:,2]>1.30)&(p[:,2]<1.43)]
        shoulder.append(region[region[:,2].argmax()])
    span=top[2]-chin[2]
    shoulder_width=shoulder[1][0]-shoulder[0][0]
    head_width=np.ptp(p[p[:,2]>=chin[2],0])
    report.update(保存後実測頭身=float((top[2]-foot[2])/span),
        保存後実測点mm={k:(v*1000).tolist() for k,v in [('あご',chin),('頭頂',top),('足底',foot)]},
        肩先代理点mm=[(v*1000).tolist() for v in shoulder],
        首丈頭高比=float((chin[2]-.940*1.515)/span),肩幅頭幅比=float(shoulder_width/head_width),
        頭幅mm=float(head_width*1000),肩幅mm=float(shoulder_width*1000))
report['帯と09方式']=samples
report['断面比較']=json.loads((trial/'断面比較.json').read_text())
with (out/'追加計測.json').open('x') as file:
    json.dump(report,file,ensure_ascii=False,indent=2)

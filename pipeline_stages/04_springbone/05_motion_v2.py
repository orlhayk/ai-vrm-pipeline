# 依頼111: ゆれを見るための動き（ひざ上げ→足ぶみ→体をひねる→しゃがんで跳ぶ→首ふり）
import math
exec(open('./work/mcp_workspace/111_yure/lib111.py').read())
add_coll('legL','upper_leg.L',(0.075,0.005,0.875),(0.068,0.008,0.5),0.062)
add_coll('legR','upper_leg.R',(-0.075,0.005,0.875),(-0.068,0.008,0.5),0.062)
add_coll('shinL','lower_leg.L',(0.068,0.008,0.5),(0.068,0.03,0.085),0.045)
add_coll('shinR','lower_leg.R',(-0.068,0.008,0.5),(-0.068,0.03,0.085),0.045)
add_coll('butt','hips',(-0.045,0.015,0.88),(0.045,0.015,0.88),0.08)
add_coll('head','head',(0,0.035,1.47),(0,0.035,1.47),0.10)
add_coll('neck','neck',(0,0.02,1.32),(0,0.015,1.40),0.045)
add_coll('kata','upperChest',(-0.10,0.02,1.295),(0.10,0.02,1.295),0.055)
add_coll('mune','upperChest',(0,0.0,1.12),(0,0.0,1.24),globals().get('MUNE_R',0.13))   # 118でパーカーを寄せたので、VRM では 0.085
# スカート・すそ用: 列ごとに「ももの面」を太い筒で近似。面の向きは、足の軸から見たその列の向き。
# 筒の半径は大きく（0.4）。小さいと、骨が横へすべって足の上が開く（半径 > 骨の戻り先までの距離 が要る）。
SK_R=0.4; SK_HIT=0.008
def plane_colls(first,extra):
    b=arm.data.bones[first]; px,py=b.tail_local.x,b.tail_local.y; names=[]
    for s,cx in (('L',0.0735),('R',-0.0735)):
        if px*cx<-0.0004: continue                 # 反対側の足は当てない（まん中の列だけ両足）
        nx,ny=px-cx,py-0.005; l=math.hypot(nx,ny); nx/=l; ny/=l
        h=math.sqrt((0.066*nx)**2+(0.075*ny)**2)+extra
        h=min(h,l-SK_HIT-0.002)                    # 立ち姿では押さない
        d=h-SK_R; nm='pl_%s_%s'%(first,s)
        add_coll(nm,'upper_leg.'+s,(cx+nx*d,0.005+ny*d,0.90),(cx+nx*d,0.005+ny*d,0.50),SK_R); names.append(nm)
    return names
def make_chains(P):
    ch=[]
    for i in range(24):
        n=['skirt_%02d_1'%i,'skirt_%02d_2'%i]; ch.append(Chain(n,*P['skirt'],SK_HIT,plane_colls(n[0],0.0)))
        n=['suso_%02d_1'%i]; ch.append(Chain(n,*P['suso'],SK_HIT,plane_colls(n[0],globals().get('SUSO_EXTRA',0.014))))   # 118でパーカーの前を体へ寄せたので、VRM では 0.034 を使う
    for i in range(10): ch.append(Chain(['hair_%02d_1'%i,'hair_%02d_2'%i],*P['hair'],0.012,['head','neck','kata']))
    ch.append(Chain(['ahoge_1','ahoge_2'],*P['ahoge'],0.005,[]))
    for s in 'LR': ch.append(Chain(['himo_%s_%d'%(s,k) for k in (1,2,3)],*P['himo'],0.006,['mune']))
    ch.append(Chain(['hood_1','hood_2'],*P['hood'],0.01,[]))
    return ch
PARAM={'skirt':(1.2,0.3,0.35),'hair':(2.0,0.0,0.4),'ahoge':(2.5,0.0,0.3),'himo':(0.4,1.2,0.3),'hood':(3.0,0.0,0.5),'suso':(2.0,0.0,0.4)}
LEG=0.375+0.415
def motion(t):
    p=Pose(); f={}
    # 立ち姿
    for s,sg in (('L',1),('R',-1)):
        p.rot('upper_arm.'+s,'Y',70*sg); p.rot('lower_arm.'+s,'Y',8*sg)
    br=math.sin(t*2*math.pi/3.2)
    p.rot('chest','X',-0.8*br); p.rot('shoulder.L','Y',-1*br); p.rot('shoulder.R','Y',1*br)
    dz=0.0
    # 1) 左ひざ上げ 1.0-3.2
    k=bump(t,1.0,1.7,2.4,3.1)
    p.rot('upper_leg.L','X',-75*k); p.rot('lower_leg.L','X',85*k); p.rot('spine','X',3*k)
    # 2) 足ぶみ 3.4-6.2 (4歩)
    w=bump(t,3.4,3.7,5.9,6.2); ph=(t-3.4)/0.7*math.pi
    a=max(0,math.sin(ph))*w; b=max(0,-math.sin(ph))*w
    p.rot('upper_leg.R','X',-40*a); p.rot('lower_leg.R','X',55*a)
    p.rot('upper_leg.L','X',-40*b); p.rot('lower_leg.L','X',55*b)
    sw=math.sin(ph)*w
    p.rot('upper_arm.L','X',-18*sw); p.rot('upper_arm.R','X',18*sw)
    dz+= -0.012*abs(math.cos(ph))*w
    p.rot('hips','Y',2.5*sw)
    # 3) 体をひねる 6.4-8.6
    tw=bump(t,6.4,6.6,8.3,8.6)*math.sin((t-6.4)/1.1*2*math.pi)
    p.rot('hips','Z',22*tw); p.rot('spine','Z',14*tw); p.rot('chest','Z',10*tw); p.rot('head','Z',-12*tw)
    p.rot('upper_leg.L','Z',-22*tw); p.rot('upper_leg.R','Z',-22*tw)
    # 4) しゃがんで跳ぶ 8.8-10.6
    c=bump(t,8.8,9.25,9.4,9.6)*30+bump(t,10.0,10.12,10.2,10.5)*22
    cr=math.radians(c)
    for s in 'LR':
        p.rot('upper_leg.'+s,'X',-c); p.rot('lower_leg.'+s,'X',2*c); p.rot('foot.'+s,'X',-c)
    dz+= -LEG*(1-math.cos(cr))
    u=(t-9.55)/0.5
    if 0<u<1: dz+=0.13*4*u*(1-u)
    p.rot('spine','X',0.4*c)
    arms=bump(t,9.45,9.7,9.95,10.3)
    p.rot('upper_arm.L','Y',-45*arms); p.rot('upper_arm.R','Y',45*arms)
    # 5) 首ふり→うなずき 10.8-13.0
    hs=bump(t,10.8,11.0,12.0,12.2)*math.sin((t-10.8)/0.6*2*math.pi)
    p.rot('head','Z',26*hs); p.rot('neck','Z',8*hs)
    nd=bump(t,12.3,12.5,12.6,12.9)
    p.rot('head','X',16*nd)
    p.loc=Vector((0,0,dz))
    # 顔
    bl=max(bump(t,0.6,0.68,0.7,0.8),bump(t,4.5,4.58,4.6,4.7),bump(t,8.4,8.48,8.5,8.6))
    smile=bump(t,9.4,9.6,10.4,10.8)+bump(t,12.2,12.4,13.2,13.4)
    f['まばたき']=bl*(1-smile); f['笑い目']=smile; f['にっこり']=smile; f['まゆ_上げ']=smile*0.6
    f['あ']=bump(t,9.5,9.6,10.0,10.2)*0.7
    return p,f
FACE=('まばたき','笑い目','にっこり','まゆ_上げ','あ')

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
add_coll('mune','upperChest',(0,0.0,1.12),(0,0.0,1.24),0.13)
# スカート用: 列ごとに「ももの面」を大きい玉で近似（細い筒だと横へすべって足がつき抜けるため）
SK_R=0.22; SK_HIT=0.008
def skirt_colls(i):
    # ももの「前の面・後ろの面・横の面」を太い筒で近似。面の向きを真正面/真後ろ/真横にして、横すべりを止める。
    b=arm.data.bones['skirt_%02d_1'%i]; px,py=b.tail_local.x,b.tail_local.y; names=[]
    planes=[]
    if py<0.02: planes.append(((0,-1),'LR','f'))
    if py>-0.02: planes.append(((0,1),'LR','b'))
    if abs(px)>0.06: planes.append((((1,0) if px>0 else (-1,0)),'L' if px>0 else 'R','s'))
    for n,legs,tag in planes:
        for s in legs:
            cx=0.07 if s=='L' else -0.07
            if px*cx<-0.0015: continue          # 反対側の足の面は当てない（片足を上げた時に、前が全部めくれるのを防ぐ）
            h=0.066 if n[0] else 0.075
            h=min(h,n[0]*(px-cx)+n[1]*(py-0.005)-SK_HIT-0.002)     # 立ち姿では押さない
            R=SK_R if tag=='s' else 0.5      # 前後の面は平らに近く（横すべりで足の上が開くのを防ぐ）
            d=h-R; nm='sk%02d_%s%s'%(i,s,tag)
            add_coll(nm,'upper_leg.'+s,(cx+n[0]*d,0.005+n[1]*d,0.90),(cx+n[0]*d,0.005+n[1]*d,0.50),R); names.append(nm)
    return names
def make_chains(P):
    ch=[]
    for i in range(16): ch.append(Chain(['skirt_%02d_1'%i,'skirt_%02d_2'%i],P['skirt'][0],P['skirt'][1],P['skirt'][2],SK_HIT,skirt_colls(i)))
    for i in range(10): ch.append(Chain(['hair_%02d_1'%i,'hair_%02d_2'%i],P['hair'][0],P['hair'][1],P['hair'][2],0.012,['head','neck','kata']))
    ch.append(Chain(['ahoge_1','ahoge_2'],P['ahoge'][0],P['ahoge'][1],P['ahoge'][2],0.005,[]))
    for s in 'LR': ch.append(Chain(['himo_%s_%d'%(s,k) for k in (1,2,3)],P['himo'][0],P['himo'][1],P['himo'][2],0.006,['mune']))
    ch.append(Chain(['hood_1','hood_2'],P['hood'][0],P['hood'][1],P['hood'][2],0.01,[]))
    return ch
PARAM={'skirt':(1.2,0.3,0.35),'hair':(2.0,0.0,0.4),'ahoge':(2.5,0.0,0.3),'himo':(0.4,1.2,0.3),'hood':(3.0,0.0,0.5)}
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

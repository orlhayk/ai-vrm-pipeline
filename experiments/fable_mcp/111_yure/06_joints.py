# 依頼115: 関節の曲がりを見る一覧用の動き。1つの姿を1秒(30コマ)ずつ。見るコマは 各姿の最後 = 30*i+28
import math
exec(open('./work/mcp_workspace/111_yure/05_motion_v2.py').read())
FING=[f+'_'+k for f in ('thumb','index','middle','ring','little') for k in ('proximal','intermediate','distal')]
def P_stand(p,w):
    pass
def P_armup(p,w):
    for s,sg in (('L',1),('R',-1)): p.rot('upper_arm.'+s,'Y',-140*sg*w); p.rot('shoulder.'+s,'Y',-15*sg*w)
def P_armfwd(p,w):
    for s,sg in (('L',1),('R',-1)): p.rot('upper_arm.'+s,'Y',-70*sg*w); p.rot('upper_arm.'+s,'Z',-80*sg*w)
def P_elbow(p,w):
    for s,sg in (('L',1),('R',-1)): p.rot('lower_arm.'+s,'Z',-120*sg*w)
def P_sit(p,w):
    for s in 'LR': p.rot('upper_leg.'+s,'X',-90*w); p.rot('lower_leg.'+s,'X',90*w)
def P_legside(p,w):
    p.rot('upper_leg.L','Y',-45*w)
def P_bend(p,w):
    p.rot('spine','X',25*w); p.rot('chest','X',20*w)
def P_side(p,w):
    p.rot('spine','Y',15*w); p.rot('chest','Y',12*w)
def P_fist(p,w):
    for s,sg in (('L',1),('R',-1)):
        p.rot('lower_arm.'+s,'Z',-90*sg*w)
        for f in FING:
            if f.startswith('thumb'): continue
            p.rot(f+'.'+s,'Y',75*sg*w)
def P_head(p,w):
    p.rot('head','Z',40*w); p.rot('neck','Z',10*w); p.rot('head','X',-20*w)
def P_squat(p,w):
    c=70*w
    for s in 'LR': p.rot('upper_leg.'+s,'X',-c); p.rot('lower_leg.'+s,'X',2*c); p.rot('foot.'+s,'X',-c)
    p.loc=Vector((0,0,-LEG*(1-math.cos(math.radians(c)))))
POSES=[('立ち',P_stand),('腕を上へ',P_armup),('腕を前へ',P_armfwd),('ひじ',P_elbow),('すわる',P_sit),('足を横へ',P_legside),
       ('前かがみ',P_bend),('横へたおす',P_side),('にぎる',P_fist),('首',P_head),('しゃがむ',P_squat)]
def jmotion(t):
    p=Pose(); i=min(len(POSES)-1,int(t)); u=t-i
    w=sm(0,0.3,u)*(1-sm(0.95,1.0,u))
    if POSES[i][0] not in ('腕を上へ','腕を前へ'):
        for s,sg in (('L',1),('R',-1)): p.rot('upper_arm.'+s,'Y',70*sg)
    else:
        for s,sg in (('L',1),('R',-1)): p.rot('upper_arm.'+s,'Y',70*sg*(1-w))
    POSES[i][1](p,w)
    return p,{}
JFRAMES=[30*i+28 for i in range(len(POSES))]

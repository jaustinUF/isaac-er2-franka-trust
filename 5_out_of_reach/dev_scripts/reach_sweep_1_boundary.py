import sys,math,csv,collections,numpy as np
sys.path.insert(0,'/mnt/user-data/uploads/isaac/6A3c_IK_reach')
import matplotlib; matplotlib.use('Agg')
import stage6a3c_offline_predict_v2 as op, deproject as dp, roboticstoolbox as rtb
from spatialmath import SE3
op.configure(0.05)
panda=rtb.models.Panda()
cam=dp.load_calibration('/mnt/user-data/uploads/isaac/6A3c_IK_reach/calib_dump.json')
Tr=panda.fkine(op.READY_Q); pr=op.heading_deg(Tr.R)
psi=min((0.,90.,180.,-90.),key=lambda c:abs(op.wrap180(c-pr))); R=op.fingers_down_R(psi)
def ev(x,y,dz=0,q0=None):
    ik=op.solve(panda,SE3.Rt(R,[x,y,.15+dz]),op.READY_Q if q0 is None else q0); return ik
def bad(ik): return [k for k,v in ik['gates'].items() if not v]
def vis(x,y):
    c=np.array([[x+a*.025,y+b*.025,z] for a in(-1,1) for b in(-1,1) for z in(0,.05)])
    p=dp.project(cam,c); return bool((p[:,0]>0).all() and (p[:,0]<1280).all() and (p[:,1]>0).all() and (p[:,1]<720).all())
print('psi',psi)
print('CENTERLINE')
for x in list(np.arange(.10,.36,.05))+[.5,.65,.7,.75,.78]+list(np.arange(.79,.861,.005))+[.9,1.,1.1,1.2]:
    ik=ev(x,0); s=op.sweep(panda,op.plan_move(op.READY_Q,ik['q'])['Q'],x,0) if ik['success'] else None
    yx=dp.project(cam,[x,0,.05])[0]
    print(f"{x:.3f} ok={ik['ik_ok']} bad={bad(ik)} margin={ik['min_margin']:.4f} j{ik['limiting_joint']} jump={ik['max_jump']:.2f} n={ik['searches']} ms={ik['ms']:.0f} sweep={s and s['ok']} vis={vis(x,0)} v={yx[1]:.0f}")
def edge(b,lo=.5,hi=1.0):
    for _ in range(13):
        m=(lo+hi)/2
        if ev(m*math.cos(b),m*math.sin(b))['ik_ok']: lo=m
        else: hi=m
    return lo,hi
print('RADIAL EDGE')
for d in range(-90,91,15):
    b=math.radians(d); lo,hi=edge(b); f=ev(hi*math.cos(b),hi*math.sin(b))
    print(d,f"r={lo:.4f} xy=({lo*math.cos(b):.3f},{lo*math.sin(b):.3f}) just-outside bad={bad(f)}", 'vis+50mm',vis((lo+.05)*math.cos(b),(lo+.05)*math.sin(b)),'vis+150',vis((lo+.15)*math.cos(b),(lo+.15)*math.sin(b)))
# grid
n=0;cnt=collections.Counter();iso=[]
G={}
xs=np.arange(-.2,1.101,.05); ys=np.arange(-.9,.901,.05)
for x in xs:
    for y in ys:
        ik=ev(x,y); G[round(x,2),round(y,2)]=ik; cnt['ok' if ik['ik_ok'] else ','.join(bad(ik))]+=1
print(cnt)
print('map rows x, cols y -0.9..0.9: O ok, L limits only, J jump only, S solver fail, lower=not visible, + other')
for x in xs[::-1]:
    r=''
    for y in ys:
        ik=G[round(x,2),round(y,2)]; b=bad(ik); c='O' if not b else 'S' if 'solver' in b else 'L' if b==['limits'] else 'J' if b==['seed_jump'] else 'B' if set(b)=={'limits','seed_jump'} else 'X'
        r+=c if vis(x,y) else c.lower()
    print(f"{x:5.2f} {r}")

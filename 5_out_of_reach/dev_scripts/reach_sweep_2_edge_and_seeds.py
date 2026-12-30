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
def bis(f,lo,hi,n=16):
    for _ in range(n):
        m=(lo+hi)/2
        if f(m): lo=m
        else: hi=m
    return lo
print('gate edge',bis(lambda x:ev(x,0)['ik_ok'],.7,.9),'solver+limit edge',bis(lambda x:(lambda g:g['solver'] and g['limits'])(ev(x,0)['gates']),.7,.9))
for up in (.002,.004,.006,.008):
    print('droop up',up,'hover ok but correction refused beyond x=',round(bis(lambda x:(lambda a:a['ik_ok'] and ev(x,0,up,a['q'])['ik_ok'])(ev(x,0)),.7,.9),4))
print('near edge centerline: smallest x passing',.35-bis(lambda d:ev(.35-d,0)['ik_ok'],0,.05), 'solver ok w/ real limits only', [ (x,ev(x,0)['success'],round(ev(x,0)['min_margin'],3)) for x in (.28,.29,.30,.31,.32)])
print('align dq: cube x, hover offset -> dq max / ok')
for x in (.75,.78,.785,.79,.80,.805):
    for off in (-.005,.005,-.03):
        a=ev(x+off,0)
        if not a['ik_ok']: print(x,off,'hover refused'); continue
        b=op.solve(panda,SE3.Rt(R,[x,0,.15]),a['q']); d=np.abs(b['q']-a['q'])
        print(x,off,round(d.max(),3),'j',d.argmax()+1,b['ik_ok'])
print('side points refused')
for x,y in ((.2,.7),(.1,.65),(.3,0),(.129,.52),(.85,0),(.9,0),(.95,0),(.5,.75),(.0,.7)):
    k=ev(x,y); print((x,y),'r',round(math.hypot(x,y),3),bad(k),'solver',k['success'],'jump j',k['max_jump_joint'],round(k['max_jump'],2),'margin',round(k['min_margin'],3),'vis',vis(x,y))
    if k['success'] and not k['ik_ok']:
        # any solution (other seeds) passing everything?
        rng=np.random.default_rng(0); lo,hi=panda.qlim; g=0
        for i in range(40):
            q0=op.READY_Q+rng.uniform(-.8,.8,7); q0=np.clip(q0,lo+.05,hi-.05)
            s=op.solve(panda,SE3.Rt(R,[x,y,.15]),q0); j=np.abs(s['q']-op.READY_Q).max()
            g+= s['success'] and s['min_margin']>=.05 and j<=2.0
        print('   other-seed solutions passing all gates vs READY:',g,'/40')

"""Scanner -> vehicle rotation and lever arm for one scanner unit: match raw points to the LAS that CoPre made from the same PosT, by time stamp."""
import os,json,struct,numpy as np
from .core import *
def main(P,a):
    if P.heads()>1: raise SystemExit('calibrate works on jobs with one scanner; this job has %d'%P.heads())
    p=PosT(P.post); g=Geoid(a.geoid) if a.geoid!='none' else None; h=open(a.las,'rb').read(375); fmt=h[104]&63; L=struct.unpack('<H',h[105:107])[0]; off=struct.unpack('<I',h[96:100])[0]; n=struct.unpack('<I',h[107:111])[0] or struct.unpack('<Q',h[247:255])[0]; sc=np.array(struct.unpack('<6d',h[131:179])); to={1:20,3:20,4:20,5:20,6:22,7:22,8:22}.get(fmt)
    if to is None: raise SystemExit('The LAS has no time stamps')
    m=np.memmap(a.las,np.uint8,'r',off,(n,L)); tm=lambda i:float(np.frombuffer(m[i,to:to+8].tobytes(),'<f8')[0]); base=p.day0+18; t0,t1=tm(0),tm(n-1)
    if t0<1e8: raise SystemExit('LAS time is not UTC+18 s of 1970 as CoPre writes it: %.1f'%t0)
    scan=Scan(P,p,dict(M=np.array([[1,0,0],[0,.5,-.8660254],[0,.8660254,.5]]),l=np.zeros(3)),g); Q=[];X=[]; rng=np.random.default_rng(1)
    for i in np.linspace(n*.05,n*.9,6).astype(int):
        w=np.array(m[i:i+400000]); t=np.frombuffer(w[:,to:to+8].tobytes(),'<f8')-base; o=np.argsort(t); t=t[o]; xyz=np.frombuffer(w[:,:12].tobytes(),'<i4').reshape(-1,3)[o]*sc[:3]+sc[3:]; q=scan.raw(t[0]-.01,t[-1]+.01); q=q[np.argsort(q['t'],kind='stable')]
        if len(q)<1000: continue
        j=np.clip(np.searchsorted(q['t'],t),1,len(q)-1); j=np.where(abs(q['t'][j]-t)<abs(q['t'][j-1]-t),j,j-1); k=np.where((abs(q['t'][j]-t)<3e-7)&(q['nr'][j]==1))[0]; k=rng.choice(k,min(40000,len(k)),False); Q.append(q[j[k]]);X.append(xyz[k])
    if not Q: raise SystemExit('No LAS point has the same time as a raw point')
    def fit(q,x,cal,it=40):
        T=[p.poses(t-1,t+1) for t in np.unique(np.round(q['t'])[::200])]; T=np.unique(np.concatenate(T),axis=0); scan.cal=cal
        a_=[np.radians(np.interp(q['t'],T[:,0],T[:,k])) for k in(4,5,6)]; G=np.array([[np.cos(p.conv),-np.sin(p.conv),0],[np.sin(p.conv),np.cos(p.conv),0],[0,0,1]]); y,c=scan.place(q,T); b=np.einsum('nji,nj->ni',G@rot(*a_),x-c); v=np.c_[q['x'],q['y'],q['z']].astype(float); k=np.ones(len(v),bool)
        for _ in range(it): va,ba=v[k].mean(0),b[k].mean(0); U,_s,V=np.linalg.svd((b[k]-ba).T@(v[k]-va)); M=U@np.diag([1,1,np.linalg.det(U@V)])@V; l=ba-M@va; e=np.linalg.norm(b-v@M.T-l,axis=1); k=e<max(.02,4*np.median(e))
        return dict(M=M,l=l),e
    q,x=np.concatenate(Q[:-1]),np.concatenate(X[:-1]); cal,e=fit(q,x,scan.cal); T=np.unique(np.concatenate([p.poses(t-1,t+1) for t in np.unique(np.round(Q[-1]['t']))]),axis=0); scan.cal=cal; d=X[-1]-scan.place(Q[-1],T)[0]; r=np.percentile(np.linalg.norm(d,axis=1),[50,95]); print('fit residual median %.4f m; block not used in the fit: median %.4f, 95%% %.4f m, mean'%(np.median(e),*r),d.mean(0).round(4))
    if r[0]>.03: raise SystemExit('Difference too large: the LAS was probably made with another PosT, another height system or with point refinement on. Nothing saved.')
    os.makedirs(os.path.join(HERE,'calib'),exist_ok=True); f=os.path.join(HERE,'calib',os.path.splitext(os.path.basename(P.ep()))[0]+'.json')
    if os.path.exists(f): f=f[:-5]+'.new.json'
    json.dump(dict(M=cal['M'].tolist(),l=cal['l'].tolist(),source=f'{os.path.basename(a.las)} with {os.path.basename(P.post)}; check residual median {r[0]:.4f} m'),open(f,'w'),indent=1); print('saved',f)

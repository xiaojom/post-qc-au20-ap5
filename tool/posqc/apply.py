"""Write an adjusted copy of a PosT. Only Latitude, Longitude, H-Ell, Roll, Pitch, Heading change; every other byte is copied."""
import os,csv,shutil,numpy as np
from .core import *
from . import desaw
ENDS=None
def write(p,new,fn,chunk=200000):
    """fn(s, E, N, h, att) -> corrected E,N,h,att for one chunk (chunks overlap nothing). new must not exist"""
    if os.path.exists(new): raise SystemExit('exists already, choose another name: '+new)
    r=bytes(p.rec[0]); pos=[];q=0
    for _ in range(7):
        while r[q]==32:q+=1
        a=q
        while r[q]!=32:q+=1
        pos.append((a,q))
    en=[b for _,b in pos]; dec=[r[a:b].decode().split('.')[1] for a,b in pos]; dec=[len(x) for x in dec]; wd=[en[i]-en[i-1] for i in range(1,7)]; mx=np.zeros(6); nch=0
    with open(p.path,'rb') as f, open(new,'xb') as g:
        g.write(f.read(p.head))
        for i in range(0,p.n,chunk):
            j=min(i+chunk,p.n); b=np.array(p.rec[i:j]); d=p.table(slice(i,j)); E,N=p.fwd.transform(d['lon'],d['lat']); at=np.c_[d['roll'],d['pitch'],d['heading']]; O=np.c_[E,N,d['h'],at]; Q=fn(i,j,d['s'],O.copy()); ch=np.abs(Q-O).max(1)>1e-7
            if ch.any():
                lo,la=p.fwd.transform(Q[:,0],Q[:,1],direction='INVERSE'); xy=(np.abs(Q[:,:2]-O[:,:2]).max(1)>1e-7); la=np.where(xy,la,d['lat']); lo=np.where(xy,lo,d['lon']); fmt='%%%d.%df'*6%tuple(x for k in range(6) for x in(wd[k],dec[k+1])); k=np.where(ch)[0]
                new_=[(fmt%(la[m],lo[m],Q[m,2],Q[m,3],Q[m,4],round(Q[m,5]%360,dec[6])%360)).encode() for m in k]; w=en[6]-en[0]
                if any(len(x)!=w for x in new_): raise SystemExit('a number does not fit its column')
                b[k,en[0]:en[6]]=np.frombuffer(b''.join(new_),np.uint8).reshape(-1,w); mx=np.maximum(mx,np.abs(Q-O).max(0)); nch+=len(k)
            g.write(b.tobytes())
        f.seek(p.head+p.n*p.L); g.write(f.read())
    ts=p.path[:-5]+'.ts'
    if os.path.exists(ts): shutil.copy2(ts,new[:-5]+'.ts')
    print(f'wrote {new}: {nch} of {p.n} records changed; largest change E {mx[0]:.3f} N {mx[1]:.3f} H {mx[2]:.3f} m, roll {mx[3]:.3f} pitch {mx[4]:.3f} heading {mx[5]:.3f} deg'); return mx
def height_steps(p):
    s=p.times-p.day0; from .core import COLS; w=slice(None); out=[]; S0=None
    H=np.empty(p.n)
    for i in range(0,p.n,400000): H[i:i+400000]=p.table(slice(i,min(i+400000,p.n)))['h']
    s0,J=desaw.steps(s,H); return s,s0,J
def main(P,a):
    p=PosT(P.post); C=np.zeros((2,7)); C[:,0]=[-1e9,1e9]
    if a.corrections!='none':
        r=[x for x in csv.reader(open(a.corrections,encoding='utf-8-sig')) if x and not x[0].lower().startswith(('utc','#'))]; C=np.array([[sod(x[0]),*map(float,x[1:7])] for x in r]); assert (np.diff(C[:,0])>0).all(),'times must increase'
        if np.abs(C[[0,-1],1:]).max()>0: print('note: the first or last row is not zero; its value is kept to the end of the job')
    s0=None
    if a.smooth_steps: _,s0,J=height_steps(p); print('height steps at whole seconds: median %.4f m, removed'%np.median(np.abs(J)))
    def fn(i,j,s,Q):
        for k in range(6): Q[:,k]+=np.interp(s,C[:,0],C[:,k+1])
        if s0 is not None: Q[:,2]+=desaw.correction(s,s0,J)
        return Q
    write(p,a.new,fn)

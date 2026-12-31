"""Stage 2: thin clouds where the car passes a place twice; how far is pass 2 from pass 1? (plan, height, heading)"""
import os,sys,json,csv,subprocess,numpy as np
from .core import *
R_MAX=45.; HALF=5.
def sites(p,scan,health,maxn):
    """pairs (time1,time2). Suspect stretches first, then evenly over the job. The partner is preferably outside the suspect stretches."""
    a,b=scan.files[0][1],max(x[2] for x in scan.files); T=p.poses(max(a,p.times[0]-p.day0),min(b,p.times[-1]-p.day0),max(1,round(1/p.interval()))); s,X,H=T[:,0],T[:,1:3],np.radians(T[:,6]); Z=T[:,3]; V=np.hypot(*np.gradient(X,s,axis=0).T); inn=np.array([scan.covered(t-HALF-1) and scan.covered(t+HALF+1) for t in s]); mv=inn&(V>1.5); sus=np.zeros(len(s),bool)
    for x,y in health.get('suspect',[]): sus|=(s>=x-2)&(s<=y+2)
    C=[]
    for t0 in np.arange(s[0],s[-1],20):
        m=np.where((s>=t0)&(s<t0+20)&mv)[0]; best=None
        for i in m[::4]:
            d=np.hypot(*(X-X[i]).T); q=np.where(mv&(abs(s-s[i])>90)&(d<25)&(abs(Z-Z[i])<1.5))[0]
            if len(q): c=d[q]+30*sus[q]; j=c.argmin(); best=min(best or (1e9,),(c[j],i,q[j],d[q[j]]))
        if best and len(best)>1: C.append((*best[1:],sus[best[1]] or sus[best[2]]))
    keep=[]
    for i,j,d,u in sorted(C,key=lambda c:(not c[3],c[2])):
        if any(min(abs(s[i]-s[k])+abs(s[j]-s[l]),abs(s[i]-s[l])+abs(s[j]-s[k]))<25 for k,l,_,_ in keep): continue
        keep.append((i,j,d,u))
    A=[k for k in keep if k[3]]; B=[k for k in keep if not k[3]]; na=min(len(A),max(maxn*2//3,maxn-len(B))); pick=lambda L,n:[sorted(L,key=lambda k:s[k[0]])[q] for q in sorted(set(np.linspace(0,len(L)-1,n).round().astype(int)))] if n>0 and L else []
    out=pick(A,na); out+=pick(B,maxn-len(out)); cov=100*np.mean([any(abs(s[i]-s[k])<20 or abs(s[i]-s[l])<20 for k,l,_,_ in keep) for i in np.where(mv)[0][::10]])
    return [dict(id=n+1,t1=float(min(s[i],s[j])),t2=float(max(s[i],s[j])),apart=float(d),E=float(X[i,0]),N=float(X[i,1]),same_direction=bool(np.cos(H[i]-H[j])>0),suspect=bool(u)) for n,(i,j,d,u) in enumerate(sorted(out,key=lambda k:s[k[0]]))],cov
def cloud(scan,posts,t,O,rmax=R_MAX,half=HALF):
    """thin cloud of 2 x half seconds: points placed with each PosT in posts, and the scanner position (for the first)"""
    P=[p.poses(t-half-.5,t+half+.5) for p in posts]; out=[]; zl=None
    for h in np.arange(-half,half,2.):
        q=scan.raw(t+h,min(t+h+2,t+half)); q=q[(q['dis']<rmax)&(q['dis']>2.5)]
        if not len(q): continue
        x,c=scan.place(q,P[0]); x=x-O
        if zl is None: zl=np.percentile(x[::50,2],20)+.4
        lo=x[:,2]<zl; k=np.where(lo[:,None],np.floor(x/.14)+20000,np.floor(x/.05)+20000).astype(np.int64); u=np.unique((k[:,0]*80021+k[:,1])*80021+k[:,2],return_index=True)[1]; q=q[u]; out.append([x[u].astype(np.float32),(c[u]-O).astype(np.float32),*[(scan.place(q,T)[0]-O).astype(np.float32) for T in P[1:]]])
    if not out: raise ValueError('no scanner points at '+hms(t))
    z=[np.concatenate(v) for v in zip(*out)]; return z[0],z[1],[z[0]]+z[2:]
STEADY=(2.,.03); MOVED=(1.5,.03)   # cm, deg: repeat limit; smallest difference between all and high surfaces that counts as movement
def judge(r):
    """numbers and grade of one place from match.repeat(). Movement suspected: the surfaces above cars and people are used, and the grade is CHECK at best"""
    A,H=r['all'],r['high']; use=A; dev=r['all_dev']; mv='not tested' if A else None; o=dict(moved_plan_cm=None,moved_heading_deg=None)
    if A and H:
        d=100*float(np.hypot(A[0]-H[0],A[1]-H[1])); h=None if None in(A[2],H[2]) else abs(A[2]-H[2]); o=dict(moved_plan_cm=round(d,1),moved_heading_deg=None if h is None else round(h,3))
        s=d>max(MOVED[0],100*(r['all_dev'][0]+r['high_dev'][0])) or (h is not None and h>max(MOVED[1],r['all_dev'][1]+r['high_dev'][1])); mv='SUSPECTED' if s else 'no'
        if s: use,dev=H,r['high_dev']
    elif H: use,dev,mv=H,r['high_dev'],'filtered'
    cm=lambda v:None if v is None else round(100*v,1); E,N,hd=use or (None,)*3; pd,hv=dev or (None,None); pl=None if E is None else float(np.hypot(E,N)); hh=cm(r['height']); pc=cm(pl)
    steady=None if pc is None else not(100*pd>STEADY[0] or (hv is not None and hv>STEADY[1]))
    bad=(pc is not None and pc>5) or (hh is not None and abs(hh)>5) or (hd is not None and abs(hd)>.10); mid=(pc is not None and pc>3) or (hh is not None and abs(hh)>3) or (hd is not None and abs(hd)>.06) or steady is False or mv=='SUSPECTED'
    return dict(plan_cm=pc,dE_cm=cm(E),dN_cm=cm(N),heading_deg=None if hd is None else round(hd,3),height_cm=hh,plan_repeat_cm=cm(pd),heading_repeat_deg=None if hv is None else round(hv,3),steady=steady,movement=mv,**o,runs_used=r['runs'],runs_used_high=r['runs_high'],
                grade='NOT MEASURED' if pc is None and hh is None else 'FAIL' if bad else 'CHECK' if mid else 'PASS',same_as_checked=False)
def work(P,a,part):
    """one process: a few sites, then exit (the scanner library does not give memory back)"""
    from . import match; J=json.load(open(os.path.join(a.out,'sites.json'))); posts=[PosT(P.post)]+([PosT(a.compare)] if a.compare else []); g=geoid(a.geoid); scan=source(P,posts[0],a,g); os.makedirs(os.path.join(a.out,'clouds'),exist_ok=True); cm=lambda v:None if v is None else round(100*v,1)
    for S in [s for s in J if s['id'] in part]:
        try:
            O=np.array([S['E'],S['N'],0.]); (x1,v1,A1),(x2,v2,A2)=[cloud(scan,posts,S[t],O) for t in('t1','t2')]; res=[]
            for q1,q2 in zip(A1,A2):
                if res and max(abs(q1-A1[0]).max(),abs(q2-A2[0]).max())<.001: res.append(dict(res[0],same_as_checked=True)); continue   # both PosT give the same points here
                r=match.repeat(q1,v1,q2,v2,S['id'],a.runs,a.above); res.append(judge(r))
            np.savez_compressed(os.path.join(a.out,'clouds','site%03d.npz'%S['id']),**{f'pass{k+1}_{j}':q for k,A in enumerate((A1,A2)) for j,q in enumerate(A)},pass1_scanner=v1,pass2_scanner=v2,origin=O); print(json.dumps(dict(id=S['id'],res=res)),flush=True)
        except Exception as e: print(json.dumps(dict(id=S['id'],error=repr(e)[:200])),flush=True)
def main(P,a):
    if a.worker: return work(P,a,[int(x) for x in a.worker.split(',')])
    os.makedirs(a.out,exist_ok=True); h=os.path.join(a.out,'health.json')
    if not os.path.exists(h): raise SystemExit('Run the health stage into the same --out folder first; it tells where to look.')
    H=json.load(open(h)); p=PosT(P.post); g=geoid(a.geoid); scan=source(P,p,a,g); S,cov=sites(p,scan,H,a.max_sites)
    if a.las and a.compare: raise SystemExit('--las and --compare cannot be used together: a LAS belongs to one PosT')
    if not S: raise SystemExit('The car never passes the same place twice (within 25 m, 90 s apart). Use GCP/CP instead.')
    json.dump(S,open(os.path.join(a.out,'sites.json'),'w'),indent=1); print(len(S),'places chosen,',sum(s['suspect'] for s in S),'in suspect stretches; driving time with a second pass %.0f%%'%cov,flush=True)
    ids=[s['id'] for s in S]; ch=[ids[i:i+3] for i in range(0,len(ids),3)]; res={}; run=[]; me=os.path.join(HERE,'post_qc.py'); base=[sys.executable,me,'overlap','--project',P.dir,'--post',P.post,'--out',a.out,'--geoid',a.geoid,'--runs',str(a.runs),'--above',str(a.above)]+(['--compare',a.compare] if a.compare else [])+(['--calib',a.calib] if a.calib else [])+(['--las',*a.las] if a.las else [])
    import time
    while ch or run:
        while ch and len(run)<3: c=ch.pop(0); run.append((c,subprocess.Popen(base+['--worker',','.join(map(str,c))],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True)))
        c,q=run.pop(0); t=q.communicate()[0]
        for l in t.splitlines():
            if l.startswith('{'): r=json.loads(l); res[r['id']]=r
    names=['checked']+(['compare'] if a.compare else []); rows=[]
    for s in S:
        r=res.get(s['id'],dict(error='worker stopped'))
        for k,n in enumerate(names):
            v=r['res'][k] if 'res' in r else dict(grade='NOT MEASURED'); q=s.setdefault('result',{})[n]=dict(v,error=r.get('error')); g_=v.get
            rows.append([s['id'],n,hms(s['t1']),hms(s['t2']),round(s['E'],1),round(s['N'],1),round(s['apart'],1),'same' if s['same_direction'] else 'opposite',int(s['suspect']),g_('plan_cm'),g_('dE_cm'),g_('dN_cm'),g_('height_cm'),g_('heading_deg'),q['grade'],g_('plan_repeat_cm'),g_('heading_repeat_deg'),{True:'yes',False:'NO'}.get(g_('steady'),''),g_('movement'),g_('moved_plan_cm'),g_('moved_heading_deg'),int(bool(g_('same_as_checked')))])
    json.dump(S,open(os.path.join(a.out,'overlap.json'),'w'),indent=1)
    with open(os.path.join(a.out,'overlap.csv'),'w',newline='') as f: w=csv.writer(f); w.writerow(['site','post','pass1_utc','pass2_utc','E','N','car_paths_apart_m','directions','suspect','plan_cm','pass2_minus_pass1_E_cm','pass2_minus_pass1_N_cm','pass2_minus_pass1_height_cm','heading_deg','grade','plan_repeat_cm','heading_repeat_deg','steady','movement','all_minus_high_plan_cm','all_minus_high_heading_deg','same_points_as_checked']); w.writerows(rows)
    print('site post     pass1    pass2    susp plan (+-)      height heading (+-)     grade         steady movement'); f=lambda v,k:('%'+k)%v if v is not None else '-'
    for r in rows: print('%3d  %-8s %s %s  %d  %5s (%4s)  %6s  %7s (%5s)  %-12s  %-5s  %s'%(r[0],r[1],r[2],r[3],r[8],f(r[9],'.1f'),f(r[15],'.1f'),f(r[12],'+.1f'),f(r[13],'+.3f'),f(r[16],'.3f'),r[14],r[17] or '-',(r[18] or '-')+('  (same points)' if r[21] else '')))
    for n in names:
        q=[r for r in rows if r[1]==n]; pl=[r[9] for r in q if r[9] is not None]; hh=[abs(r[12]) for r in q if r[12] is not None]; print(n,{g_:sum(r[14]==g_ for r in q) for g_ in('PASS','CHECK','FAIL','NOT MEASURED')},'plan median %.1f max %.1f cm'%(np.median(pl),max(pl)) if pl else '','height median %.1f max %.1f cm'%(np.median(hh),max(hh)) if hh else '')
        print('   ','not steady %d, movement suspected %d, movement not tested %d of %d measured in plan. (+-) = largest change over %d runs with other surfaces'%(sum(r[17]=='NO' for r in q),sum(r[18]=='SUSPECTED' for r in q),sum(r[18]=='not tested' and r[9] is not None for r in q),len(pl),a.runs))

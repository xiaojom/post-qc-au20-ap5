"""Stage 1: checks of the trajectory file itself. Uses only the PosT and the POS engine files. No point cloud."""
import os,json,csv,numpy as np
from .core import *
LIM=dict(step=.02,sep_plan=.05,sep_h=.08,sep_lost=.20,sep_yaw=.10,park_drift=.10,course=.06,course_fail=.12,static_min=60.,turn_min=360.,end_gap=15.,end_fixed=90.,base_km=10.)
def runs(mask,s,gap=5.,minlen=1.):
    """list of (start,end) where mask is true, closing gaps shorter than gap"""
    o=[]
    for x in s[mask]:
        if o and x-o[-1][1]<=gap: o[-1][1]=x
        else: o.append([x,x])
    return [(a,b) for a,b in o if b-a>=minlen]
def sawtooth(p):
    """largest height step between two records, per second, in 60 windows over the job"""
    m=[]
    for i in np.linspace(0,max(p.n-4000,0),60).astype(int):
        h=p.table(slice(i,min(i+4000,p.n)))['h']; d=abs(np.diff(h)); k=len(d)//200*200; m+=d[:k].reshape(-1,200).max(1).tolist() if k else [d.max()]
    return np.percentile(m,[50,95])
def course(s,E,N,h,roll,conv,dt):
    """heading minus direction of travel. The car cannot slide sideways, so on clean GNSS a slow change is a heading error. A constant offset over the whole job is not visible here."""
    k=max(1,round(.5/dt)); de=np.full(len(s),np.nan);dn=de.copy(); de[k:-k]=E[2*k:]-E[:-2*k]; dn[k:-k]=N[2*k:]-N[:-2*k]; v=np.hypot(de,dn)/(2*k*dt); H=np.convolve(h,np.r_[.5,np.ones(2*k-1),.5]/(2*k),'same'); w=np.convolve(np.gradient(h,dt),np.ones(2*k+1)/(2*k+1),'same'); d=np.degrees((np.radians(H)-np.arctan2(de,dn)-conv+np.pi)%(2*np.pi)-np.pi); w=np.radians(w)
    g=(v>3)&(abs(np.degrees(w))<6)&np.isfinite(d); q=np.full(len(s),np.nan)
    if g.sum()<3000: return q
    A=lambda m:np.c_[np.ones(m.sum()),w[m]/v[m],w[m]*v[m],roll[m]]; W=g&(abs(d-np.median(d[g]))<2)
    for _ in range(8): x=np.linalg.lstsq(A(W),d[W],rcond=None)[0]; q[g]=d[g]-A(g)@x; W=g&(abs(q)<.25)
    q[g]-=np.median(q[g]); return q
def bases(P):
    """[(file, lon, lat)] of the base stations in GPS/Base/Base.csv, as CoPre saved them"""
    f=os.path.join(P.dir,'GPS','Base','Base.csv'); o=[]
    if not os.path.exists(f): return o
    def deg(t): a=[float(x) for x in t.strip()[:-1].split(':')]; v=a[0]+a[1]/60+a[2]/3600; return -v if t.strip()[-1] in 'WS' else v
    for r in csv.reader(open(f,encoding='utf-8-sig',errors='replace')):
        try: o.append((r[1],deg(r[2]),deg(r[3])))
        except (IndexError,ValueError): pass
    return o
def finish(s,h,fixed,park,scan_end):
    """end of the job, the start-up of the reverse solution: turns (after the last scan, or in the 5 min before the stop), then a stop that lasts to the end of the file. Returns numbers, level, text"""
    e=float(s[-1]); last=park[-1] if park and e-park[-1][1]<=LIM['end_gap'] else None; stop=last[1]-last[0] if last else 0.; to=last[0] if last else e
    turn=lambda a,b:float(np.abs(np.diff(h[(s>=a)&(s<=b)][::10])).sum()) if ((s>=a)&(s<=b)).sum()>20 else 0.
    t=turn(scan_end,to); near=turn(to-300,to); fx=100*float(fixed[(s>=last[0])&(s<=last[1])].mean()) if last else None; R=dict(last_scan_end=hms(scan_end),file_end=hms(e),stop_at_end_s=round(stop),turned_after_scan_deg=round(t),turned_5min_before_stop_deg=round(near),fixed_during_stop_percent=None if fx is None else round(fx),scan_after_file_s=round(max(scan_end-e,0.),1))
    x=[]
    if scan_end>e+1: x.append(f'the scanner ran {scan_end-e:.0f} s longer than this PosT: those points have no trajectory')
    if stop<LIM['static_min']: x.append('stop too short' if last else 'the file ends while the car moves or just after')
    if max(t,near)<LIM['turn_min']: x.append('too few turns before the last stop')
    if fx is not None and fx<LIM['end_fixed']: x.append(f'GNSS fixed only {fx:.0f}% of the stop: not open sky')
    text=f'parked {stop:.0f} s to the end of the file (want {LIM["static_min"]:.0f}+); turned {max(t,near):.0f} deg before that stop (want {LIM["turn_min"]:.0f}+), {t:.0f} deg of it after the last scan'
    if not x and t<LIM['turn_min']: text+='. The turns were made while scanning: enough for the reverse solution; next time turn after the scan'
    return R,'CHECK' if x else 'PASS',text+('. Problem: '+'; '.join(x)+'. The reverse solution starts here: test the last minutes' if x else '')
def run(P,out,vehicle=True):
    os.makedirs(out,exist_ok=True); p=PosT(P.post); step=max(1,round(.1/p.interval())); dt=step*p.interval(); d=p.table(slice(0,p.n,step)); s=d['s']; E,N=p.fwd.transform(d['lon'],d['lat']); h=np.degrees(np.unwrap(np.radians(d['heading']))); F=[]; R=dict(file=P.post,date_utc=p.date,records=p.n,interval_s=p.interval(),start=hms(s[0]),end=hms(s[-1]),epsg=p.epsg,project_uses=P.named)
    add=lambda level,name,text,t=None:F.append(dict(level=level,check=name,text=text,intervals=[(hms(a),hms(b)) for a,b in (t or [])],raw=[(float(a),float(b)) for a,b in (t or [])]))
    # 1 format
    g=np.diff(p.times); bad=np.where((g<=0)|(g>1.5*p.interval()))[0]; nan=[k for k in COLS if not np.isfinite(d[k]).all()]; ok=not len(bad) and not nan and not p.tail; add('PASS' if ok else 'FAIL','file format',f'{p.n} records, {len(bad)} time gaps, columns with bad numbers: {nan or "none"}',[(p.times[i]-p.day0,p.times[i+1]-p.day0) for i in bad[:20]])
    # 2 sawtooth
    a,b=sawtooth(p); R['height_step_m']=[float(a),float(b)]; add('FAIL' if b>LIM['step'] else 'PASS','saw-tooth / jumps',f'largest height step between records, per second: median {a:.4f} m, 95% {b:.4f} m (normal: about 0.002 m)')
    # 3 forward / reverse
    f=P.engine('dts_sep') or P.engine('dtf_sep'); S=np.interp; sp=np.hypot(d['sepe'],d['sepn']); su=abs(d['seph']); sy=np.zeros(len(s)); own=True
    if f:
        z=separation(f,p.day0); lat=d['lat']; tm=[]
        if len(z)>100: sy=S(s,z[:,0],abs((z[:,4]+180)%360-180)); srp=S(s,z[:,0],np.hypot(z[:,5],z[:,6])); q=np.hypot(S(s,z[:,0],z[:,1]),S(s,z[:,0],z[:,2])); own=np.percentile(abs(q-sp),95)<.01; R['separation_file']=os.path.basename(f)+('' if own else ' (does NOT belong to this PosT: not used)')
        if not own: sy=np.zeros(len(s))
    w=runs((sp>LIM['sep_plan'])|(su>LIM['sep_h']),s); lost=runs((sp>LIM['sep_lost'])|(su>LIM['sep_lost']),s); tot=sum(b-a for a,b in w); good=100*np.mean((sp<.02)&(su<.03)); R['fwd_rev']=dict(within_2_3cm_percent=round(good,1),over_limit_s=round(tot),max_plan_m=float(sp.max()),max_height_m=float(su.max()))
    add('CHECK' if w else 'PASS','forward vs reverse position',f'{good:.1f}% of the time within 2 cm plan and 3 cm height; {tot:.0f} s over {LIM["sep_plan"]*100:.0f} cm plan or {LIM["sep_h"]*100:.0f} cm height; max plan {sp.max():.2f} m, height {su.max():.2f} m. A small separation is needed but does not prove the result.',w)
    y=runs(sy>LIM['sep_yaw'],s,10); add('CHECK' if y else 'PASS','forward vs reverse heading',f'heading separation max {sy.max():.2f} deg' if own and f else 'no matching engine separation file: heading not compared',y)
    # 4 GNSS use
    v=np.hypot(np.gradient(E,dt),np.gradient(N,dt)); v=np.convolve(v,np.ones(11)/11,'same'); st=np.convolve(v,np.ones(21)/21,'same')<.03; fx=d['amb']>0; weak=(sp>LIM['sep_plan'])|(su>LIM['sep_h']); vweak=(sp>LIM['sep_lost'])|(su>LIM['sep_lost']); cl=np.where(vweak,3,np.where(weak,2,np.where(fx,0,1))); names=['GNSS fixed leads','GNSS float, INS smooths','GNSS weak, INS carries','INS only in practice']; R['time_share_percent']={n:round(100*float((cl==i).mean()),1) for i,n in enumerate(names)}; R['standstill_s']=round(float(st.sum()*dt)); R['satellites']=dict(median=float(np.median(d['ns'])),p5=float(np.percentile(d['ns'],5)))
    add('INFO','GNSS / INS share','; '.join(f'{n} {x}%' for n,x in R['time_share_percent'].items())+f'; satellites median {np.median(d["ns"]):.0f}'); q=runs(~fx,s,3,3); R['float_intervals']=[(hms(a),hms(b)) for a,b in q]
    # 5 SLAM
    pc=glob.glob(os.path.join(glob.escape(P.dir),'GPS','Rtk','Slam','*.pcap')); dts=P.engine('dts')
    if dts:
        r=[]
        for l in open(dts,errors='replace'):
            if l[:2]=='20':
                c=l.split()
                if len(c)>14: r.append((float(c[2])*604800+float(c[3])+86400*3657-18-p.day0,float(c[7])+float(c[8])/60+float(c[9])/3600,float(c[10])+float(c[11])/60+float(c[12])/3600,float(c[13])))
        r=np.array(r); k=(r[:,0]>s[1])&(r[:,0]<s[-2]); r=r[k]; dm=np.hypot((S(r[:,0],s,d['lat'])-r[:,1])*110600,(S(r[:,0],s,d['lon'])-r[:,2])*111320*np.cos(np.radians(p.lat0))); same=np.percentile(dm,99)<.02; R['slam']=dict(raw_data=bool(pc),used=False if same else None)
        add('INFO','SLAM',('SLAM laser data exist, ' if pc else 'no SLAM laser data, ')+('and the PosT equals the GNSS/INS result: SLAM was NOT used' if same else 'and the PosT differs from the GNSS/INS file in this folder: edited, from another run, or SLAM-aided'))
    # 6 start-up of each session: stop, turning, stop
    park=[(a,b) for a,b in runs(st,s,1.5,15)]; dr=[(a,b,S(b-1,s,h)-S(a+1,s,h)) for a,b in park]; bad=[x for x in dr if abs(x[2])>LIM['park_drift']]; R['stops']=[dict(start=hms(a),seconds=round(b-a),heading_change_deg=round(float(c),3)) for a,b,c in dr]
    add(('CHECK' if vehicle else 'INFO') if bad else 'PASS','heading while parked','the heading must not move while the car stands still. '+('; '.join(f'{hms(a)} for {b-a:.0f} s: {c:+.2f} deg' for a,b,c in bad) or f'largest change {max([abs(x[2]) for x in dr],default=0):.2f} deg'),[x[:2] for x in bad]); R['sessions']=[]
    try:
        from . import ltlaser; ft=[ltlaser.time_range(f)[1:] for f in P.ltp()]; ft=sorted((a-p.day0,b-p.day0) if a>1e8 else (a,b) for a,b in ft); ses=[]
        for a,b in ft:
            if ses and a-ses[-1][1]<60: ses[-1][1]=b
            else: ses.append([a,b])
    except Exception as e: ses=[]; add('INFO','scan sessions','scanner files could not be read: %r'%e)
    hit=lambda a,b:not ses or any(a<y and b>x for x,y in ses); edited=R.get('slam',{}).get('used',False) is None; ls=[x for x in lost if hit(*x)]
    if ls: add('CHECK' if edited else 'FAIL','position weak while scanning',f'separation above {LIM["sep_lost"]*100:.0f} cm: only the INS holds the position here'+('. This PosT was adjusted: these columns still describe the CoPre solution, so test these stretches with overlap or GCP' if edited else ''),ls)
    if len(ls)<len(lost): add('INFO','position weak, no scan',f'separation above {LIM["sep_lost"]*100:.0f} cm but the scanner was off: harmless for the cloud',[x for x in lost if not hit(*x)])
    pr=s[0]
    for a,b in ses if vehicle else []:
        m=(s>=pr)&(s<=a); pk=sum(min(y,a)-x for x,y in park if x<a and y>pr); tr=float(np.abs(np.diff(h[m][::10])).sum()) if m.sum()>20 else 0.; ok=pk>=LIM['static_min'] and tr>=LIM['turn_min']; R['sessions'].append(dict(scan_start=hms(a),scan_end=hms(b),parked_before_s=round(pk),turned_before_deg=round(tr))); add('PASS' if ok else 'CHECK','start-up before scan '+hms(a),f'parked {pk:.0f} s (want {LIM["static_min"]:.0f}+), turned {tr:.0f} deg in total (want {LIM["turn_min"]:.0f}+)'); pr=b
    if vehicle and ses:
        R['finish'],l_,t_=finish(s,h,fx,park,ses[-1][1]); add(l_,'end of job after scan '+hms(ses[-1][1]),t_)
    elif vehicle: add('INFO','end of job','scan times are not known: end not tested')
    b_=bases(P)
    if b_:
        km=np.min([np.hypot(E-e,N-n) for e,n in(p.fwd.transform(lo,la) for _,lo,la in b_)],0)/1000; far=[x for x in runs(km>LIM['base_km'],s,30) if hit(*x)]; R['base']=dict(files=[x[0] for x in b_],max_km=round(float(km.max()),1),far_s=round(sum(b-a for a,b in far)))
        add('CHECK' if far else 'PASS','distance to base station',f'up to {km.max():.1f} km from the nearest of {len(b_)} base station(s) (want {LIM["base_km"]:.0f} or less while scanning)'+('. Height can be wrong here although every CoPre number looks right: use a second base near these minutes, or check points' if far else ''),far)
    else: add('INFO','distance to base station','no base station list in GPS/Base: distance not tested')
    # 7 heading against travel
    inn=np.zeros(len(s),bool)
    for a,b in ses: inn|=(s>=a)&(s<=b)
    if not ses: inn[:]=True
    c=course(s,E,N,h,d['roll'],p.conv,dt) if vehicle else np.full(len(s),np.nan); mn=[]
    for a in np.arange(s[0]//60*60,s[-1],60):
        k=(s>=a)&(s<a+60)&np.isfinite(c)
        if k.sum()*dt>8: x=np.median(c[k]); mn.append((a+30,x,max(1.85*np.median(abs(c[k]-x))/np.sqrt(k.sum()*dt),.01)))
    mn=np.array(mn).reshape(-1,3); np.save(os.path.join(out,'course_minutes.npy'),mn)
    if len(mn):
        q=np.convolve(np.pad(mn[:,1],1,'edge'),[.25,.5,.25],'valid'); hot=(abs(q)>LIM['course'])&(abs(mn[:,1])>3*mn[:,2]); I=[]
        for i in np.where(hot)[0]:
            if I and mn[i,0]-I[-1][1]<=120: I[-1][1]=mn[i,0]+30; I[-1][2]+=1
            else: I.append([mn[i,0]-30,mn[i,0]+30,1])
        I=[(a,b) for a,b,n in I if n>=3 and inn[(s>=a)&(s<=b)].any()]; mx=max([abs(q[(mn[:,0]>=a)&(mn[:,0]<=b)]).max() for a,b in I],default=0)
        add(('FAIL' if mx>LIM['course_fail'] else 'CHECK') if I else 'PASS','heading against direction of travel',f'heading leaves the direction of travel by up to {mx:.2f} deg for 3 min or more ({np.tan(np.radians(mx))*2000:.0f} cm at 20 m)' if I else f'no drift above {LIM["course"]} deg (a constant offset cannot be seen here)',I)
    elif vehicle: add('INFO','heading against direction of travel','not enough straight driving above 3 m/s')
    lv=[x['level'] for x in F]; R['verdict']='FAIL' if 'FAIL' in lv else 'CHECK' if 'CHECK' in lv else 'PASS'; R['findings']=F
    sus=sorted((a,b) for x in F if x['level'] in('CHECK','FAIL') and x['check'] in('forward vs reverse position','position weak while scanning','forward vs reverse heading','heading against direction of travel') for a,b in x['raw']); mg=[]
    for a,b in sus:
        if not hit(a,b): continue
        if mg and a<=mg[-1][1]+5: mg[-1][1]=max(b,mg[-1][1])
        else: mg.append([a,b])
    R['suspect']=mg; json.dump(R,open(os.path.join(out,'health.json'),'w'),indent=1)
    k=slice(0,len(s),max(1,round(1/dt))); np.savez(os.path.join(out,'line.npz'),s=s[k],E=E[k],N=N[k],h=d['h'][k],v=v[k],head=h[k],cls=cl[k],sp=sp[k],su=su[k],sy=sy[k],course=c[k],inn=inn[k],conv=p.conv)
    with open(os.path.join(out,'seconds.csv'),'w',newline='') as fo:
        w=csv.writer(fo); w.writerow(['utc','E','N','H_ell','speed_mps','satellites','fixed','sep_plan_m','sep_height_m','sep_heading_deg','class','scanning'])
        for i in range(*k.indices(len(s))): w.writerow([hms(s[i]+.05),round(E[i],3),round(N[i],3),d['h'][i],round(v[i],2),int(d['ns'][i]),int(fx[i]),round(sp[i],3),round(su[i],3),round(sy[i],3),names[cl[i]],int(inn[i])])
    from .draw import timeline; timeline(R,out); return R
def show(R):
    print(f"{os.path.basename(R['file'])}  {R['date_utc']} UTC {R['start']}-{R['end']}   VERDICT: {R['verdict']}")
    if R['project_uses'] and R['project_uses']!=os.path.basename(R['file']): print('  note: the CoPre project file names another PosT:',R['project_uses'])
    for f in R['findings']:
        print(f"  [{f['level']:5}] {f['check']}: {f['text']}")
        if f['intervals']: print('          '+', '.join('-'.join(x) for x in f['intervals'][:14])+(' ...' if len(f['intervals'])>14 else ''))

"""Shared parts: project folder, PosT read/write, scanner files, geoid, geometry. Source data are opened read-only."""
import os,glob,json,struct,numpy as np
from datetime import datetime,timezone
from pyproj import Transformer,Proj
HERE=os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
def copre_dir():
    """folder of the CoPre 2 programs: environment variable COPRE_DIR, or where Windows says CoPre is installed, or Program Files"""
    c=[os.environ.get('COPRE_DIR','')]
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,r'SOFTWARE\CHCNAV\CoPre2',0,winreg.KEY_READ|winreg.KEY_WOW64_64KEY) as k: d=winreg.QueryValueEx(k,'Path')[0]; c+=[os.path.join(d,'Release'),d]
    except OSError: pass
    c.append(os.path.join(os.environ.get('ProgramFiles',''),'CHCNAV','CoPre2','Release'))
    for d in c:
        if d and os.path.exists(os.path.join(d,'LTLaser.dll')): return d
    raise SystemExit('LTLaser.dll of CoPre 2 was not found. Set COPRE_DIR to the folder that holds CoPre.exe, for example:\n  $env:COPRE_DIR="<CoPre folder>\\Release"\nor use a LAS from CoPre (--las).')
GEOID_DIR=os.environ.get('GEOID_DIR',os.path.join(os.environ.get('PUBLIC',r'C:\Users\Public'),'Documents','CoPre','CoordDataBase','Geoid'))
COLS=['t','lat','lon','h','roll','pitch','heading','sde','sdn','sdh','ns','amb','q','pdop','sepe','sepn','seph','vx','vy','vz']
hms=lambda s:'%02d:%02d:%02d'%(int(s)//3600,int(s)%3600//60,int(s)%60)
def sod(x):
    v=0.
    for k in str(x).split(':'): v=v*60+float(k)
    return v
class PosT:
    """CoPre .PosT text file. rec = memory map (n, record bytes); times are UTC seconds since 1970; day0 = midnight before the first record"""
    def __init__(s,path):
        s.path=path; h=open(path,'rb').read(20000); i=h.index(b'UTCTime'); i=h.index(b'\n',h.index(b'\n',i)+1)+1; s.L=h.index(b'\n',i)+1-i; s.head=i; s.header=h[:i].decode('latin1')
        size=os.path.getsize(path); s.n=(size-i)//s.L; s.tail=(size-i)%s.L; s.rec=np.memmap(path,np.uint8,'r',i,(s.n,s.L))
        if not (s.rec[:,-1]==10).all(): raise ValueError('records do not all have the same length: '+path)
        s.times=s._times(); s.day0=np.floor(s.times[0]/86400)*86400; s.date=datetime.fromtimestamp(s.day0,timezone.utc).strftime('%Y-%m-%d')
        s.lon0=float(bytes(s.rec[s.n//2]).split()[2]); s.lat0=float(bytes(s.rec[s.n//2]).split()[1]); s.epsg=(32600 if s.lat0>=0 else 32700)+int((s.lon0+180)//6)+1; s.fwd=Transformer.from_crs(4326,s.epsg,always_xy=True); s.proj=Proj(s.epsg)
        s.conv=float(np.radians(s.proj.get_factors(s.lon0,s.lat0).meridian_convergence))
    def _times(s):
        w=bytes(s.rec[0]).index(b'.')+5; c=np.array(s.rec[:,:w]); dot=w-5; v=np.zeros(s.n); 
        for k in range(w):
            if k==dot: continue
            d=c[:,k].astype(np.int64)-48; d[c[:,k]==32]=0; v=v*10+d
        return v/1e4
    def table(s,rows):
        """rows (slice or index) -> dict of columns. amb: 1 fixed, 0 other"""
        b=np.array(s.rec[rows]); r=[x.split() for x in b.tobytes().split(b'\n')[:-1]]; o={}
        for k,c in enumerate(COLS): o[c]=np.array([x[k]==b'Fixed' for x in r],float) if c=='amb' else np.array([x[k] for x in r],float)
        o['s']=o['t']-s.day0; return o
    def poses(s,a,b,step=1):
        """seconds of day a..b -> array s,E,N,h(ellipsoid),roll,pitch,heading(unwrapped) deg"""
        i,j=np.searchsorted(s.times,[a+s.day0,b+s.day0]); d=s.table(slice(i,j,step)); e,n=s.fwd.transform(d['lon'],d['lat']); at=np.degrees(np.unwrap(np.radians(np.c_[d['roll'],d['pitch'],d['heading']]),axis=0)); return np.c_[d['s'],e,n,d['h'],at]
    def close(s):
        """release the file (Windows cannot move a mapped file)"""
        s.rec._mmap.close(); s.rec=None
    def interval(s): return float(np.median(np.diff(s.times[:4000])))
class Project:
    def __init__(s,folder,post=None):
        s.dir=os.path.abspath(folder); s.post_dir=os.path.join(s.dir,'GPS','Post'); s.prj=next(iter(glob.glob(os.path.join(glob.escape(s.dir),'*.prj'))),None); s.named=None; s.device=''
        if s.prj:
            import re; t=open(s.prj,encoding='utf-8',errors='replace').read(); m=re.search(r'deviceName="([^"]*)"',t); s.device=m.group(1) if m else ''; m=re.search(r'<PosFile [^>]*?\sname="([^"]+\.PosT)"',t); s.named=m.group(1) if m else None; m=re.search(r'<PosFile [^>]*?lastModifyTime="([^"]+)"',t); s.named_mtime=m.group(1) if m else None
        if post: s.post=os.path.abspath(post)
        elif s.named and os.path.exists(os.path.join(s.post_dir,s.named)): s.post=os.path.join(s.post_dir,s.named)
        else:
            f=glob.glob(os.path.join(glob.escape(s.post_dir),'*.PosT')); s.post=max(f,key=os.path.getmtime) if f else None
        if not s.post: raise SystemExit('No PosT found in '+s.post_dir)
    def ltp(s): return sorted(glob.glob(os.path.join(glob.escape(s.dir),'SCAN','*','*.ltp')))
    def folders(s): return sorted({os.path.dirname(f) for f in s.ltp()})
    def heads(s): return len(s.folders())
    def ep(s): return next(iter(glob.glob(os.path.join(glob.escape(s.dir),'SCAN','*','*.EP'))),None)
    def engine(s,ext):
        for d in('R_RTK_TCI','R_RTK_LCI'):
            f=glob.glob(os.path.join(glob.escape(s.post_dir),d,'*.'+ext))
            if f: return max(f,key=os.path.getmtime)
        return None
def separation(f,day0):
    """forward minus reverse from the POS engine (.dts_sep/.dtf_sep): s,E,N,U m, yaw,pitch,roll deg"""
    gps=86400*3657; r=[]
    for l in open(f,errors='replace'):
        v=l.split()
        if len(v)>=11 and v[0].isdigit(): r.append((float(v[0])*604800+float(v[1])+gps-18-day0,*map(float,v[2:5]),*(float(x)/60 for x in v[8:11])))
    return np.array(r)
class Geoid:
    """Trimble GGF grid, bilinear"""
    def __init__(s,name):
        f=name if os.path.isfile(name) else os.path.join(GEOID_DIR,name if name.lower().endswith('.ggf') else name+'.GGF')
        if not os.path.exists(f): raise SystemExit('Geoid file not found: '+f+'\nUse --geoid with a name from that folder, or --geoid none for ellipsoid heights.')
        b=open(f,'rb').read(); s.name=name; best=None
        for i in range(0,120):
            v=struct.unpack_from('<6d2i',b,i)
            if -90<=v[0]<v[1]<=90 and -180<=v[2]<v[3]<=360 and 0<v[4]<5 and 0<v[5]<5 and 1<v[6]<100000 and 1<v[7]<100000 and abs((v[1]-v[0])/v[4]+1-v[6])<1.5 and abs((v[3]-v[2])/v[5]+1-v[7])<1.5: best=v; break
        if best is None: raise SystemExit('The geoid file %s is not understood. Use another geoid, or --geoid none.'%f)
        s.la,s.lo,s.dy,s.dx=best[0],best[2],best[4],best[5]; r,c=best[6],best[7]; q=i+98; way=b[q-4]  # after the header: 1 = rows from south to north, 2 = from north to south
        if b[q-5]!=8 or way not in(1,2) or b[q-3]!=1 or len(b)<q+4*r*c: raise SystemExit('The geoid file %s is of a kind this tool cannot read. Use another geoid, or --geoid none.'%f)
        s.g=np.frombuffer(b,'<f4',r*c,q).reshape(r,c); s.g=s.g[::-1] if way==2 else s.g
        if best[3]-best[2]+s.dx>=360-1e-6 and best[3]-best[2]<360-1e-6: s.g=np.c_[s.g,s.g[:,:1]]
    def __call__(s,lat,lon):
        y=(lat-s.la)/s.dy;x=((lon-s.lo)%360)/s.dx;i,j=int(y),int(x);u,v=y-i,x-j; w=s.g[i:i+2,j:j+2]
        if y<0 or w.shape!=(2,2) or abs(w).max()>200: raise SystemExit('The job lies outside the geoid file. Use --geoid none (ellipsoid heights) or the geoid of that country.')
        return float((s.g[i:i+2,j:j+2]*np.outer([1-u,u],[1-v,v])).sum())
def rot(r,p,h):
    cr,sr,cp,sp,ch,sh=np.cos(r),np.sin(r),np.cos(p),np.sin(p),np.cos(h),np.sin(h)
    return np.stack([ch*cr+sh*sp*sr,sh*cp,ch*sr-sh*sp*cr,-sh*cr+ch*sp*sr,ch*cp,-sh*sr-ch*sp*cr,-cp*sr,sp,cp*cr],-1).reshape(-1,3,3)
def geoid(name): return None if name=='none' else Geoid(name)
def ep_fields(f):
    """numbers in a CoPre .EP file (protobuf): {'1.10.4': value}"""
    def walk(b,pre=''):
        i=0; o={}
        def var():
            nonlocal i; r=n=0
            while True:
                c=b[i]; i+=1; r|=(c&127)<<n; n+=7
                if c<128: return r
        while i<len(b):
            t=var(); k,w=pre+str(t>>3),t&7
            if t>>3==0: raise ValueError
            if w==0: o[k]=var()
            elif w==1: o[k]=struct.unpack('<d',b[i:i+8])[0]; i+=8
            elif w==5: o[k]=struct.unpack('<f',b[i:i+4])[0]; i+=4
            elif w==2:
                n=var(); q=b[i:i+n]
                if len(q)<n: raise ValueError
                i+=n
                try: o.update(walk(q,k+'.'))
                except (ValueError,IndexError,struct.error): pass
            else: raise ValueError
        return o
    return walk(open(f,'rb').read())
def ep_calibration(f):
    """rotation and lever arm from the angles in the .EP file."""
    d=ep_fields(f); mount,turn,ex,ey,ez,x,y,z=[float(d.get('1.10.%d'%k,0)) for k in(1,3,4,5,6,7,8,9)]
    if abs(mount)>180 or abs(turn)>180 or max(map(abs,(ex,ey,ez)))>5 or max(map(abs,(x,y,z)))>3 or '1.10.1' not in d: raise ValueError('numbers in the .EP file are not understood')
    c=lambda a:(np.cos(np.radians(a)),np.sin(np.radians(a))); rx=lambda a:np.array([[1,0,0],[0,c(a)[0],-c(a)[1]],[0,c(a)[1],c(a)[0]]]); (cy,sy),(cz,sz),(ct,st)=c(-ey),c(-ez),c(-turn)
    return dict(M=np.array([[cz,-sz,0],[sz,cz,0],[0,0,1]])@np.array([[cy,0,sy],[0,1,0],[-sy,0,cy]])@rx(-ex)@np.array([[ct,-st,0],[st,ct,0],[0,0,1]])@rx(-mount),l=np.array([x,y,z]),file=f+' (angles read from the .EP, not checked for this scanner)')
def calibration(project,path=None):
    """one calibration, or for a job with several scanners one for each scanner folder in 'heads'"""
    if project.heads()<2: return calibration_of(project.ep(),path)
    if path: raise SystemExit('--calib is for one scanner; this job has %d'%project.heads())
    h=[calibration_of(next(iter(glob.glob(os.path.join(glob.escape(d),'*.EP'))),None)) for d in project.folders()]; return dict(h[0],heads=h)
def calibration_of(ep,path=None):
    """scanner -> vehicle rotation M and lever arm l: measured for this unit (command calibrate), or else read from the .EP file"""
    n=os.path.splitext(os.path.basename(ep or 'none'))[0]; f=path or os.path.join(HERE,'calib',n+'.json')
    if os.path.exists(f): c=json.load(open(f)); return dict(M=np.array(c['M']),l=np.array(c['l']),file=f)
    try: c=ep_calibration(ep)
    except Exception as e: raise SystemExit(f'No scanner calibration for {n} ({e}).\nUse --las with a LAS from CoPre, or make one: post_qc.py calibrate --project ... --las <short LAS exported by CoPre with the same PosT>')
    if not getattr(calibration_of,'told',0): calibration_of.told=1; print('NOTE: no measured calibration for this scanner. Angles are read from its .EP file; enough for a first look. For a final decision run "calibrate" or use --las.',flush=True)
    return c
def source(project,post,a,g):
    """where the points come from: LAS files made by CoPre (any scanner), or the raw .ltp files"""
    if getattr(a,'las',None): from .lasfile import LasScan; return LasScan(a.las,post,g)
    return Scan(project,post,calibration(project,a.calib),g)
class Scan:
    def __init__(s,project,post,cal,geoid):
        from . import ltlaser
        s.head={d:i for i,d in enumerate(project.folders())}; s.sdk=ltlaser; s.post=post; s.cal=cal; s.und=geoid(post.lat0,post.lon0) if geoid else 0.; s.geoid=geoid; s.files=[(f,*ltlaser.time_range(f)[1:]) for f in project.ltp()]
        s.files=[(f,a-post.day0 if a>1e8 else a,b-post.day0 if b>1e8 else b) for f,a,b in s.files]; s.abs=bool(s.files) and ltlaser.time_range(s.files[0][0])[1]>1e8
    def covered(s,t): return any(a<=t<=b for _,a,b in s.files)
    def raw(s,a,b):
        d=s.post.day0 if s.abs else 0; q=[]
        for f,x,y in s.files:
            if y>a and x<b: r=s.sdk.read(f,[(max(a,x-1)+d,min(b,y+1)+d)],cpu=.4).copy(); r['pad']=s.head[os.path.dirname(f)]; q.append(r)
        q=np.concatenate(q) if q else np.zeros(0,s.sdk.PT)
        if s.abs: q['t']-=d
        return q
    def place(s,q,T):
        """raw points + poses -> E,N,H and the scanner position for each"""
        G=np.array([[np.cos(s.post.conv),-np.sin(s.post.conv),0],[np.sin(s.post.conv),np.cos(s.post.conv),0],[0,0,1]]); c=np.stack([np.interp(q['t'],T[:,0],T[:,k]) for k in(1,2,3)],1); a=[np.radians(np.interp(q['t'],T[:,0],T[:,k])) for k in(4,5,6)]
        lo,la=s.post.fwd.transform(*c[len(c)//2,:2],direction='INVERSE'); c[:,2]-=s.geoid(la,lo) if s.geoid else 0.
        v=np.c_[q['x'],q['y'],q['z']].astype(float); w=v@s.cal['M'].T+s.cal['l']
        for i,h in enumerate(s.cal.get('heads',())):
            k=q['pad']==i; w[k]=v[k]@h['M'].T+h['l']
        return np.einsum('nij,nj->ni',rot(*a),w)@G.T+c,c

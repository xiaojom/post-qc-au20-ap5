"""ctypes wrapper for CHCNAV LTLaser SDK (DLL installed with CoPre 2; same hash as LTLaser v2.2.1 in the SDK zip)."""
import os,ctypes as C,numpy as np
from .core import copre_dir
D=C.WinDLL(os.path.join(copre_dir(),'LTLaser.dll'),winmode=0x1100); crt=C.CDLL('ucrtbase'); crt.malloc.restype=C.c_void_p; crt.malloc.argtypes=[C.c_size_t]
ST='V?$basic_string@DU?$char_traits@D@std@@V?$allocator@D@2@@std@@'
def fn(n,res,*a): f=getattr(D,n); f.restype=res; f.argtypes=list(a); return f
P=C.c_void_p
_ctor=fn('??0LTLaserAPI@@QEAA@XZ',P,P); _dtor=fn('??1LTLaserAPI@@QEAA@XZ',None,P); _open=fn(f'?open@LTLaserAPI@@QEAA_N{ST}H@Z',C.c_bool,P,P,C.c_int)
_rng=fn(f'?getFileTimeRange@LTLaserAPI@@SA_N{ST}AEAN1H@Z',C.c_bool,P,P,P,C.c_int); _mta=fn(f'?isMultiperiodValid@LTLaserAPI@@SA_N{ST}@Z',C.c_bool,P)
_win=fn('?addTimeWindows@LTLaserAPI@@QEAAXNN@Z',None,P,C.c_double,C.c_double); _mp=fn('?setMultiperiodState@LTLaserAPI@@QEAAX_N@Z',None,P,C.c_bool); _mode=fn('?setMultiperiodMode@LTLaserAPI@@QEAAXH@Z',None,P,C.c_int)
_nf=fn('?setNoiseFilterState@LTLaserAPI@@QEAAX_NH@Z',None,P,C.c_bool,C.c_int); _cpu=fn('?setCPURatio@LTLaserAPI@@QEAAXM@Z',None,P,C.c_float); _dis=fn('?setDisFilter@LTLaserAPI@@QEAA_NMM@Z',C.c_bool,P,C.c_float,C.c_float)
_get=fn('?getPoints@LTLaserAPI@@QEAAHAEAV?$vector@ULTLaserPoint@@V?$allocator@ULTLaserPoint@@@std@@@std@@H@Z',C.c_int,P,P,C.c_int); _close=fn('?close@LTLaserAPI@@QEAAXXZ',None,P); _env=fn('?setAltitudeAndTemperature@LTLaserAPI@@QEAAXNNN@Z',None,P,C.c_double,C.c_double,C.c_double)
PT=np.dtype([('t','<f8'),('x','<f4'),('y','<f4'),('z','<f4'),('dis','<f4'),('deg','<f4'),('fov','<f4'),('i','<u2'),('rn','u1'),('nr','u1'),('pad','<u4')])
def string(s):
    b=s.encode('mbcs'); m=crt.malloc(len(b)+1); C.memmove(m,b+b'\0',len(b)+1); return C.create_string_buffer(np.array([m,0,len(b),len(b)],'<u8').tobytes(),32)   # callee frees the heap part
def time_range(f): a,b=C.c_double(),C.c_double(); return _rng(string(f),C.byref(a),C.byref(b),0),a.value,b.value
def read(f,windows=(),mta=None,noise=None,cpu=.3,env=None,chunk=1000000,mode=0):
    v=mta if mta is not None else _mta(string(f)); o=C.create_string_buffer(64); _ctor(o)
    if not _open(o,string(f),0): raise IOError(f)
    if env: _env(o,*env)
    for a,b in windows: _win(o,a,b)
    _mp(o,bool(v)); _mode(o,mode); _nf(o,noise is not None,noise or 0); _cpu(o,cpu); vec=(C.c_uint64*4)(); out=[]
    while True:
        n=_get(o,vec,chunk); k=(vec[1]-vec[0])//40
        if k and n: out.append(np.frombuffer(C.string_at(vec[0],k*40),PT))
        if n<=0: break
    _close(o); _dtor(o); return np.concatenate(out) if out else np.zeros(0,PT)

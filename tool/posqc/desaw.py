"""Remove small height steps that repeat at every whole second (INS drifts between the 1 Hz GNSS updates, then is reset).
Model: height error inside a second = J*tau^2, zero just after the update; J = step measured at the next whole second."""
import numpy as np
def steps(t,h):
    """t seconds, h height at full rate -> first second, J per second"""
    s0=int(np.floor(t[0])); n=int(np.floor(t[-1]))-s0+1; J=np.zeros(n); b=np.searchsorted(t,np.arange(s0,s0+n+1)-.0025)
    for i in range(n-1):
        u=slice(max(b[i],b[i+1]-12),b[i+1]); v=slice(b[i+1],min(b[i+1]+12,len(t)))
        if u.stop-u.start<8 or v.stop-v.start<8 or t[v.stop-1]-t[u.start]>.2: continue
        J[i]=np.polyval(np.polyfit(t[v]-(s0+i+1),h[v],1),0)-np.polyval(np.polyfit(t[u]-(s0+i+1),h[u],1),0)
    return s0,J
def correction(t,s0,J):
    i=np.clip(np.floor(t+.0025).astype(int)-s0,0,len(J)-1); tau=np.clip(t-(i+s0),0,1); return J[i]*tau**2

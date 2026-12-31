"""Points from LAS files that CoPre made with the PosT under test. For scanners whose raw data this tool cannot read, or without calibration."""
import os, struct, numpy as np
from .core import hms

class LasScan:
    """same use as core.Scan. The LAS must keep GPS time (point format 1, 3 or 6 to 8)"""
    def __init__(s, files, post, geoid):
        s.post = post; s.geoid = geoid; s.L = []; s.files = []
        for f in files:
            h = open(f, 'rb').read(375)
            if h[:4] != b'LASF': raise SystemExit('Not a LAS file (LAZ must be unpacked first): ' + f)
            fmt = h[104] & 63; to = {1: 20, 3: 20, 4: 20, 5: 20, 6: 22, 7: 22, 8: 22}.get(fmt)
            if h[104] & 128 or to is None: raise SystemExit('LAS without time stamps, or packed: ' + f)
            off, = struct.unpack('<I', h[96:100]); L, = struct.unpack('<H', h[105:107]); n = struct.unpack('<I', h[107:111])[0]
            if n == 0 and h[25] >= 4: n, = struct.unpack('<Q', h[247:255])
            sc = np.array(struct.unpack('<6d', h[131:179])); m = np.memmap(f, np.uint8, 'r', off, (n, L)); B = 20000
            # rough index: one time per block; CoPre writes the runs one after the other, in time order inside a run
            t = np.frombuffer(np.array(m[::B, to:to + 8]).tobytes(), '<f8')
            if t.max() < 1e8: raise SystemExit('LAS time is not seconds since 1970 (CoPre setting "GPS-1970"): ' + f)
            t = t - post.day0 - 18; s.L.append(dict(m=m, t=t, B=B, to=to, sc=sc, n=n))
            cut = np.where(abs(np.diff(t)) > 2)[0]; a = np.r_[0, cut + 1]; b = np.r_[cut, len(t) - 1]
            s.files += [(f, float(t[i]), float(t[j])) for i, j in zip(a, b)]
        ok = [x for x in s.files if x[2] > post.times[0] - post.day0 - 5 and x[1] < post.times[-1] - post.day0 + 5]
        if not ok: raise SystemExit('The times in the LAS do not belong to this PosT (LAS %s-%s UTC)' % (hms(s.files[0][1]), hms(s.files[-1][2])))
    def covered(s, t): return any(a <= t <= b for _, a, b in s.files)
    def raw(s, a, b):
        out = []
        for q in s.L:
            lo = np.minimum(q['t'], np.r_[q['t'][1:], q['t'][-1]]); hi = np.maximum(q['t'], np.r_[q['t'][1:], q['t'][-1]]); near = (hi >= a - .3) & (lo <= b + .3) & (hi - lo < 30)
            for i in np.where(near)[0]:
                w = np.array(q['m'][i * q['B']:min((i + 1) * q['B'], q['n'])]); t = np.frombuffer(w[:, q['to']:q['to'] + 8].tobytes(), '<f8') - s.post.day0 - 18; k = (t >= a) & (t < b)
                if not k.any(): continue
                w, t = w[k], t[k]; o = np.zeros(len(t), [('t', 'f8'), ('p', 'f8', 3), ('i', 'u2'), ('dis', 'f4')]); o['t'] = t
                o['p'] = np.frombuffer(w[:, :12].tobytes(), '<i4').reshape(-1, 3) * q['sc'][:3] + q['sc'][3:]; o['i'] = np.frombuffer(w[:, 12:14].tobytes(), '<u2'); out.append(o)
        if not out: return np.zeros(0, [('t', 'f8'), ('p', 'f8', 3), ('i', 'u2'), ('dis', 'f4')])
        o = np.concatenate(out); T = s.post.poses(a - .5, b + .5); o['dis'] = np.linalg.norm(o['p'] - s._car(o['t'], T), axis=1); return o
    def _car(s, t, T):
        c = np.stack([np.interp(t, T[:, 0], T[:, k]) for k in (1, 2, 3)], 1); lo, la = s.post.fwd.transform(*c[len(c) // 2, :2], direction='INVERSE'); c[:, 2] -= s.geoid(la, lo) if s.geoid else 0.; return c
    def place(s, q, T): return q['p'].copy(), s._car(q['t'], T)

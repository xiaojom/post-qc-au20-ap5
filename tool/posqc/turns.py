"""Stage 2c: the same walls before and after a turn, seconds apart. A position error fixed to the car (antenna lever arm, mount) turns with
the car and shows here; it is invisible in the forward/reverse plot. A slow drift of the trajectory does not show here."""
import os, sys, json, csv, subprocess, numpy as np
from scipy.spatial import cKDTree
from .core import *
LEN = 24.; LIM = (3., 5.)   # s per turn; cm: CHECK, FAIL
def find(p, scan, maxn, windows=None):
    a, b = scan.files[0][1], max(x[2] for x in scan.files); T = p.poses(max(a, p.times[0] - p.day0), min(b, p.times[-1] - p.day0), max(1, round(1 / p.interval()))); s = T[:, 0]; h = np.unwrap(T[:, 6], period=360); w = int(LEN)
    if windows: return [dict(id=i + 1, a=x, b=y, turn=float(np.ptp(h[(s >= x) & (s <= y)])) if ((s >= x) & (s <= y)).any() else 0.) for i, (x, y) in enumerate(windows)]
    D = np.zeros(len(s)); L = np.hypot(*np.diff(T[:, 1:3], axis=0).T); cum = np.r_[0, np.cumsum(L)]
    for i in range(len(s) - w):
        if scan.covered(s[i]) and scan.covered(s[i + w]) and s[i + w] - s[i] < LEN + 2 and cum[i + w] - cum[i] > 8: D[i] = np.ptp(h[i:i + w])
    o = []
    for i in np.argsort(-D, kind='stable'):
        if D[i] < 50: break
        if all(abs(i - k) > w for k in o): o.append(int(i))
    if len(o) > maxn: o = sorted(o); o = [o[k] for k in sorted(set(np.linspace(0, len(o) - 1, maxn).round().astype(int)))]
    return [dict(id=n + 1, a=float(s[i]), b=float(s[i] + LEN), turn=float(D[i])) for n, i in enumerate(sorted(o))]
def walls(x, seed, n=2500, r=.25):
    """centres and normals of small upright flat pieces"""
    c = np.arange(len(x))
    if len(c) < 50: return np.zeros((0, 3)), np.zeros((0, 3)), None
    T = cKDTree(x, balanced_tree=False, compact_nodes=False); i = np.random.default_rng(seed).choice(c, min(n, len(c)), False); C = []; N = []
    for nb in T.query_ball_point(x[i], r):
        if len(nb) < 12: continue
        y = x[nb[:300]]; m = y.mean(0); w, v = np.linalg.eigh(np.cov((y - m).T))
        if w[0] < .015 ** 2 and w[1] > .05 ** 2 and abs(v[2, 0]) < .2: C.append(m); N.append(v[:, 0])
    return np.array(C).reshape(-1, 3), np.array(N).reshape(-1, 3), T
def lsq(M, e):
    q = np.ones(len(e), bool)
    for _ in range(12): v = np.linalg.lstsq(M[q], e[q], rcond=None)[0]; r = e - M @ v; q = abs(r) < max(.02, 3 * 1.48 * np.median(abs(r[q])))
    return v, r, q
def measure(p, scan, S, shift=(0., 0.)):
    """error of the points in the car's frame (forward, right), m, from one turn"""
    W = p.poses(S['a'] - 2, S['b'] + 2); H = np.unwrap(W[:, 6], period=360); O = np.r_[W[len(W) // 2, 1:3], 0]; B = []
    def parts():   # read 6 s at a time, use it second by second
        for t0 in np.arange(S['a'], S['b'] - .01, 6.):
            q = scan.raw(t0, min(t0 + 6, S['b'])); q = q[(q['dis'] > 2.5) & (q['dis'] < 45)]
            for t in np.arange(t0, min(t0 + 6, S['b']) - .01, 1.): yield t + .5, q[(q['t'] >= t) & (q['t'] < t + 1)]
    for t, q in parts():
        if len(q) < 500: continue
        q = q[::max(1, len(q) // 300000)]; x = scan.place(q, p.poses(t - 1, t + 1))[0] - O; h = np.interp(t, W[:, 0], H); g = np.radians(h); R = np.array([[np.sin(g), np.cos(g)], [np.cos(g), -np.sin(g)]])
        x = x[x[:, 2] > np.percentile(x[::20, 2], 15) + .5]; u = np.floor(x / .03).astype(np.int64) + 20000; x = x[np.unique((u[:, 0] * 80021 + u[:, 1]) * 80021 + u[:, 2], return_index=True)[1]]   # above the ground, one point per 3 cm
        x[:, :2] += np.array(shift) @ R; c, n, T = walls(x, int(t))
        if len(c) > 5: B.append((t, h, R, x, c, n, T, np.array([np.interp(t, W[:, 0], W[:, k]) for k in (1, 2)]) - O[:2]))
    v = np.zeros(2); none = dict(grade='NOT MEASURED', walls=0, reason='no walls seen both before and after the turn')
    for lim in (.6, .35, .2, .15):
        E = []; M = []; G = []; K = []
        for a in B:
            for b in B:
                if a is b or abs(a[1] - b[1]) < 25: continue
                c = a[4].copy(); c[:, :2] += v @ (b[2] - a[2]); d, m = b[6].query(c, k=8, distance_upper_bound=lim); g = np.isfinite(d[:, -1])
                if g.sum() < 5: continue
                y = b[3][m[g]]; n = a[5][g]; my = y.mean(1); f = np.sqrt((np.einsum('nij,nj->ni', y - my[:, None], n) ** 2).mean(1)) < .02
                if f.sum() < 5: continue
                n = n[f][:, :2]; E.append(((my - a[4][g]) * a[5][g]).sum(1)[f]); M.append(n @ (b[2] - a[2]).T); u = a[7] - b[7]; G.append(n @ np.array([u[1], -u[0]])); K.append(np.full(len(n), int(a[0]) // 3))
        if not E: return none
        e = np.concatenate(E); A = np.concatenate(M); g = np.concatenate(G); k = np.concatenate(K); v, r, q = lsq(A, e)
    if len(e) < 60 or len(E) < 3: return dict(none, walls=len(e), reason='too few common walls')
    rng = np.random.default_rng(1); u = np.unique(k); Z = [np.where(k == c)[0] for c in u]; bs = []
    for _ in range(60): z = np.concatenate([Z[i] for i in rng.integers(0, len(u), len(u))]); bs.append(lsq(A[z], e[z])[0])
    sd = np.subtract(*np.percentile(bs, [84, 16], 0)) / 2; left = float(np.median(abs(r[q]))); hv, hr, hq = lsq(g[:, None], e)   # the other explanation: heading error only
    o = dict(walls=len(e), forward_cm=round(100 * v[0], 1), right_cm=round(100 * v[1], 1), size_cm=round(100 * float(np.hypot(*v)), 1), unsure_cm=round(100 * float(sd.max()), 1), left_cm=round(100 * left, 1), raw_cm=round(100 * float(np.median(abs(e))), 1), used=round(float(q.mean()), 2), heading_only_deg=round(float(np.degrees(hv[0])), 3), heading_only_left_cm=round(100 * float(np.median(abs(hr[hq]))), 1))
    if len(u) < 3 or o['unsure_cm'] > 2 or o['left_cm'] > 1.5 or o['used'] < .6: return dict(o, grade='NOT MEASURED', reason='walls do not give a firm answer')
    return dict(o, grade='FAIL' if o['size_cm'] > LIM[1] else 'CHECK' if o['size_cm'] > LIM[0] else 'PASS', reason='')
def verdict(R):
    m = [r for r in R if r['grade'] != 'NOT MEASURED']
    if not m: return dict(grade='NOT MEASURED', turns=0, text='no turn with walls close enough. This is not a pass: use GCP/CP near walls, or opposite passes')
    v = np.median([[r['forward_cm'], r['right_cm']] for r in m], 0); s = float(np.hypot(*v)); sp = max(float(np.hypot(r['forward_cm'] - v[0], r['right_cm'] - v[1])) for r in m); g = 'FAIL' if s > LIM[1] else 'CHECK' if s > LIM[0] else 'PASS'
    odd = [r for r in m if r['grade'] == 'FAIL'] if g == 'PASS' else []; odd += [r for r in R if r['grade'] == 'NOT MEASURED' and r.get('size_cm', 0) > LIM[1]] if g == 'PASS' else []
    if g == 'PASS' and (odd or len(m) < 2): g = 'CHECK'
    if g == 'FAIL' and len(m) < 2: g = 'CHECK'
    t = 'points lie %.1f cm %s and %.1f cm to the %s of where they should be' % (abs(v[0]), 'ahead' if v[0] > 0 else 'behind', abs(v[1]), 'right' if v[1] > 0 else 'left')
    if s <= LIM[0]: t = 'no position error fixed to the car (%.1f cm)' % s + (', but the walls do not fit in the turns at ' + ', '.join(hms(r['a']) for r in sorted(odd, key=lambda r: r['a'])) + ' UTC: look at the trajectory there (health, overlap)' if odd else '')
    elif sp > max(5, .6 * s): t += '. The turns do not agree (up to %.1f cm apart): look at the trajectory in those turns first' % sp
    else: t += ', the same way in every turn: check the antenna lever arm and how the unit is mounted. Opposite passes show it twice (%.0f cm)' % (2 * s)
    hd = [r for r in R if r.get('size_cm', 0) > LIM[0] and abs(r['heading_only_deg']) > .05 and r['heading_only_left_cm'] <= r['left_cm'] + .15]
    if hd and g != 'PASS': t += '. A heading error alone also explains the turn at ' + ', '.join('%s (%.2f deg)' % (hms(r['a']), abs(r['heading_only_deg'])) for r in hd) + ' UTC'
    if len(m) < 2: t += '. Only one turn could be measured'
    return dict(grade=g, turns=len(m), forward_cm=round(float(v[0]), 1), right_cm=round(float(v[1]), 1), size_cm=round(s, 1), spread_cm=round(sp, 1), text=t)
def work(P, a, part):
    p = PosT(P.post); scan = source(P, p, a, geoid(a.geoid) if a.las else None); J = json.load(open(os.path.join(a.out, 'turns_plan.json')))
    for S in [s for s in J if s['id'] in part]:
        try: r = measure(p, scan, S, a.test_shift)
        except Exception as e: r = dict(grade='NOT MEASURED', walls=0, reason='error: ' + repr(e)[:150])
        print(json.dumps(dict(S, **r)), flush=True)
def main(P, a):
    if a.worker: return work(P, a, [int(x) for x in a.worker.split(',')])
    sec = lambda t: sum(float(x) * k for x, k in zip(t.split(':'), (3600, 60, 1))); p = PosT(P.post); scan = source(P, p, a, geoid(a.geoid) if a.las else None); os.makedirs(a.out, exist_ok=True)
    J = find(p, scan, a.max_turns, [tuple(map(sec, w.split('-'))) for w in a.window] if a.window else None)
    if not J: raise SystemExit('No turn of 50 deg or more while scanning. Not measured.')
    json.dump(J, open(os.path.join(a.out, 'turns_plan.json'), 'w'), indent=1); print(len(J), 'turns chosen', flush=True)
    base = [sys.executable, os.path.join(HERE, 'post_qc.py'), 'turns', '--project', P.dir, '--post', P.post, '--out', a.out, '--geoid', a.geoid, '--test-shift', *map(str, a.test_shift)] + (['--calib', a.calib] if a.calib else []) + (['--las', *a.las] if a.las else [])
    ch = [[s['id'] for s in J][i::max(1, (len(J) + 2) // 3)] for i in range(max(1, (len(J) + 2) // 3))]; run = []; res = {}
    while ch or run:
        while ch and len(run) < 4: run.append(subprocess.Popen(base + ['--worker', ','.join(map(str, ch.pop(0)))], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True))
        for l in run.pop(0).communicate()[0].splitlines():
            if l.startswith('{'): r = json.loads(l); res[r['id']] = r
    R = [res.get(s['id'], dict(s, grade='NOT MEASURED', walls=0, reason='worker stopped')) for s in J]; V = verdict(R); json.dump(dict(post=os.path.basename(P.post), verdict=V, turns=R), open(os.path.join(a.out, 'turns.json'), 'w'), indent=1)
    C = ['id', 'from_utc', 'to_utc', 'turn_deg', 'grade', 'walls', 'forward_cm', 'right_cm', 'size_cm', 'unsure_cm', 'left_cm', 'heading_only_deg', 'heading_only_left_cm', 'reason']
    with open(os.path.join(a.out, 'turns.csv'), 'w', newline='') as f:
        w = csv.writer(f); w.writerow(C); [w.writerow([r['id'], hms(r['a']), hms(r['b']), round(r['turn'])] + [r.get(c, '') for c in C[4:]]) for r in R]
    print('turn from     to       deg  walls  forward  right   +-   left  grade')
    for r in R: print('%3d  %s %s %4.0f %6d  %7s %6s %4s %5s  %s  %s' % (r['id'], hms(r['a']), hms(r['b']), r['turn'], r['walls'], *['%+.1f' % r[c] if c in r else '-' for c in ('forward_cm', 'right_cm')], *[r.get(c, '-') for c in ('unsure_cm', 'left_cm')], r['grade'], r['reason']))
    print('VERDICT %s (%d of %d turns measured): %s' % (V['grade'], V['turns'], len(R), V['text']))

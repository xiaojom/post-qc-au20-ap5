"""Compare two small point clouds of the same place: surface pieces with a direction (which side was seen), and a point-to-plane fit."""
import numpy as np
from scipy.spatial import cKDTree

def features(x, v, rng, high=26000, low=8000, only=None):
    """flat surface pieces of cloud x (seen from scanner positions v).
    only = mask: take pieces from these points. returns unit normals pointing to the scanner, and the index of the points used"""
    zg = np.percentile(x[:, 2], 20)
    hi = rng.permutation(np.where(x[:, 2] > zg + .5)[0])[:high]
    lo = rng.permutation(np.where(x[:, 2] <= zg + .5)[0])[:low]
    m = np.r_[hi, lo] if only is None else rng.permutation(np.where(only)[0])[:high]
    D = x if len(x) < 250000 else x[rng.permutation(len(x))[:250000]]
    d, i = cKDTree(D).query(x[m], 14, workers=4)
    c = D[i].astype(float); c -= c.mean(1, keepdims=True)
    w, U = np.linalg.eigh(np.einsum('nij,nik->njk', c, c) / 14)
    n = U[:, :, 0]
    ok = (np.sqrt(w[:, 0].clip(0)) < .02) & (np.sqrt(w[:, 1].clip(0)) > .03) & (d[:, -1] < .35)
    n = n * np.sign(np.einsum('ni,ni->n', n, v[m] - x[m]))[:, None]
    return n[ok], m[ok]

def fit(pa, na, pb, nb, L, start=(0., 0., 0.)):
    """move cloud a onto cloud b: turn about the car (L = point minus scanner) and shift. Only faces that look the same way are paired.
    returns dict: x = shift E,N,Z (m) and turn (rad); sd of each; n = number of pairs facing E, N, up; score = pairs closer than 8 cm"""
    x = np.r_[np.array(start, float), 0.]; T = cKDTree(pb); M = None
    for it in range(30):
        r = max(.6 * .78 ** it, .08); c, s = np.cos(x[3]), np.sin(x[3]); R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.]])
        A = pa + L @ (R - np.eye(3)).T + x[:3]; n1 = na @ R.T
        d, i = T.query(A, distance_upper_bound=max(r, .12), workers=4); k = np.isfinite(d); i = np.where(k, i, 0); n = nb[i]
        k &= np.einsum('ni,ni->n', n, n1) > .9; e = np.einsum('ni,ni->n', A - pb[i], n); k &= abs(e) < r
        if k.sum() < 100: return None
        wall = (abs(n[:, 2]) < .5) & k; flat = (abs(n[:, 2]) > .9) & k
        w = k.astype(float); w[flat] *= min(1., .5 * wall.sum() / max(flat.sum(), 1) + .02)
        J = np.c_[n, n[:, 1] * L[:, 0] - n[:, 0] * L[:, 1]][k]; W = w[k] / (1 + (e[k] / .02) ** 2)
        M = (J.T * W) @ J + 1e-6 * np.eye(4); dx = -np.linalg.solve(M, (J * W[:, None]).T @ e[k]); x += dx
        if it > 12 and abs(dx).max() < 1e-5: break
    sd = np.sqrt(np.diag(np.linalg.inv(M))) * 1.4826 * np.median(abs(e[k])) * 5
    return dict(x=x, sd=sd, walls=int(wall.sum()), flat=int(flat.sum()), n=[int((k & (abs(n[:, q]) > .8)).sum()) for q in range(3)],
                score=int((k & (abs(e) < .04)).sum()), at=pb[i[k]], normal=n[k])

def ground(x, v, reach=15.):
    """height of flat ground cells of 0.5 m near the car -> cell number, mean height"""
    e = x - v; x = x[(np.hypot(e[:, 0], e[:, 1]) < reach) & (e[:, 2] < -1.2)]
    k = (np.floor(x[:, 0] * 2) + 5000).astype(np.int64) * 20000 + (np.floor(x[:, 1] * 2) + 5000).astype(np.int64)
    u, i, n = np.unique(k, return_inverse=True, return_counts=True); m = np.bincount(i, x[:, 2]) / n
    sd = np.sqrt(np.maximum(np.bincount(i, (x[:, 2] - m[i]) ** 2) / n, 0)); o = (n > 5) & (sd < .02)
    return u[o], m[o]

def compare(x1, v1, x2, v2, rng, reach=15., starts=((0, 0, 0),)):
    """pass 2 against pass 1. Returned shift = pass 2 minus pass 1"""
    n1, m1 = features(x1, v1, rng); n2, m2 = features(x2, v2, rng); s = rng.permutation(len(m2))[:14000]
    F = [f for f in (fit(x2[m2][s], n2[s], x1[m1], n1, (x2[m2] - v2[m2])[s], q) for q in starts) if f] if min(len(m1), len(m2)) > 100 else []
    out = dict(E=None, N=None, Z=None, heading=None, height=None, other=False, fit=None)
    if F:
        F.sort(key=lambda f: -f['score']); f = F[0]; out['fit'] = f
        out['other'] = any(np.hypot(*(g['x'][:2] - f['x'][:2])) > .05 and g['score'] > .85 * f['score'] for g in F[1:])   # a second position fits as well
        for q, a in enumerate('ENZ'):
            if f['n'][q] >= 150 and f['sd'][q] < .03: out[a] = -float(f['x'][q])
        if np.degrees(f['sd'][3]) < .05: out['heading'] = float(np.degrees(f['x'][3]))
    (u, h1), (w, h2) = ground(x1, v1, reach), ground(x2, v2, reach); _, i, j = np.intersect1d(u, w, return_indices=True); out['cells'] = len(i)
    if len(i) > 40: out['height'] = float(np.median(h2[j] - h1[i]))
    return out

def above_ground(p, x, cell=5.):
    """height of points p above the lowest ground of cloud x in the 5 m cells around each point"""
    o = np.floor(x[:, :2].min(0) / cell) - 1; k = (np.floor(x[:, :2] / cell) - o).astype(int); W = k.max(0) + 2; f = k[:, 0] * W[1] + k[:, 1]
    r = np.lexsort((x[:, 2], f)); u, i, n = np.unique(f[r], return_index=True, return_counts=True); G = np.full(W, np.inf); G.flat[u] = x[r[i + (n * .02).astype(int)], 2]
    P = np.pad(G, 1, constant_values=np.inf); G = np.min([P[1 + a:1 + a + W[0], 1 + b:1 + b + W[1]] for a in (-1, 0, 1) for b in (-1, 0, 1)], 0)
    q = np.clip((np.floor(p[:, :2] / cell) - o).astype(int), 0, W - 1); g = G[q[:, 0], q[:, 1]]; return p[:, 2] - np.where(np.isfinite(g), g, np.nanmin(x[:, 2]))

def repeat(x1, v1, x2, v2, seed, runs=5, above=3., need=150):
    """compare() several times with other random surface pieces, and again with only the pieces higher than `above` m (over cars and people).
    returns dict: all / high = median [E, N, heading] of pass 2 minus pass 1 (m, m, deg) or None, *_dev = largest distance of a run from it (plan m, heading deg), runs = usable runs, height"""
    A, H = [], []; h1, h2 = above_ground(x1, x1) > above, above_ground(x2, x2) > above
    def run(rng, o1, o2):
        n1, m1 = features(x1, v1, rng, only=o1); n2, m2 = features(x2, v2, rng, only=o2)
        if min(len(m1), len(m2)) <= 100: return None
        s = rng.permutation(len(m2))[:14000]; f = fit(x2[m2][s], n2[s], x1[m1], n1, (x2[m2] - v2[m2])[s])
        if not f or f['walls'] < need or max(f['sd'][:2]) >= .03: return None
        return [-float(f['x'][0]), -float(f['x'][1]), float(np.degrees(f['x'][3])) if np.degrees(f['sd'][3]) < .05 else np.nan]
    for q in range(runs):
        for L, o in ((A, (None, None)), (H, (h1, h2))):
            r = run(np.random.default_rng([seed, q]), *o)
            if r: L.append(r)
    out = dict(runs=len(A), runs_high=len(H))
    for nm, L in (('all', A), ('high', H)):
        out[nm] = out[nm + '_dev'] = None
        if len(L) * 2 <= runs: continue
        L = np.array(L); m = np.median(L[:, :2], 0); h = L[np.isfinite(L[:, 2]), 2]; ok = len(h) * 2 > runs; hm = float(np.median(h)) if ok else None
        out[nm] = [float(m[0]), float(m[1]), hm]; out[nm + '_dev'] = [float(np.hypot(*(L[:, :2] - m).T).max()), float(abs(h - hm).max()) if ok else None]
    (u, h1), (w, h2) = ground(x1, v1), ground(x2, v2); _, i, j = np.intersect1d(u, w, return_indices=True); out['height'] = float(np.median(h2[j] - h1[i])) if len(i) > 40 else None
    return out

def repeat_axes(x1, v1, x2, v2, seed, reach=15., starts=((0, 0, 0),), runs=5, above=3., steady=.02, moved=(.015, .03)):
    """compare() for each axis: several runs with all surfaces and with only those higher than `above` m; X and Y apart.
    E, N, heading = middle value to use; repeat = largest distance of a run from it; movement per axis: no / SUSPECTED (high surfaces used) / filtered / not tested; fit = a run near the middle value, for the drawing"""
    h1, h2 = above_ground(x1, x1) > above, above_ground(x2, x2) > above
    def run(rng, o1, o2):
        n1, m1 = features(x1, v1, rng, only=o1); n2, m2 = features(x2, v2, rng, only=o2)
        if min(len(m1), len(m2)) <= 100: return None
        s = rng.permutation(len(m2))[:14000]; F = [f for f in (fit(x2[m2][s], n2[s], x1[m1], n1, (x2[m2] - v2[m2])[s], q) for q in starts) if f]
        if not F: return None
        F.sort(key=lambda f: -f['score']); f = F[0]; other = any(np.hypot(*(g['x'][:2] - f['x'][:2])) > .05 and g['score'] > .85 * f['score'] for g in F[1:])
        v = [-float(f['x'][a]) if f['n'][a] >= 150 and f['sd'][a] < .03 and not (other and a < 2) else np.nan for a in range(3)]
        return v + [float(np.degrees(f['x'][3])) if np.degrees(f['sd'][3]) < .05 else np.nan], f, other
    def middle(o1, o2):
        R = [r for r in (run(np.random.default_rng([seed, q]), o1, o2) for q in range(runs)) if r]; m = [None] * 4; d = [None] * 4
        if not R: return m, d, None, False
        V = np.array([r[0] for r in R])
        for a in range(4):
            q = V[np.isfinite(V[:, a]), a]
            if len(q) * 2 > runs: m[a] = float(np.median(q)); d[a] = float(abs(q - m[a]).max())
        X = np.array([r[1]['x'][:2] for r in R]); return m, d, R[int(np.hypot(*(X - np.median(X, 0)).T).argmin())][1], sum(r[2] for r in R) * 2 > runs
    A, H = middle(None, None), middle(h1, h2); diff = [None if None in (p, q) else abs(p - q) for p, q in zip(A[0], H[0])]
    far = lambda a, lim: diff[a] is not None and diff[a] > max(lim, A[1][a] + H[1][a]); sus = far(0, moved[0]) or far(1, moved[0]) or far(3, moved[1]); U = H if sus else A; val, dev = list(U[0]), list(U[1]); mv = []
    for a in (0, 1, 3):
        w = 'SUSPECTED' if sus else 'not tested' if A[0][a] is not None and H[0][a] is None else 'no'
        if not sus and A[0][a] is None and H[0][a] is not None: val[a], dev[a], w = H[0][a], H[1][a], 'filtered'
        mv.append(w if val[a] is not None or sus else None)
    val[2], dev[2] = A[0][2], A[1][2]; (u, g1), (w, g2) = ground(x1, v1, reach), ground(x2, v2, reach); _, i, j = np.intersect1d(u, w, return_indices=True)
    return dict(E=val[0], N=val[1], Z=val[2], heading=val[3], repeat=dev, movement=mv, steady=[None if val[a] is None else dev[a] <= steady for a in (0, 1)], diff=diff, all=A[0], high=H[0],
                fit=U[2] or A[2] or H[2], other=U[3], cells=len(i), height=float(np.median(g2[j] - g1[i])) if len(i) > 40 else None)

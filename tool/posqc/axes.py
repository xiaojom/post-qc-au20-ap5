"""Weak stretches (GNSS lost or bad) tested in X, Y and Z against passes made with good GNSS, with section drawings along each axis."""
import os, sys, csv, json, subprocess, numpy as np
from PIL import Image, ImageDraw
from . import match
from .core import *
from .overlap import cloud
from .draw import ft, INK, MUT, LG
BLUE, ORANGE = (30, 100, 190), (235, 120, 20)
LIMIT = dict(ok=3., fail=5.)   # cm
EXTRA = ('X_repeat', 'Y_repeat', 'heading_repeat', 'steady_X', 'steady_Y', 'movement_X', 'movement_Y', 'movement_heading', 'X_all_minus_high', 'Y_all_minus_high')
ROAD = ('tilt_across', 'tilt_along', 'road_left', 'road_right', 'road_back', 'road_ahead', 'road_width', 'road_length')

def windows(a, health):
    if a.window: return [tuple(sod(t) for t in w.split('-')) for w in a.window]
    w = []
    for f in health.get('findings', []):
        if f['check'] in ('position weak while scanning', 'forward vs reverse position'): w += [tuple(x) for x in f['raw'] if x[1] - x[0] >= 5]
    w.sort(); o = []
    for x, y in w:
        if o and x <= o[-1][1] + 5: o[-1][1] = max(y, o[-1][1])
        else: o.append([x, y])
    return o

def plan(p, scan, health, a):
    """list of tests: a time in a weak stretch and the times of the nearest passes with good GNSS"""
    s0, s1 = p.times[0] - p.day0, p.times[-1] - p.day0; T = p.poses(s0, s1, max(1, round(.5 / p.interval()))); s = T[:, 0]
    W = windows(a, health); weak = np.zeros(len(s), bool)
    for x, y in windows(argless(a), health) + list(W): weak |= (s >= x - 5) & (s <= y + 5)
    good = np.array([scan.covered(t - 5) and scan.covered(t + 5) for t in s]) & ~weak; J = []
    for x, y in W:
        last = None
        for t in np.arange(x + 1, y, a.step):
            i = abs(s - t).argmin()
            if not (scan.covered(t - 4) and scan.covered(t + 4)): continue
            if last is not None and np.hypot(*(T[i, 1:3] - T[last, 1:3])) < 4: continue    # parked: one test is enough
            last = i; d = np.hypot(*(T[:, 1:3] - T[i, 1:3]).T); q = np.where(good & (d < a.range) & (abs(T[:, 3] - T[i, 3]) < 4))[0]; ref = []
            while len(q) and len(ref) < a.refs:
                j = q[d[q].argmin()]; ref.append(float(s[j])); q = q[abs(s[q] - s[j]) > 60]
            J.append(dict(id=len(J) + 1, t=float(s[i]), window=hms(x) + '-' + hms(y), E=float(T[i, 1]), N=float(T[i, 2]), heading=float(T[i, 6]), refs=ref, apart=[float(np.hypot(*(T[abs(s - r).argmin(), 1:3] - T[i, 1:3]))) for r in ref]))
    return W, J

def argless(a):
    import copy; b = copy.copy(a); b.window = None; return b

def grade(v, sure=True):
    """sure = False (not steady, or movement suspected): CHECK at best"""
    return 'NOT MEASURED' if v is None else 'CHECK' if not sure and abs(v) <= LIMIT['ok'] else 'PASS' if abs(v) <= LIMIT['ok'] else 'CHECK' if abs(v) <= LIMIT['fail'] else 'FAIL'

def work(P, a, part):
    J = json.load(open(os.path.join(a.out, 'axes_plan.json'))); p = PosT(P.post); g = geoid(a.geoid); scan = source(P, p, a, g); os.makedirs(os.path.join(a.out, 'sections'), exist_ok=True)
    for S in [s for s in J if s['id'] in part]:
        O = np.array([S['E'], S['N'], 0.]); R = []
        try: x2, v2, _ = cloud(scan, [p], S['t'], O, a.range, 4.)
        except Exception as e: print(json.dumps(dict(id=S['id'], error=repr(e)[:150], res=[]))); continue
        for r, ap in zip(S['refs'], S['apart']):
            try:
                x1, v1, _ = cloud(scan, [p], r, O, a.range, 5.); m = match.repeat_axes(x1, v1, x2, v2, 1, max(15., ap + 10), ((0, 0, 0), (.25, 0, 0), (-.25, 0, 0), (0, .25, 0), (0, -.25, 0)), a.runs, a.above)
            except Exception as e: R.append(dict(ref=r, error=repr(e)[:150])); continue
            f = m['fit']; cm = lambda v: None if v is None else round(100 * v, 1); z = m['height'] if m['height'] is not None else m['Z']; o = dict(ref=r, apart=round(ap, 1), X=cm(m['E']), Y=cm(m['N']), Z=cm(z), heading=None if m['heading'] is None else round(m['heading'], 3), faces=f['n'] if f else [0, 0, 0], sd_cm=[round(100 * float(q), 1) for q in f['sd'][:3]] if f else None, ground_cells=m['cells'], second_solution=m['other'])
            rp, mv, df = m['repeat'], m['movement'], m['diff']; o.update(X_repeat=cm(rp[0]), Y_repeat=cm(rp[1]), heading_repeat=None if rp[3] is None else round(rp[3], 3), steady_X=m['steady'][0], steady_Y=m['steady'][1], movement_X=mv[0], movement_Y=mv[1], movement_heading=mv[2], X_all_minus_high=cm(df[0]), Y_all_minus_high=cm(df[1]))
            R.append(o)
            if f and sum(o[k] is not None for k in 'XYZ') >= 1:
                G = road(x1, v1, x2, v2, S, max(15., ap + 10)); o.update(tilt_across=G['tilt_across'], tilt_along=G['tilt_along'], road_width=round(G['width'], 1), road_length=round(G['length'], 1), **{'road_' + k: cm(G[k]) for k in ('left', 'right', 'back', 'ahead')}); n = 'place%02d_%s_vs_%s.png' % (S['id'], hms(S['t']).replace(':', ''), hms(r).replace(':', '')); draw(os.path.join(a.out, 'sections', n), S, o, x1, x2, f, G); o['picture'] = n
        print(json.dumps(dict(id=S['id'], res=R)), flush=True)

def plot(D, px, py, w, h, title, note, p1, p2, u, v, uc, vc, du, dv, ul, vl):
    """one panel with both passes; returns the functions metres -> pixels"""
    D.text((px, py - 52), title, font=ft(19, 1), fill=INK); D.text((px, py - 26), note, font=ft(16), fill=MUT); D.rectangle((px, py, px + w, py + h), outline=(150, 155, 165))
    X = lambda q: px + (q - uc + du / 2) / du * w; Y = lambda q: py + h - (q - vc + dv / 2) / dv * h; su = next(z for z in (.05, .1, .2, .5, 1, 2, 5, 10, 20) if du / z <= 13); sv = next(z for z in (.02, .05, .1, .2, .5, 1, 2, 5, 10, 20) if dv / z <= (13 if du == dv else 9))
    for q in np.arange(np.ceil((uc - du / 2) / su) * su, uc + du / 2, su): D.line((X(q), py, X(q), py + h), fill=LG)
    for q in np.arange(np.ceil((vc - dv / 2) / sv) * sv, vc + dv / 2, sv): D.line((px, Y(q), px + w, Y(q)), fill=LG)
    cnt = []
    for q, c in ((p1, BLUE), (p2, ORANGE)):
        q = q[(abs(q[:, u] - uc) < du / 2) & (abs(q[:, v] - vc) < dv / 2)]; q = q[np.random.default_rng(0).permutation(len(q))[:9000]]; cnt.append(len(q)); r = 1 if len(q) > 2500 else 2
        for A, B in zip(X(q[:, u]), Y(q[:, v])): D.rectangle((A - r, B - r, A + r, B + r), fill=c)
    D.text((px + 4, py + h + 4), f'{ul}, grid {su:g} m     {vl}, grid {sv:g} m', font=ft(15), fill=MUT)
    if min(cnt) < 20: D.text((px + 14, py + 12), 'only one pass has points in this cut', font=ft(16), fill=(190, 40, 40))
    return X, Y

def road(x1, v1, x2, v2, S, reach):
    """height of the weak pass minus the comparison pass on the common road surface, seen along the weak car's travel direction.
    r = metres to the right of the car, a = metres ahead of it; one row per 0.5 m ground cell"""
    (u, h1), (w, h2) = match.ground(x1, v1, reach), match.ground(x2, v2, reach); k, i, j = np.intersect1d(u, w, return_indices=True)
    e, n = (k // 20000 - 5000) / 2 + .25, (k % 20000 - 5000) / 2 + .25; hd = np.radians(S['heading']); r, a = e * np.cos(hd) - n * np.sin(hd), e * np.sin(hd) + n * np.cos(hd)
    q = np.c_[r, a, h1[i], h2[j] - h1[i]]; o = dict(cells=q, tilt_across=None, tilt_along=None, width=0., length=0., left=None, right=None, back=None, ahead=None)
    if len(q) < 40: return o
    A = np.c_[np.ones(len(q)), r, a]; W = np.ones(len(q))
    for _ in range(12): c = np.linalg.lstsq(A * W[:, None], q[:, 3] * W, rcond=None)[0]; W = np.sqrt(1 / np.maximum(1, abs(q[:, 3] - A @ c) / .01))
    (r0, r1), (a0, a1) = np.percentile(r, [5, 95]), np.percentile(a, [5, 95]); o.update(width=float(r1 - r0), length=float(a1 - a0)); md = lambda m: float(np.median(q[m, 3])) if m.sum() >= 8 else None
    if len(q) >= 100 and r1 - r0 >= 5: o.update(tilt_across=float(np.degrees(np.arctan(c[1]))), left=md(r < r0 + (r1 - r0) / 3), right=md(r > r1 - (r1 - r0) / 3))
    if len(q) >= 100 and a1 - a0 >= 10: o.update(tilt_along=float(np.degrees(np.arctan(c[2]))), back=md(a < a0 + (a1 - a0) / 3), ahead=md(a > a1 - (a1 - a0) / 3))
    return o

def draw(name, S, o, x1, x2, f, G):
    """plan slice + one section across the best face for X and Y + the road surface cut across and along the travel direction"""
    W, H = 1700, 1640; im = Image.new('RGB', (W, H), 'white'); D = ImageDraw.Draw(im); zg = np.percentile(x1[:, 2], 20); at, n = f['at'], f['normal']
    def best(k):
        """2 m cell with most matched faces looking along axis k, seen by both passes"""
        q = at[(abs(n[:, k]) > .85) & (at[:, 2] > zg + .4)]
        if len(q) < 15: return None
        c, m = np.unique(np.floor(q / 2).astype(int), axis=0, return_counts=True); j = m.argmax(); w = q[(np.floor(q / 2).astype(int) == c[j]).all(1)]; return np.median(w, 0)
    cx, cy = best(0), best(1); fmt = lambda v: 'not measured' if v is None else '%+.1f cm' % v
    D.text((24, 12), 'Place %d   weak %s   against %s UTC   cars %.0f m apart' % (S['id'], hms(S['t']), hms(o['ref']), o['apart']), font=ft(26, 1), fill=INK)
    D.text((24, 48), 'Weak pass minus comparison pass:   X (east) %s     Y (north) %s     Z (up) %s' % tuple(fmt(o[k]) for k in 'XYZ'), font=ft(21), fill=INK)
    D.ellipse((24, 86, 38, 100), fill=BLUE); D.text((46, 80), 'comparison pass (good GNSS)', font=ft(18), fill=INK); D.ellipse((330, 86, 344, 100), fill=ORANGE); D.text((352, 80), 'weak pass', font=ft(18), fill=INK)
    panel = lambda px, py, w, h, title, note, sel, *k: plot(D, px, py, w, h, title, note, x1[sel(x1)], x2[sel(x2)], *k)
    m = np.median(at[at[:, 2] > zg + .4], 0) if (at[:, 2] > zg + .4).sum() > 20 else np.zeros(3); sp = 60.
    X, Y = panel(24, 190, 620, 620, 'Plan, slice 1 to 3 m above ground', 'lines: where the sections are cut', lambda x: (x[:, 2] > zg + 1) & (x[:, 2] < zg + 3), 0, 1, m[0], m[1], sp, sp, 'east', 'north')
    if cx is not None: D.line((X(cx[0] - 3), Y(cx[1]), X(cx[0] + 3), Y(cx[1])), fill=(200, 30, 30), width=3); D.text((X(cx[0] + 3) + 4, Y(cx[1]) - 10), 'X', font=ft(17, 1), fill=(200, 30, 30)); panel(700, 190, 460, 460, 'X section (east against height)', 'face looks east or west; 0.3 m thick', lambda x: abs(x[:, 1] - cx[1]) < .15, 0, 2, cx[0], cx[2], 1.6, 1.6, 'east', 'height')
    else: D.text((700, 190), 'X: no common face looking east or west', font=ft(18), fill=MUT)
    if cy is not None: D.line((X(cy[0]), Y(cy[1] - 3), X(cy[0]), Y(cy[1] + 3)), fill=(30, 130, 60), width=3); D.text((X(cy[0]) + 6, Y(cy[1] + 3) - 18), 'Y', font=ft(17, 1), fill=(30, 130, 60)); panel(1210, 190, 460, 460, 'Y section (north against height)', 'face looks north or south; 0.3 m thick', lambda x: abs(x[:, 0] - cy[0]) < .15, 1, 2, cy[1], cy[2], 1.6, 1.6, 'north', 'height')
    else: D.text((1210, 190), 'Y: no common face looking north or south', font=ft(18), fill=MUT)
    hd = np.radians(S['heading']); turn = lambda x: np.c_[x[:, 0] * np.cos(hd) - x[:, 1] * np.sin(hd), x[:, 0] * np.sin(hd) + x[:, 1] * np.cos(hd), x[:, 2]]; q = G['cells']; deg = lambda v: 'not measured' if v is None else '%+.2f deg' % (round(v, 2) + 0.); X0, Y0 = X, Y
    def line(r, a, t, col):
        """cut line on the plan, only the part inside it"""
        e, n_ = r * np.cos(hd) + a * np.sin(hd), -r * np.sin(hd) + a * np.cos(hd); k = (abs(e - m[0]) < sp / 2) & (abs(n_ - m[1]) < sp / 2)
        if k.sum() > 1: D.line([(X0(x), Y0(y)) for x, y in zip(e[k], n_[k])], fill=col, width=3); D.text((min(X0(e[k][-1]) + 6, 560), Y0(n_[k][-1]) - 20), t, font=ft(17, 1), fill=col)
    if len(q) > 10:
        c1, c2 = turn(x1), turn(x2); big = lambda k, w: max(np.unique(np.floor(q[:, k])), key=lambda z: len(np.unique(np.floor(q[np.floor(q[:, k]) == z][:, w] * 2))))
        ga = big(1, 0); z = q[np.floor(q[:, 1]) == ga]; rc = float(z[:, 0].min() + z[:, 0].max()) / 2; hc = float(np.median(z[:, 2])); du = max(8., min(30., float(np.ptp(z[:, 0])) + 3)); dv = max(.3, 1.5 * float(np.ptp(z[:, 2])) + .1)
        t = np.linspace(rc - du / 2, rc + du / 2, 200); line(t, np.full(200, ga + .5), 'across', (120, 50, 170))
        AC = lambda x: np.floor(x[:, 1]) == ga
        plot(D, 700, 760, 970, 340, 'Road surface ACROSS the travel direction (height drawn larger)', 'left and right as seen from the car of the weak pass; 1 m thick; weak minus comparison: left %s, right %s, tilt %s' % (fmt(o['road_left']), fmt(o['road_right']), deg(G['tilt_across'])), c1[AC(c1)], c2[AC(c2)], 0, 2, rc, hc, du, dv, 'metres to the right of the car', 'height')
        gr = big(0, 1); z = q[np.floor(q[:, 0]) == gr]; ac = float(z[:, 1].min() + z[:, 1].max()) / 2; du = max(12., min(60., float(np.ptp(z[:, 1])) + 3)); s_ = np.polyfit(z[:, 1], z[:, 2], 1) if len(z) > 3 else np.array([0., float(np.median(z[:, 2]))])
        flat = lambda c: (lambda y: np.c_[y[:, :2], y[:, 2] - np.polyval(s_, y[:, 1])])(c[np.floor(c[:, 0]) == gr]); dv = max(.3, 1.5 * float(np.ptp(z[:, 2] - np.polyval(s_, z[:, 1]))) + .1); t = np.linspace(ac - du / 2, ac + du / 2, 200); line(np.full(200, gr + .5), t, 'along', (0, 125, 135))
        plot(D, 700, 1200, 970, 340, 'Road surface ALONG the travel direction (height drawn larger)', '1 m thick, mean road slope %+.1f %% removed; weak minus comparison: behind %s, ahead %s, tilt %s' % (100 * s_[0], fmt(o['road_back']), fmt(o['road_ahead']), deg(G['tilt_along'])), flat(c1), flat(c2), 1, 2, ac, 0., du, dv, 'metres ahead of the car', 'height')
    else: D.text((700, 760), 'Road surface: no common ground', font=ft(18), fill=MUT)
    D.text((24, 860), 'Faces used: %d to east/west, %d to north/south, %d ground/flat' % tuple(o['faces']), font=ft(17), fill=INK); D.text((24, 888), 'Uncertainty of the fit (cm): ' + ' / '.join('%.1f' % q for q in o['sd_cm']), font=ft(17), fill=INK); D.text((24, 916), 'Common ground cells: %d' % o['ground_cells'], font=ft(17), fill=INK)
    pm = lambda v: '-' if v is None else '%.1f' % v
    D.text((24, 944), 'Repeat (cm): X %s   Y %s' % (pm(o['X_repeat']), pm(o['Y_repeat'])), font=ft(17), fill=INK); D.text((24, 972), 'Movement: X %s, Y %s' % (o['movement_X'] or '-', o['movement_Y'] or '-'), font=ft(17), fill=(190, 40, 40) if 'SUSPECTED' in (o['movement_X'], o['movement_Y']) else INK)
    if o['second_solution']: D.text((24, 1000), 'A second position fits as well: X and Y are not used', font=ft(17), fill=(190, 40, 40))
    im.save(name)

def main(P, a):
    if a.worker: return work(P, a, [int(x) for x in a.worker.split(',')])
    h = os.path.join(a.out, 'health.json')
    if not os.path.exists(h): raise SystemExit('Run the health stage into the same --out folder first.')
    H = json.load(open(h)); p = PosT(P.post); scan = source(P, p, a, geoid(a.geoid)); W, J = plan(p, scan, H, a)
    if not W: print('No weak stretch while scanning: nothing to test.'); return
    json.dump(J, open(os.path.join(a.out, 'axes_plan.json'), 'w'), indent=1); print('weak stretches:', ', '.join(hms(x) + '-' + hms(y) for x, y in W)); print(len(J), 'places,', sum(not s['refs'] for s in J), 'without a comparison pass within %.0f m' % a.range, flush=True)
    ids = [s['id'] for s in J if s['refs']]; ch = [ids[i:i + 2] for i in range(0, len(ids), 2)]; run = []; res = {}
    base = [sys.executable, os.path.join(HERE, 'post_qc.py'), 'axes', '--project', P.dir, '--post', P.post, '--out', a.out, '--geoid', a.geoid, '--range', str(a.range), '--runs', str(a.runs), '--above', str(a.above)] + (['--calib', a.calib] if a.calib else []) + (['--las', *a.las] if a.las else [])
    while ch or run:
        while ch and len(run) < 3: c = ch.pop(0); run.append(subprocess.Popen(base + ['--worker', ','.join(map(str, c))], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True))
        for l in run.pop(0).communicate()[0].splitlines():
            if l.startswith('{'): r = json.loads(l); res[r['id']] = r
    rows = []; f = lambda v, k='%+.1f': '-' if v is None else k % v
    print('place weak pass comparison m apart |   X     Y     Z  cm | +-X  +-Y  | heading | X / Y / Z')
    for s in J:
        for r in res.get(s['id'], {}).get('res', []) or [dict(ref=None, error=res.get(s['id'], {}).get('error', 'no comparison pass near') if s['refs'] else 'no comparison pass near')]:
            v = [r.get(k) for k in 'XYZ']; gr = [grade(q, r.get('steady_' + k) is not False and r.get('movement_' + k) != 'SUSPECTED') for q, k in zip(v, 'XYZ')]; hd = np.radians(s['heading']); al = ac = None
            if v[0] is not None and v[1] is not None: al, ac = round(v[0] * np.sin(hd) + v[1] * np.cos(hd), 1), round(v[0] * np.cos(hd) - v[1] * np.sin(hd), 1)
            rows.append([s['id'], s['window'], hms(s['t']), '' if r['ref'] is None else hms(r['ref']), r.get('apart'), *v, al, ac, r.get('heading'), *gr, *r.get('faces', [0, 0, 0]), r.get('ground_cells'), round(s['E'], 1), round(s['N'], 1), r.get('picture', ''), r.get('error', ''), *[r.get(k) for k in EXTRA], *[None if r.get(k) is None else round(r[k], 3) for k in ROAD]]); print('%3d  %s  %s  %6s | %5s %5s %5s | %4s %4s | %7s | %s | %s %s' % (s['id'], hms(s['t']), rows[-1][3] or '   -    ', f(r.get('apart'), '%.0f'), *map(f, v), f(r.get('X_repeat'), '%.1f'), f(r.get('Y_repeat'), '%.1f'), f(r.get('heading'), '%+.3f'), ' / '.join(gr), 'movement X %s, Y %s' % (r.get('movement_X') or '-', r.get('movement_Y') or '-') if r.get('movement_X') or r.get('movement_Y') else '', r.get('error', '')))
    with open(os.path.join(a.out, 'axes.csv'), 'w', newline='') as o:
        w = csv.writer(o); w.writerow(['place', 'weak_stretch', 'weak_utc', 'comparison_utc', 'cars_apart_m', 'X_east_cm', 'Y_north_cm', 'Z_up_cm', 'along_track_cm', 'across_track_cm', 'heading_deg', 'grade_X', 'grade_Y', 'grade_Z', 'faces_X', 'faces_Y', 'faces_flat', 'ground_cells', 'E', 'N', 'picture', 'note', *['%s%s' % (k, '_cm' if k[1:] in ('_repeat', '_all_minus_high') else '_deg' if k == 'heading_repeat' else '') for k in EXTRA], *[k + ('_deg' if k[:4] == 'tilt' else '_m' if k in ROAD[-2:] else '_cm') for k in ROAD]]); w.writerows(rows)
    print('\nWorst grade seen per weak stretch (NOT MEASURED does not count as PASS):')
    for x, y in W:
        n = hms(x) + '-' + hms(y); q = [r for r in rows if r[1] == n]; print(' ', n, ' '.join('%s: %s' % (k, next((z for z in ('FAIL', 'CHECK', 'PASS') if any(r[c] == z for r in q)), 'NOT MEASURED')) + ' (%d of %d places)' % (len({r[0] for r in q if r[c] != 'NOT MEASURED'}), len({r[0] for r in q})) for k, c in (('X', 11), ('Y', 12), ('Z', 13))))
    q = [r[j] for r in rows for j in (27, 28)]; z = [r[j] for r in rows for j in (25, 26)]; print('X and Y numbers: %d; not steady %d, movement suspected %d, movement not tested %d. +- = largest change over %d runs' % (sum(r[j] is not None for r in rows for j in (5, 6)), z.count(False), q.count('SUSPECTED'), q.count('not tested'), a.runs))

"""What changed between the original and the corrected PosT: one HTML file that opens in any browser, plus CSV tables. Reads only."""
import os, csv, json, time, html, base64, hashlib, numpy as np
from PIL import Image, ImageDraw
from .core import *
from .draw import ft, INK, MUT, LG, CLS
from . import health
NAMES = ['East', 'North', 'Height', 'Roll', 'Pitch', 'Heading']; UNIT = ['cm'] * 3 + ['deg'] * 3

def sha(f):
    h = hashlib.sha256()
    with open(f, 'rb') as g:
        for b in iter(lambda: g.read(1 << 24), b''): h.update(b)
    return h.hexdigest()

def differences(o, n):
    """every record: new minus old (m, deg), and proof that nothing else was touched"""
    if (o.n, o.L, o.head) != (n.n, n.L, n.head) or o.times[0] != n.times[0] or o.times[-1] != n.times[-1]: raise SystemExit('The two PosT files do not hold the same records: they are not from the same solution.')
    r = bytes(o.rec[0]); q = 0; end = []
    for _ in range(7):
        while r[q] == 32: q += 1
        while r[q] != 32: q += 1
        end.append(q)
    D = np.zeros((o.n, 6), np.float32); other = 0; changed = 0
    for i in range(0, o.n, 200000):
        s = slice(i, min(i + 200000, o.n)); a, b = np.array(o.rec[s]), np.array(n.rec[s]); df = a != b; rows = df.any(1); changed += int(rows.sum()); df[:, end[0]:end[6]] = False; other += int(df.any(1).sum())
        if not rows.any(): continue
        x, y = o.table(s), n.table(s); e0, n0 = o.fwd.transform(x['lon'], x['lat']); e1, n1 = o.fwd.transform(y['lon'], y['lat']); D[s, 0], D[s, 1], D[s, 2] = e1 - e0, n1 - n0, y['h'] - x['h']
        for k, c in ((3, 'roll'), (4, 'pitch'), (5, 'heading')): D[s, k] = (y[c] - x[c] + 180) % 360 - 180
    return D, changed, other

def curves(t, D, out):
    W = 1800; im = Image.new('RGB', (W, 1290), 'white'); d = ImageDraw.Draw(im); x0, x1 = 190, 1770; X = lambda q: x0 + (q - t[0]) / (t[-1] - t[0]) * (x1 - x0); step = min([300, 600, 900, 1200, 1800, 3600], key=lambda k: abs(k - (t[-1] - t[0]) / 12)); T = np.arange(np.ceil(t[0] / step) * step, t[-1], step); sec = np.arange(np.floor(t[0]), t[-1], max(1, (t[-1] - t[0]) / 1600)); j = np.searchsorted(t, sec)
    d.text((24, 12), 'Corrected minus original PosT (UTC). Band: smallest to largest value; scale compressed for large values', font=ft(22, 1), fill=INK)
    for k in range(6):
        y0 = 66 + k * 198; h = 166; v = D[:, k] * (100 if k < 3 else 1); u = 1. if k < 3 else .05; f = lambda q: np.arcsinh(np.asarray(q) / u); m = max(float(f(np.abs(v).max())), float(f(5 * u))); Y = lambda q: y0 + h / 2 - f(q) / m * h / 2 * .95
        d.text((24, y0 + 40), NAMES[k], font=ft(20, 1), fill=INK); d.text((24, y0 + 68), UNIT[k], font=ft(16), fill=MUT)
        for q in T: d.line((X(q), y0, X(q), y0 + h), fill=LG)
        last = -1e9
        for g in sorted([0] + [a * b for b in ((1, 5, 20, 100, 500, 2000) if k < 3 else (.05, .2, 1, 5)) for a in (-1, 1)], key=abs):
            if abs(f(g)) <= m: d.line((x0, Y(g), x1, Y(g)), fill=LG if g else (150, 155, 165)); d.text((x0 - 8 - d.textlength('%g' % g, font=ft(14)), Y(g) - 9), '%g' % g, font=ft(14), fill=MUT)
        for a, b, s in zip(j[:-1], j[1:], sec): lo, hi = float(Y(v[a:b + 1].max())), float(Y(v[a:b + 1].min())); d.line((X(s), lo, X(s), max(hi, lo + 1)), fill=CLS[0], width=2)
    for q in T: d.text((X(q) - 20, 1258), hms(q)[:5], font=ft(16), fill=MUT)
    im.save(os.path.join(out, 'changes.png'))

def windows(t, D):
    """stretches with a real change (over 1 cm or 0.02 deg); the small 1 Hz height smoothing alone does not count"""
    m = (np.abs(D[:, :3]).max(1) > .012) | (np.abs(D[:, 3:]).max(1) > .02); s = np.floor(t).astype(int); u = np.unique(s[m]); W = []
    for x in u:
        if W and x - W[-1][1] <= 10: W[-1][1] = x
        else: W.append([x, x])
    return [(a, b + 1) for a, b in W]

def short(P, f):
    f = os.path.abspath(f); return os.path.relpath(f, os.path.dirname(P.dir)) if f.lower().startswith(P.dir.lower()) else os.path.basename(f)
def table(head, rows): return '<table><tr>' + ''.join('<th>%s</th>' % html.escape(str(x)) for x in head) + '</tr>' + ''.join('<tr>' + ''.join('<td class="%s">%s</td>' % (str(x) if str(x) in ('PASS', 'CHECK', 'FAIL', 'GOOD', 'WEAK', 'DOUBTFUL') else '', html.escape('-' if x in (None, '') else str(x))) for x in r) + '</tr>' for r in rows) + '</table>'
def picture(f): return '<img src="data:image/png;base64,%s">' % base64.b64encode(open(f, 'rb').read()).decode()

def main(P, a):
    os.makedirs(a.out, exist_ok=True); o, n = PosT(a.old), PosT(a.new); D, changed, other = differences(o, n); t = o.times - o.day0; curves(t, D, a.out); W = windows(t, D)
    rows = []
    for x, y in W:
        k = slice(*np.searchsorted(t, [x, y])); q = D[k]; big = q[np.abs(q).argmax(0), range(6)]; rows.append([hms(x), hms(y), int(y - x), *['%+.1f' % (100 * v) for v in big[:3]], *['%+.3f' % v for v in big[3:]]])
    H = ['from UTC', 'to UTC', 'seconds', 'E cm', 'N cm', 'height cm', 'roll deg', 'pitch deg', 'heading deg']
    with open(os.path.join(a.out, 'changes.csv'), 'w', newline='') as f: w = csv.writer(f); w.writerow(H); w.writerows(rows)
    R = [health.run(type(P)(P.dir, f), os.path.join(a.out, q), not a.airborne) for f, q in ((a.old, 'health_original'), (a.new, 'health_corrected'))]
    lv = lambda r, c: next(((f['level'], f['text']) for f in sorted(r['findings'], key=lambda f: 'FAIL CHECK INFO PASS'.split().index(f['level'])) if f['check'] == c), ('-', '-'))
    ck = [c for c in dict.fromkeys(f['check'] for r in R for f in r['findings'])]; inside = ('forward vs reverse position', 'forward vs reverse heading', 'position weak while scanning', 'position weak, no scan', 'GNSS / INS share')
    B = ['<h1>PosT adjustment report</h1><p>Job: <b>%s</b>, %s UTC. Made %s by PosT-QC.</p>' % (html.escape(os.path.basename(P.dir)), o.date, time.strftime('%Y-%m-%d %H:%M'))]
    B.append('<h2>1. Files</h2>' + table(['', 'file', 'bytes', 'sha256'], [['CoPre PosT', short(P, a.old), os.path.getsize(a.old), sha(a.old)], ['adjusted PosT', short(P, a.new), os.path.getsize(a.new), sha(a.new)]]))
    B.append('<p>%d of %d records changed. Records changed in any column other than latitude, longitude, height, roll, pitch, heading: <b>%d</b>%s.</p>' % (changed, o.n, other, ' (expected 0)' if other == 0 else ' - EXPECTED 0, DO NOT USE THIS FILE before this is explained'))
    B.append('<h2>2. How the data changed</h2>' + picture(os.path.join(a.out, 'changes.png'))); q = np.abs(D); B.append(table(['', *NAMES], [['largest change', *['%.1f cm' % (100 * v) for v in q[:, :3].max(0)], *['%.3f deg' % v for v in q[:, 3:].max(0)]], ['median over the job', *['%.1f cm' % (100 * v) for v in np.median(q[:, :3], 0)], *['%.3f deg' % v for v in np.median(q[:, 3:], 0)]]]))
    B.append('<p>Stretches with a change over 1.2 cm or 0.02 deg. Values are the largest change in the stretch, adjusted minus CoPre.</p>' + (table(H, rows) if rows else '<p>None.</p>'))
    B.append('<h2>3. Trajectory checks before and after</h2>' + table(['check', 'CoPre PosT', 'adjusted PosT', 'text for the adjusted PosT'], [[c + (' *' if c in inside else ''), lv(R[0], c)[0], lv(R[1], c)[0], lv(R[1], c)[1]] for c in ck]) + '<p>* These values come from columns of the CoPre solution. An adjustment does not change them, so they cannot show an improvement. Use section 4 for that.</p>')
    B.append('<h3>CoPre PosT</h3>' + picture(os.path.join(a.out, 'health_original', 'timeline.png')) + '<h3>Adjusted PosT</h3>' + picture(os.path.join(a.out, 'health_corrected', 'timeline.png')))
    B.append('<h2>4. Tests with point clouds</h2>'); any_ = False
    for d in a.results or []:
        f = os.path.join(d, 'overlap.csv')
        if os.path.exists(f):
            r = list(csv.DictReader(open(f))); k = {}
            for x in r: k.setdefault(x['site'], {})[x['post']] = x
            two = [v for v in k.values() if len(v) == 2]
            if two:
                any_ = True; c = lambda s: ' / '.join('%s %d' % (g, sum(v[s]['grade'] == g for v in two)) for g in ('PASS', 'CHECK', 'FAIL', 'NOT MEASURED')); B.append('<h3>Passes compared with each other (overlap)</h3><p>CoPre PosT: %s<br>Adjusted PosT: %s</p>' % (c('checked'), c('compare')) + table(['pass 1', 'pass 2', 'plan cm before', 'after', 'height cm before', 'after', 'heading deg before', 'after', 'before', 'after'], [[v['checked']['pass1_utc'], v['checked']['pass2_utc'], *[v[s][q] for q in ('plan_cm', 'pass2_minus_pass1_height_cm', 'heading_deg', 'grade') for s in ('checked', 'compare')]] for v in sorted(two, key=lambda v: v['checked']['pass1_utc'])]))
        f = os.path.join(d, 'axes.csv')
        if os.path.exists(f):
            r = list(csv.DictReader(open(f))); any_ = True; B.append('<h3>Weak stretches in X, Y and Z</h3><p>Results: %s</p>' % html.escape(os.path.basename(os.path.normpath(d))) + table(['weak stretch', 'weak pass', 'comparison pass', 'X cm', 'Y cm', 'Z cm', 'heading deg', 'X', 'Y', 'Z'], [[x.get(q, x.get('good_pass_utc', '')) for q in ('weak_stretch', 'weak_utc', 'comparison_utc', 'X_east_cm', 'Y_north_cm', 'Z_up_cm', 'heading_deg', 'grade_X', 'grade_Y', 'grade_Z')] for x in r]))
            pic = sorted((x for x in r if x['picture']), key=lambda x: -sum(x['grade_' + q] != 'NOT MEASURED' for q in 'XYZ'))[:4]; B += [picture(os.path.join(d, 'sections', x['picture'])) for x in pic if os.path.exists(os.path.join(d, 'sections', x['picture']))]
        f = os.path.join(d, 'gcp.csv')
        if os.path.exists(f): r = list(csv.reader(open(f))); any_ = True; B.append('<h3>Control points</h3><p>Results: %s</p>' % html.escape(os.path.basename(os.path.normpath(d))) + table(r[0], r[1:]))
    if not any_: B.append('<p><b>No point cloud results were given (--results). The adjustment is not tested.</b></p>')
    B.append('<h2>5. Limits</h2><ul><li>Passes compared with each other show how well they agree, not absolute accuracy. Only control points show that.</li><li>NOT MEASURED means unknown. It does not count as PASS.</li><li>CoPre was not run by this report. Make a short strip first.</li></ul>')
    css = 'body{font:15px/1.45 Segoe UI,Tahoma,sans-serif;max-width:1250px;margin:24px auto;padding:0 16px;color:#20242c}img{width:100%;border:1px solid #dde}table{border-collapse:collapse;margin:10px 0;font-size:13px}td,th{border:1px solid #cfd4dc;padding:4px 7px;text-align:left;overflow-wrap:anywhere}th{background:#eef1f5}.PASS,.GOOD{color:#1c7a3a;font-weight:600}.CHECK,.DOUBTFUL{color:#a86400;font-weight:600}.FAIL,.WEAK{color:#b02020;font-weight:600}'
    f = os.path.join(a.out, 'correction-report.html'); open(f, 'w', encoding='utf-8').write('<!doctype html><html lang="en"><meta charset="utf-8"><title>PosT adjustment report</title><style>%s</style><body>%s</body></html>' % (css, '\n'.join(B))); print('changed records', changed, 'of', o.n, '; other columns changed:', other, '; stretches', len(W)); print('report', f)

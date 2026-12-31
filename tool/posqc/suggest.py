"""Draft of a heading adjustment table from the health stage (heading against direction of travel). A draft: prove it with overlap/axes before use."""
import os, json, csv, numpy as np
from .core import *
def main(P, a):
    f = os.path.join(a.out, 'health.json')
    if not os.path.exists(f): raise SystemExit('Run the health stage into the same --out folder first.')
    H = json.load(open(f)); mn = np.load(os.path.join(a.out, 'course_minutes.npy')); z = np.load(os.path.join(a.out, 'line.npz')); s = z['s']
    if os.path.basename(H['file']) != os.path.basename(P.post): raise SystemExit('The health result in --out belongs to another PosT: ' + H['file'])
    I = [w for x in H['findings'] if x['check'] == 'heading against direction of travel' and x['level'] != 'PASS' for w in x['raw']]
    weak = [w for x in H['findings'] if x['check'].startswith('position weak') for w in x['raw']]
    if not I: print('No heading drift above the limit: no draft needed.')
    ok = np.array([not any(q[0] + 30 > x - 30 and q[0] - 30 < y + 30 for x, y in weak) for q in mn]) & (mn[:, 2] < .05) if len(mn) else np.zeros(0, bool)
    m = mn[ok]; K = []
    if len(m) and I:
        # smooth over 3 minutes, follow each drift outwards until it is inside the noise, start and end at zero
        v = np.array([np.average(m[k, 1], weights=1 / (m[k, 2] ** 2 + .01 ** 2)) for k in [abs(m[:, 0] - t) <= 65 for t in m[:, 0]]]); use = np.zeros(len(m), bool)
        for x, y in I:
            i = np.where((m[:, 0] >= x) & (m[:, 0] <= y))[0]
            if not len(i): continue
            g = np.sign(np.median(v[i])); lo, hi = i[0], i[-1]
            while lo > 0 and g * v[lo - 1] > .02 and m[lo, 0] - m[lo - 1, 0] < 600: lo -= 1
            while hi < len(m) - 1 and g * v[hi + 1] > .02 and m[hi + 1, 0] - m[hi, 0] < 600: hi += 1
            use[lo:hi + 1] = True
        for i in np.where(use)[0]:
            if i == 0 or not use[i - 1]: K.append((m[i, 0] - 60 if i == 0 or m[i, 0] - m[i - 1, 0] > 90 else m[i - 1, 0], 0.))
            K.append((m[i, 0], -v[i]))
            if i == len(m) - 1 or not use[i + 1]: K.append((m[i, 0] + 60 if i == len(m) - 1 or m[i + 1, 0] - m[i, 0] > 90 else m[i + 1, 0], 0.))
    n = a.table or os.path.join(a.out, 'corrections-draft.csv')
    if os.path.exists(n): raise SystemExit('exists already, choose another name with --table: ' + n)
    K = sorted(dict(K).items())
    with open(n, 'w', newline='') as o:
        w = csv.writer(o); w.writerow(['utc', 'dE', 'dN', 'dU', 'dRoll', 'dPitch', 'dHeading'])
        for t, h in K or [(s[0], 0.), (s[-1], 0.)]: w.writerow([hms(t), 0, 0, 0, 0, 0, '%.3f' % h])
    print('wrote', n, len(K), 'rows; largest heading adjustment %.3f deg' % max([abs(h) for _, h in K], default=0))
    print('Heading only. Expect 0.03 to 0.08 deg left over. Not included, needs a person:')
    for x, y in weak: print('  position weak', hms(x) + '-' + hms(y), '(new GNSS/INS solution, GCP or a second pass)')
    print('Next: apply --corrections this file, then overlap --compare. Keep it only if the passes fit better.')

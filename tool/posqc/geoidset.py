"""Which geoid: --geoid of the user, else the setting in CoPre (.crd files), else ask the user. No built-in geoid. Files are only read."""
import os, sys, re, glob, struct
from .core import GEOID_DIR
DEFAULT_CRD = os.path.join(os.path.dirname(os.path.dirname(GEOID_DIR)), 'DefaultCoordinates', 'CoPreDefault.crd')
def text(b, key):
    """one text value of a CoPre .crd file (UBJSON, big-endian)"""
    k = key.encode(); i = b.find(bytes([105, len(k)]) + k + b'S')
    if i < 0: return ''
    i += len(k) + 3; f, n = {'i': ('>b', 1), 'U': ('>B', 1), 'I': ('>h', 2), 'l': ('>i', 4)}.get(chr(b[i]), (None, 0))
    if not f: return ''
    m, = struct.unpack_from(f, b, i + 1); return b[i + 1 + n:i + 1 + n + m].decode('utf-8', 'replace')
def from_crd(f):
    """geoid file set in a .crd: full path if it exists here, else the name; '' if none is set"""
    try: b = open(f, 'rb').read()
    except OSError: return ''
    full, name = text(b, 'geoidFullFile'), text(b, 'geoidFile') or os.path.basename(text(b, 'geoidFullFile'))
    if not name: return ''
    here = os.path.join(GEOID_DIR, name); return here if os.path.exists(here) else full if full and os.path.exists(full) else name
def found(P):
    """[(where, geoid)] set in CoPre: in the job, and in the program"""
    r = [('job (GPS\\Base\\%s)' % os.path.basename(f), from_crd(f)) for f in sorted(glob.glob(os.path.join(glob.escape(P.dir), 'GPS', 'Base', '*.crd')))] + [('CoPre default setting', from_crd(DEFAULT_CRD))]
    return [x for x in r if x[1]]
def settings(P):
    """what the user must confirm, as CoPre holds it: [(name, text)]"""
    import csv
    r = []; C = sorted(glob.glob(os.path.join(glob.escape(P.dir), 'GPS', 'Base', '*.crd'))) or [DEFAULT_CRD]
    try: n = text(open(C[0], 'rb').read(), 'crsName')
    except OSError: n = ''
    r.append(('coordinate system', (n or 'not found') + ('' if not n or C[0] != DEFAULT_CRD else ' (CoPre default; the job has none of its own)')))
    F = found(P); r.append(('geoid', '; '.join('%s = %s' % (w, short(x)) for w, x in F) or 'not set'))
    try: B = list(csv.reader(open(os.path.join(P.dir, 'GPS', 'Base', 'Base.csv'), encoding='utf-8-sig', errors='replace')))
    except OSError: B = []
    h = [x.split('(')[0].strip().lower() for x in B[0]] if B else []
    for b in B[1:]:
        g = lambda k: b[h.index(k)].strip() if k in h and h.index(k) < len(b) else '?'
        r.append(('base station', '%s: lat %s, lon %s, height %s m; typed as %s; antenna height %s m, measured %s m; antenna %s' % (g('file name'), g('latitude'), g('longitude'), g('height'), g('coordtype'), g('antenna height'), g('measured height'), g('antenna type'))))
    if len(B) < 2: r.append(('base station', 'no list in GPS\\Base\\Base.csv'))
    return r, n
def names(): return sorted(os.path.basename(f) for f in glob.glob(os.path.join(GEOID_DIR, '*')) if f.lower().endswith('.ggf'))
def short(g): return os.path.splitext(os.path.basename(g))[0]
def ask(why, must):
    L = names(); print(why); print('Which geoid do the heights of this job use?'); [print('  %d  %s' % (i + 1, short(x))) for i, x in enumerate(L)]; print('  0  none: ellipsoid heights')
    if sys.stdin is None or not sys.stdin.isatty():
        raise SystemExit('Ask the user, then run the command again with --geoid <name>, or --geoid none for ellipsoid heights.')
    while True:
        try: v = input('Number, name or full path: ').strip().strip('"')
        except EOFError: raise SystemExit('No answer. Run the command again with --geoid <name or none>.')
        if v in ('0', 'none'): return 'none'
        if v.isdigit() and 1 <= int(v) <= len(L): return os.path.join(GEOID_DIR, L[int(v) - 1])
        if v and not v.isdigit(): return v
def compare(P, g):
    """stops when the job lies outside the geoid; note when it is far from the world geoid EGM"""
    from .core import Geoid, PosT
    p = PosT(P.post); n = Geoid(g)(p.lat0, p.lon0)
    for w in ('EGM96', 'EGM08-25'):
        if os.path.exists(os.path.join(GEOID_DIR, w + '.GGF')) and short(g) != w:
            d = n - Geoid(w)(p.lat0, p.lon0)
            if abs(d) > 5: print('NOTE: geoid %s and the world geoid %s differ by %.1f m at this job. Check that the geoid is right.' % (short(g), w, d))
            return
def choose(P, a):
    """sets a.geoid. Heights in the answer (gcp, calibrate, --las): the geoid must be known. Two passes from raw points: it changes nothing, so no question"""
    if getattr(a, 'worker', None): return
    if a.cmd == 'turns' and not a.las: a.geoid = 'none'; return
    must = a.cmd in ('gcp', 'calibrate') or bool(getattr(a, 'las', None)); g = a.geoid
    if g and g.lower().endswith('.crd'):
        g = from_crd(g) or ask('No geoid is set in ' + a.geoid, must); src = 'from ' + os.path.basename(a.geoid)
    elif g: src = 'given with --geoid'
    else:
        F = found(P); N = {short(x[1]).lower() for x in F}
        if len(N) == 1: g, src = F[0][1], 'read from CoPre: ' + ' and '.join(x[0] for x in F)
        elif not must: g, src = (F[0][1], 'read from the ' + F[0][0]) if F else ('none', 'no geoid is set in CoPre. Ellipsoid heights are shown; the comparison of passes does not change')
        else: g, src = ask('CoPre has different geoids set: ' + '; '.join('%s = %s' % (w, short(x)) for w, x in F) if F else 'No geoid is set in CoPre for this job.', must), 'chosen by the user'
    if g != 'none' and os.path.splitext(g)[1].lower() not in ('', '.ggf'):
        if must: raise SystemExit('The geoid file %s cannot be read by this tool (only .GGF). Use the same geoid as .GGF, or give all heights as ellipsoid heights with --geoid none.' % os.path.basename(g))
        g, src = 'none', 'the geoid file %s cannot be read by this tool. Ellipsoid heights are shown; the comparison of passes does not change' % os.path.basename(g)
    if g != 'none': compare(P, g)
    a.geoid = g; print('geoid:', 'none (ellipsoid heights)' if g == 'none' else short(g), '-', src)

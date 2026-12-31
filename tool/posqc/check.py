"""Is this computer and this job ready? Writes nothing."""
import os, sys, shutil, importlib, glob
from .core import *
def main(P, a):
    bad = []
    def line(ok, name, text, must=True):
        print('  [%s] %s: %s' % ('OK' if ok else 'MISSING' if must else 'NOTE', name, text)); bad.append(name) if must and not ok else None
    print('Read-only check. Nothing is written.')
    line(sys.version_info >= (3, 10) and sys.maxsize > 2 ** 32, 'Python', sys.version.split()[0] + (' 64-bit' if sys.maxsize > 2 ** 32 else ' 32-bit') + ' (needs 3.10 or later, 64-bit)')
    for m in ('numpy', 'scipy', 'pyproj', 'PIL'):
        try: line(True, m, importlib.import_module(m).__version__)
        except Exception as e: line(False, m, repr(e)[:120])
    try: line(True, 'CoPre library', copre_dir())
    except SystemExit as e: line(False, 'CoPre library', str(e).splitlines()[0] + ' Without it use --las.', False)
    from . import geoidset as gs; F = gs.found(P); N = {gs.short(x[1]) for x in F}
    line(len(N) == 1, 'geoid set in CoPre', '; '.join('%s = %s' % (w, gs.short(x)) for w, x in F) + ('' if len(N) == 1 else '. They differ: ' if F else 'not found. ') + ('' if len(N) == 1 else 'the user must say which one, with --geoid'), False)
    line(os.path.isdir(P.dir), 'project folder', P.dir)
    try: p = PosT(P.post); line(True, 'PosT', '%s, %s UTC, %d records, EPSG:%s' % (os.path.basename(P.post), p.date, p.n, p.epsg))
    except BaseException as e: line(False, 'PosT', repr(e)[:160])
    line(bool(P.named), 'PosT named in the CoPre project', str(P.named), False)
    ap5 = 'AP5' in P.device.upper(); line(ap5, 'device', (P.device or 'not named in the project') + ('' if ap5 else '. This package is made for AU20 with module AP5: see guideline 9.1'), False)
    if P.heads() > 1: line(False, 'scanners', '%d scanners in this job: used together with the angles of their .EP files' % P.heads(), False)
    n = len(P.ltp()); line(n > 0, 'raw scanner files (.ltp)', '%d files' % n + ('' if n else '. overlap, axes and gcp then need --las'), False)
    ep = P.ep(); c = os.path.join(HERE, 'calib', os.path.splitext(os.path.basename(ep or 'none'))[0] + '.json'); line(os.path.exists(c), 'scanner calibration', c if os.path.exists(c) else 'no measured one; angles from %s will be used, or run calibrate' % (os.path.basename(ep) if ep else 'the .EP (not found)'), False)
    keep = os.path.join(P.post_dir, 'original_CoPre'); print('  [NOTE] install state:', 'an adjusted PosT is already in place (original_CoPre exists)' if os.path.exists(keep) else 'CoPre PosT, nothing installed by this tool')
    f = shutil.disk_usage(P.dir).free / 1e9; s = sum(os.path.getsize(x) for x in P.ltp()) / 1e9
    print('  [NOTE] free space on the job disk: %.0f GB; raw scanner data: %.0f GB' % (f, s))
    print('CONFIRM WITH THE USER, before any other command (as set in CoPre; the tool cannot know if it is right):')
    S, crs = gs.settings(P); [print('  [ASK] %s: %s' % x) for x in S]; import re; z = re.search(r'zone\s*(\d+)', crs, re.I)
    try:
        if crs and not ('UTM' in crs.upper() and 'WGS' in crs.upper()) or z and int(z[1]) != p.epsg % 100: print('  [NOTE] this tool works in WGS 84 / UTM, EPSG:%s. CoPre is set to another system: convert the control points to EPSG:%s before gcp; --las and calibrate need a LAS in EPSG:%s' % ((p.epsg,) * 3))
    except NameError: pass
    print('READY' if not bad else 'NOT READY: ' + ', '.join(bad)); sys.exit(1 if bad else 0)

"""Put an adjusted PosT where CoPre will use it. Originals are moved to a sub-folder of GPS\\Post, never deleted."""
import os,re,glob,shutil,hashlib,json,time,subprocess
from .core import PosT
KEEP='original_CoPre'
def sha(f):
    h=hashlib.sha256()
    with open(f,'rb') as g:
        for b in iter(lambda:g.read(1<<24),b''): h.update(b)
    return h.hexdigest()
def running(): return 'copre' in subprocess.run(['tasklist'],capture_output=True,text=True,errors='replace').stdout.lower()
def install(P,a):
    D=P.post_dir; K=os.path.join(D,KEEP); new=os.path.abspath(a.new); name=P.named
    if not name: raise SystemExit('The project file names no PosT. Run POS in CoPre first, or select the PosT there.')
    if os.path.exists(K): raise SystemExit(f'{K} exists already: an earlier install is in place. Use restore first, or check that folder.')
    p=PosT(new); cur=os.path.join(D,name)
    if os.path.exists(cur):
        o=PosT(cur)
        if p.date!=o.date or p.times[0]>o.times[0]+5 or p.times[-1]<o.times[-1]-5 or abs(p.lat0-o.lat0)>.2: raise SystemExit('The new PosT does not cover the time or place of the one the project uses: wrong job?')
        if p.n!=o.n: print(f'NOTE: the new PosT has {p.n} records, the present one {o.n}: they come from different POS runs of the same drive.')
        o.close()
    p.close()
    mv=sorted(f for f in glob.glob(os.path.join(glob.escape(D),'*')) if os.path.isfile(f) and re.match(r'\d{8}_\d{9}(\.PosT|\.ts|_PosReport\.pdf|_chk\.las)$',os.path.basename(f),re.I)); free=shutil.disk_usage(D).free
    print('CoPre project uses:',name); print('move to',K+':'); [print('   ',os.path.basename(f),os.path.getsize(f)) for f in mv]; print('copy in as',cur,'from',new)
    if free<os.path.getsize(new)*1.5: raise SystemExit('not enough free disk space')
    if not a.yes: print('Nothing was changed. Add --yes to do it.'); return
    if running(): raise SystemExit('CoPre is running. Close it first.')
    hn=sha(new); log=dict(when=time.strftime('%Y-%m-%d %H:%M:%S'),installed_from=new,installed_as=name,sha256_new=hn,moved=[]); tmp=cur+'.incoming'; shutil.copyfile(new,tmp)
    if sha(tmp)!=hn: os.remove(tmp); raise SystemExit('copy did not verify; nothing was moved')
    st=os.stat(cur) if os.path.exists(cur) else None; os.mkdir(K)
    log['moved']=[dict(file=os.path.basename(f),bytes=os.path.getsize(f),sha256=sha(f) if f.lower().endswith(('.post','.ts')) else None) for f in mv]; json.dump(log,open(os.path.join(K,'install-log.json'),'w'),indent=1); done=[]
    try:
        for f in mv: g=os.path.join(K,os.path.basename(f)); os.rename(f,g); done.append((f,g))
        os.rename(tmp,cur)
    except OSError as e:
        for f,g in done: os.rename(g,f)
        os.remove(os.path.join(K,'install-log.json')); os.rmdir(K); os.remove(tmp); raise SystemExit(f'A file could not be moved ({e}). Everything was put back. Close programs that use the PosT and try again.')
    ts=new[:-5]+'.ts'; ts=ts if os.path.exists(ts) else os.path.join(K,name[:-5]+'.ts')
    if os.path.exists(ts): shutil.copyfile(ts,cur[:-5]+'.ts')
    if st: os.utime(cur,(st.st_atime,st.st_mtime)); log['modified_time_kept']=time.strftime('%Y-%m-%d %H:%M:%S',time.localtime(st.st_mtime))
    json.dump(log,open(os.path.join(K,'install-log.json'),'w'),indent=1)
    open(os.path.join(K,'README.txt'),'w').write(f'Original PosT files made by CoPre, moved here on {log["when"]}.\n..\\{name} is now the ADJUSTED trajectory, with the same name so that the CoPre project uses it without changes.\nTo go back: post_qc.py restore --project <this project> --yes, or move the files here back by hand.\nRunning POS again in CoPre makes a new PosT and the project will then use that one.\n')
    assert sha(cur)==hn; print('Installed and verified. sha256',hn)
def restore(P,a):
    D=P.post_dir; K=os.path.join(D,KEEP); log=json.load(open(os.path.join(K,'install-log.json'))); name=log['installed_as']; cur=os.path.join(D,name); print('corrected',name,'-> kept as',name[:-5]+'_corrected.PosT.off'); [print('back:',m['file']) for m in log['moved']]
    if not a.yes: print('Nothing was changed. Add --yes to do it.'); return
    if running(): raise SystemExit('CoPre is running. Close it first.')
    clash=[m['file'] for m in log['moved'] if m['file'] not in(name,name[:-5]+'.ts') and os.path.exists(os.path.join(D,m['file']))]
    if clash: raise SystemExit('in the way: '+', '.join(clash))
    for e in('.PosT','.ts'):
        if os.path.exists(cur[:-5]+e): os.rename(cur[:-5]+e,cur[:-5]+'_corrected'+e+'.off')
    for m in log['moved']: os.rename(os.path.join(K,m['file']),os.path.join(D,m['file']))
    os.rename(K,K+time.strftime('_undone_%Y%m%d_%H%M%S')); print('Restored.')

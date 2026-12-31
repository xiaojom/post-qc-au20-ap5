"""Stage 3: control / check points against the thin cloud of every pass. Height is measured; plan needs a visible mark, so a picture is made for the eye."""
import os,csv,json,numpy as np
from PIL import Image,ImageDraw
from .core import *
from .draw import ft
def points(f):
    r=list(csv.reader(open(f,encoding='utf-8-sig'))); h=[x.strip().lower() for x in r[0]]; g=lambda *n:next((h.index(k) for k in n if k in h),None); a,e,n,z=g('name','id','point'),g('e','east','easting','x'),g('n','north','northing','y'),g('h','height','elevation','elev','z')
    if None in(a,e,n,z): raise SystemExit('The CSV needs a header with name,E,N,H')
    return [(x[a],float(x[e]),float(x[n]),float(x[z])) for x in r[1:] if len(x)>max(a,e,n,z) and x[e].strip()]
def main(P,a):
    os.makedirs(os.path.join(a.out,'gcp'),exist_ok=True); p=PosT(P.post); g=geoid(a.geoid); scan=source(P,p,a,g); T=p.poses(p.times[0]-p.day0,p.times[-1]-p.day0,max(1,round(.5/p.interval()))); rows=[]; tiles=[]
    for nm,E,N,H in points(a.points):
        d=np.hypot(T[:,1]-E,T[:,2]-N); q=np.array([scan.covered(t) for t in T[:,0]])&(d<a.radius); i=np.where(q)[0]
        if not len(i): rows.append([nm,E,N,H,'','','','','','no pass within %.0f m'%a.radius]); continue
        for grp in np.split(i,np.where(np.diff(T[i,0])>20)[0]+1):
            t=T[grp[d[grp].argmin()],0]; c=scan.raw(t-3,t+3); c=c[(c['dis']>1.5)&(c['dis']<40)]; x,_=scan.place(c,p.poses(t-3.5,t+3.5)); w=np.hypot(x[:,0]-E,x[:,1]-N); k=(w<.35)&(abs(x[:,2]-H)<1.5); dz=sd=None; note=''
            if k.sum()>=30:
                y=x[k]-[E,N,0]; m=np.ones(len(y),bool)
                for _ in range(6): A=np.c_[np.ones(m.sum()),y[m,:2]]; z=np.linalg.lstsq(A,y[m,2],rcond=None)[0]; e=y[:,2]-np.c_[np.ones(len(y)),y[:,:2]]@z; s_=1.4826*np.median(abs(e[m]))+.002; m=abs(e)<3*s_
                dz=z[0]-H; sd=s_; note='' if m.sum()>=30 and s_<.02 else 'surface not flat'
            else: note='too few points'
            rows.append([nm,E,N,H,hms(t),round(float(d[grp].min()),1),int(k.sum()),None if dz is None else round(100*dz,1),None if sd is None else round(100*sd,1),note]); k=(abs(x[:,0]-E)<1.5)&(abs(x[:,1]-N)<1.5)&(abs(x[:,2]-H-(dz or 0))<.3)
            if k.sum()>300:
                n=100; u=((x[k,0]-E+1.5)/.03).astype(int).clip(0,n-1);v=((N+1.5-x[k,1])/.03).astype(int).clip(0,n-1); I=c['i'][k].astype(float); s=np.bincount(v*n+u,I,n*n);b=np.bincount(v*n+u,minlength=n*n); z=np.where(b>0,s/np.maximum(b,1),np.nan); lo,hi=np.nanpercentile(z,[2,98]); im=Image.fromarray(np.nan_to_num((z-lo)/(hi-lo+1e-9)*255,nan=0).clip(0,255).astype(np.uint8).reshape(n,n)).resize((400,400)).convert('RGB'); D=ImageDraw.Draw(im); D.line((200,185,200,215),fill=(255,60,60),width=2); D.line((185,200,215,200),fill=(255,60,60),width=2); f=Image.new('RGB',(410,440),'white'); f.paste(im,(5,35)); ImageDraw.Draw(f).text((6,6),f'{nm}  {hms(t)}  dH '+('-' if dz is None else f'{100*dz:+.1f} cm'),font=ft(18,1),fill=(30,30,30)); tiles.append(f)
    with open(os.path.join(a.out,'gcp.csv'),'w',newline='') as f: w=csv.writer(f); w.writerow(['name','E','N','H','pass_utc','car_distance_m','points','cloud_minus_control_height_cm','surface_noise_cm','note']); w.writerows(rows)
    for i in range(0,len(tiles),12): S=Image.new('RGB',(4*410,3*440),'white'); [S.paste(t,((j%4)*410,(j//4)*440)) for j,t in enumerate(tiles[i:i+12])]; S.save(os.path.join(a.out,'gcp','marks%02d.png'%(i//12+1)))
    print('name        pass      car m  points  cloud-control cm  note'); [print('%-10s  %-8s  %5s  %6s  %8s          %s'%(r[0],r[4],r[5],r[6],'-' if r[7] in(None,'') else '%+.1f'%r[7],r[9])) for r in rows]; z=np.array([r[7] for r in rows if r[7] not in(None,'') and not r[9]])
    if len(z): print(f'height: n {len(z)}, mean {z.mean():+.1f} cm, sd {z.std(ddof=1) if len(z)>1 else 0:.1f}, RMSE {np.sqrt((z**2).mean()):.1f} cm.  Plan: look at gcp\\marks*.png (red cross = control point, 3 x 3 m, north up)')

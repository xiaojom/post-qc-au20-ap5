"""Figures drawn with PIL only"""
import os,numpy as np
from PIL import Image,ImageDraw,ImageFont
from .core import hms
INK,MUT,LG=(32,36,44),(110,116,126),(222,225,230); CLS=[(42,120,190),(120,175,225),(235,160,50),(205,50,50)]
def ft(n,b=0):
    for f in(('tahomabd','arialbd','segoeuib') if b else ('tahoma','arial','segoeui')):
        try: return ImageFont.truetype(os.path.join(os.environ.get('WINDIR',r'C:\Windows'),'Fonts',f+'.ttf'),n)
        except OSError: pass
    return ImageFont.load_default(n)
def timeline(R,out):
    z=np.load(os.path.join(out,'line.npz')); mn=np.load(os.path.join(out,'course_minutes.npy')); s=z['s']; W=2000; x0,x1=230,1960; X=lambda t:x0+(np.asarray(t)-s[0])/(s[-1]-s[0])*(x1-x0); im=Image.new('RGB',(W,1010),'white'); D=ImageDraw.Draw(im)
    D.text((30,14),f"PosT check: {os.path.basename(R['file'])}   {R['date_utc']} UTC   verdict {R['verdict']}",font=ft(28,1),fill=INK); names=['GNSS fixed leads','GNSS float, INS smooths','GNSS weak, INS carries','INS only in practice']; x=230
    for c,n in zip(CLS,names): D.rectangle((x,64,x+22,82),fill=c); D.text((x+30,60),n,font=ft(18),fill=INK); x+=60+D.textlength(n,font=ft(18))
    e=(s[-1]-s[0])/12; e=min([300,600,900,1200,1800,3600],key=lambda k:abs(k-e)); ticks=np.arange(np.ceil(s[0]/e)*e,s[-1],e)
    D.text((30,104),'Position from',font=ft(18),fill=INK); D.text((30,142),'Scanning',font=ft(18),fill=INK)
    for i in range(len(s)-1):
        a,b=X(s[i]),X(s[i+1]); D.rectangle((a,102,b,130),fill=CLS[int(z['cls'][i])])
        if z['inn'][i]: D.rectangle((a,142,b,158),fill=(90,95,105))
    def panel(y,h,title,v,lo,hi,log,lim,unit):
        f=(lambda q:y+h-(np.log10(np.clip(q,lo,hi))-np.log10(lo))/(np.log10(hi)-np.log10(lo))*h) if log else (lambda q:y+h-(np.clip(q,lo,hi)-lo)/(hi-lo)*h)
        D.text((30,y-4),title,font=ft(18,1),fill=INK); D.text((30,y+20),unit,font=ft(16),fill=MUT)
        for t in ticks: D.line((X(t),y,X(t),y+h),fill=LG)
        for g in ([.001,.01,.1,1,10] if log else np.linspace(lo,hi,5)):
            if lo<=g<=hi: D.line((x0,f(g),x1,f(g)),fill=LG); q=f'{g:g}'; D.text((x0-8-D.textlength(q,font=ft(15)),f(g)-9),q,font=ft(15),fill=MUT)
        for q in lim: D.line((x0,f(q),x1,f(q)),fill=(205,50,50))
        for t,q,c in v: P=[(float(a),float(b)) if np.isfinite(b) else None for a,b in zip(X(t),f(q))]; [D.line((*P[i],*P[i+1]),fill=c,width=2) for i in range(len(P)-1) if P[i] and P[i+1] and t[i+1]-t[i]<130]
    panel(190,230,'Forward/reverse',[(s,np.maximum(z['su'],.001),(150,155,165)),(s,np.maximum(z['sp'],.001),CLS[0])],.001,30,True,[.05],'m (grey: height)'); panel(460,200,'Fwd/rev heading',[(s,z['sy'],CLS[0])],0,.6,False,[.1],'degrees')
    m=max(.2,np.ceil(abs(mn[:,1]).max()*10)/10) if len(mn) else .2; m=min(m,.6); panel(700,220,'Heading - travel',[(mn[:,0],mn[:,1],CLS[0])] if len(mn) else [],-m,m,False,[-.06,.06],'degrees, per minute')
    for t in ticks: D.text((X(t)-22,930),hms(t)[:5],font=ft(16),fill=MUT)
    D.text((x0,965),'Red lines are the limits. UTC time of day.',font=ft(16),fill=MUT); im.save(os.path.join(out,'timeline.png'))

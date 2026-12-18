"""Gestión de banca de la HERRAMIENTA: fracción por unidad, Kelly fraccional, plano; trayectoria real (con 7/12), bootstrap por días y estrés con ventaja reducida."""
import numpy as np,pandas as pd,datetime as dt
from numba import njit
sys_path='src'
import sys; sys.path.insert(0,sys_path)
from vectiq.signals import herramienta as HE
D='/home/claude/data/'
M=pd.read_pickle(D+'op_scored2.pkl').sort_values('t').reset_index(drop=True)
ini=M.ini.fillna(0)==1
# herramienta con el corte DESPLEGADO (THETA fijo), 22 días
x=M[~(ini&M.st.isin(['st5','st3']))]; x=x[x.p_azul.isna()|(x.p_azul>=HE.THETA)]
taken={}; out=[]
for r in x.itertuples():
    l=taken.setdefault(r.gid,[])
    if not l: l.append(r)
    elif len(l)<2 and r.st!=l[0].st and (pd.isna(r.p_azul) or pd.isna(l[0].p_azul) or r.p_azul>=l[0].p_azul): l.append(r)
for g,l in taken.items():
    tot=0
    for i,r in enumerate(l):
        mult=HE.tier_of(r.p_azul)[2] if pd.notna(r.p_azul) else 1.0
        mult=min(mult,HE.CAP_MATCH-tot); tot+=mult
        if mult>0: out.append(dict(t=r.t,gid=g,n=i+1,mult=mult,price=r.price,y=int(r.y),p=r.p_azul,dia=int(r.dia),imp=1/r.price))
H=pd.DataFrame(out).sort_values('t').reset_index(drop=True)
H['fecha']=[ (dt.date(1970,1,1)+dt.timedelta(days=int(d))).isoformat() for d in H.dia]
days=sorted(H.dia.unique()); print('días',len(days),H.fecha.min(),'→',H.fecha.max(),'| apuestas',len(H),'| %.0f/día'%(len(H)/len(days)),'| mult medio %.2f'%H.mult.mean())
print('unidades planas/día %.1f | ROI por unidad %+.1f %%'%((H.mult*np.where(H.y==1,H.price-1,-1)).groupby(H.dia).sum().mean(),100*(H.mult*np.where(H.y==1,H.price-1,-1)).sum()/H.mult.sum()))
LAG=25*60*1000
from numba import njit
@njit(cache=True)
def sim(mult,price,y,j,p,f,mode,lam,cap):
    n=len(mult); cs=np.empty(n+1); cs[0]=1.0
    for i in range(n):
        b=cs[j[i]]
        if mode==0: s=mult[i]*f*b                         # fracción del saldo por unidad (compuesta)
        elif mode==1: s=mult[i]*f                         # monto fijo (fracción del saldo inicial, sin compuesta)
        else:
            kk=(p[i]*price[i]-1.0)/(price[i]-1.0); fr=lam*kk if kk>0 else 0.0
            if fr>cap: fr=cap
            s=fr*b
        cs[i+1]=cs[i]+(s*(price[i]-1.0) if y[i]==1 else -s)
    return cs
def arrs(h):
    imp=1/h.price.values; p=h.p.values.copy(); p=np.where(np.isnan(p),imp*1.05,p); ps=0.5*p+0.5*imp*0.97     # p encogida hacia el mercado
    return h.mult.values.astype(float),h.price.values.astype(float),h.y.values.astype(np.int64),ps
def jloc(h):
    t=h.t.values; return np.searchsorted(t,t-LAG,side='right').astype(np.int64)
H['jl']=0
DAYS={d:H[H.dia==d].reset_index(drop=True) for d in days}
PRE={d:(arrs(g),jloc(g)) for d,g in DAYS.items()}
def build(order,haircut=0.0,rng=None):
    ms,pr,ys,ps,js,bd=[],[],[],[],[],[]; off=0
    for d in order:
        (m,p_,y,q),j=PRE[d]
        if haircut>0: y=np.where((y==1)&(rng.random(len(y))<haircut),0,y)
        ms.append(m);pr.append(p_);ys.append(y);ps.append(q);js.append(j+off); off+=len(m); bd.append(off)
    return np.concatenate(ms),np.concatenate(pr),np.concatenate(ys),np.concatenate(ps),np.concatenate(js),np.array(bd)
def metr(cs,bd):
    pk=np.maximum.accumulate(cs); dd=(1-cs/pk).max(); e=cs[np.concatenate([[0],bd])]; dr=e[1:]/e[:-1]-1
    return cs[-1],dd,dr.min()
POL=[('escalera, 0,10 % por unidad',0,0.001,0,0),('escalera, 0,20 %',0,0.002,0,0),('escalera, 0,30 %',0,0.003,0,0),('escalera, 0,50 %',0,0.005,0,0),
     ('escalera, 0,75 %',0,0.0075,0,0),('escalera, 1,00 %',0,0.01,0,0),('escalera, 1,50 %',0,0.015,0,0),('escalera, 2,00 %',0,0.02,0,0),
     ('monto fijo 0,30 % del inicial',1,0.003,0,0),('monto fijo 0,50 % del inicial',1,0.005,0,0),
     ('Kelly 1/20 (p encogida)',2,0,0.05,0.02),('Kelly 1/10 (p encogida)',2,0,0.10,0.02),('Kelly 1/4 (p encogida)',2,0,0.25,0.02)]
N=1500; rng=np.random.default_rng(7)
hit=H.y.mean(); roi=(H.mult*np.where(H.y==1,H.price-1,-1)).sum()/H.mult.sum(); pm=H.price.mean()
def haircut_for(target):   # fracción de ganadoras que se vuelven perdedoras para que el ROI baje a `target`
    return max(0.0,1-((1+target)/pm)/hit)
print('\nventaja medida: acierto %.3f cuota media %.2f ROI/unidad %+.1f %% | recorte para ROI mitad: %.3f ; para ROI 0: %.3f'%(hit,pm,100*roi,haircut_for(roi/2),haircut_for(0)))
orders=[list(rng.choice(days,len(days))) for _ in range(N)]
res={}
for nm,mode,f,lam,cap in POL:
    row={}
    for sc,hc in (('base',0.0),('ROI/2',haircut_for(roi/2)),('ROI 0',haircut_for(0))):
        F=[];DD=[];WD=[]
        for o in orders:
            m,p_,y,q,j,bd=build(o,hc,rng); cs=sim(m,p_,y,j,q,f,mode,lam,cap); a,b,c=metr(cs,bd); F.append(a);DD.append(b);WD.append(c)
        F=np.array(F);DD=np.array(DD);WD=np.array(WD)
        row[sc]=dict(med=np.median(F),p5=np.percentile(F,5),dd50=np.median(DD),dd95=np.percentile(DD,95),p20=(DD>.20).mean(),p35=(DD>.35).mean(),pl=(F<1).mean(),wd=np.percentile(WD,5))
    res[nm]=row
print('\n== BOOTSTRAP por días (1.500 simulaciones de %d días; saldo inicial = 1,00) =='%len(days))
print(f"{'gestión':32s} | base: mediana final | p5 final | caída med | caída p95 | P(caída>20%) P(>35%) | peor día p5 || ROI/2: mediana P(caída>35%) P(pérdida) || ROI 0: P(caída>35%) P(pérdida)")
for nm,r in res.items():
    b=r['base'];h=r['ROI/2'];z=r['ROI 0']
    print(f"{nm:32s} | {b['med']:10.2f}x {b['p5']:8.2f}x {100*b['dd50']:7.1f}% {100*b['dd95']:8.1f}% {100*b['p20']:8.0f}% {100*b['p35']:6.0f}% {100*b['wd']:8.1f}% || {h['med']:7.2f}x {100*h['p35']:6.0f}% {100*h['pl']:6.0f}% || {100*z['p35']:6.0f}% {100*z['pl']:6.0f}%")
print('\n== TRAYECTORIA REAL en orden cronológico (incluye el 7/12) ==')
m,p_,y,q,j,bd=build(days)
for nm,mode,f,lam,cap in POL:
    cs=sim(m,p_,y,j,q,f,mode,lam,cap); e=cs[np.concatenate([[0],bd])]; dr=e[1:]/e[:-1]-1
    fechas=[H[H.dia==d].fecha.iloc[0] for d in days]; i7=fechas.index('2026-12-07') if '2026-12-07' in fechas else None
    pk=np.maximum.accumulate(cs); dd=(1-cs/pk)
    # caída máxima dentro de 6-9/12
    sel=np.concatenate([[False],np.isin(np.repeat(np.arange(len(bd)),np.diff(np.concatenate([[0],bd]))),[k for k,fch in enumerate(fechas) if '2026-12-06'<=fch<='2026-12-09'])])
    print(f"{nm:32s} final {cs[-1]:7.2f}x | caída máx {100*dd.max():5.1f}% | peor día {100*dr.min():+5.1f}% | día 7/12 {100*dr[i7]:+6.1f}% | caída máx 6–9/12 {100*dd[sel].max():5.1f}% | días positivos {100*(dr>0).mean():.0f}%")
H.to_pickle(D+'herr_bets22.pkl')

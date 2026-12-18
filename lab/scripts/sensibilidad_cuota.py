"""Si la casa paga menos (misma línea, cuota más baja): ROI, acierto, Sharpe, caída; y defensas (filtrar por EV con la cuota real, cuota mínima)."""
import sys,numpy as np,pandas as pd
sys.path.insert(0,'src')
from vectiq.signals import herramienta as HE
D='/home/claude/data/'
M=pd.read_pickle(D+'op_scored2.pkl').sort_values('t').reset_index(drop=True); ini=M.ini.fillna(0)==1
x=M[~(ini&M.st.isin(['st5','st3']))]; x=x[x.p_azul.isna()|(x.p_azul>=HE.THETA)]
taken={}; out=[]
for r in x.itertuples():
    l=taken.setdefault(r.gid,[])
    if not l: l.append(r)
    elif len(l)<2 and r.st!=l[0].st and (pd.isna(r.p_azul) or pd.isna(l[0].p_azul) or r.p_azul>=l[0].p_azul): l.append(r)
for g,l in taken.items():
    tot=0
    for i,r in enumerate(l):
        mult=HE.tier_of(r.p_azul)[2] if pd.notna(r.p_azul) else 1.0; mult=min(mult,HE.CAP_MATCH-tot); tot+=mult
        if mult>0: out.append(dict(t=r.t,gid=g,st=r.st,mult=mult,price=r.price,y=int(r.y),p=r.p_azul,dia=int(r.dia)))
H=pd.DataFrame(out).sort_values('t').reset_index(drop=True)
print('apuestas',len(H),'| cuota media %.2f | por regla:'%H.price.mean(),H.groupby('st').price.agg(['size','mean']).round(2).to_dict('index'))
def met(h,price):
    r=np.where(h.y.values==1,price-1,-1.0); m=h.mult.values; m=m/m.mean(); u=m*r; d=pd.Series(u).groupby(h.dia.values).sum()
    eq=np.cumsum(u); pk=np.maximum.accumulate(np.concatenate([[0],eq]))[1:]; dd=pk-eq; tt=h.t.values/3.6e6; cur=mx=0
    for i in range(1,len(tt)):
        cur=cur+tt[i]-tt[i-1] if dd[i]>1e-9 else 0; mx=max(mx,cur)
    return dict(n=len(h)/h.dia.nunique(),hit=100*h.y.mean(),roi=100*u.sum()/m.sum(),ud=d.mean(),sh=d.mean()/d.std(),dd=dd.max(),lag=mx,worst=d.min(),pos=100*(d>0).mean())
def pr(nm,k): print(f"{nm:46s} {k['n']:4.0f}/d acierto {k['hit']:4.1f}% ROI {k['roi']:+5.1f}% u/d {k['ud']:+5.1f} Sh {k['sh']:4.2f} caída {k['dd']:4.1f}u laguna {k['lag']:4.1f}h peor día {k['worst']:+5.1f} días+ {k['pos']:.0f}%")
print('\n== A. La casa paga MENOS en TODAS las apuestas (misma línea; cuota − d) ==')
for d in (0,.05,.10,.15,.20,.30): pr(f'cuota −{d:.2f} (2.18 → {2.18-d:.2f})',met(H,H.price.values-d))
print('\n== B. Solo el PREPARTIDO (ST0) paga menos; ST3/ST5 igual ==')
for d in (.06,.12,.20): pr(f'solo ST0 −{d:.2f}',met(H,np.where(H.st=='st0',H.price.values-d,H.price.values)))
print('\n== C. Defensa 1: la CUOTA MÍNIMA de la alerta (no tomar por debajo de ceil(1,08/p)) con cuota −0,12 en todo ==')
fl=np.array([HE.floor_price(p) if pd.notna(p) else np.nan for p in H.p]); newp=H.price.values-0.12
keep=np.where(np.isnan(fl),True,newp>=fl)
print('  con cuota −0,12: %.0f%% de las alertas quedan por debajo de su mínima (no se tomarían)'%(100*(~keep).mean()))
pr('  sin defensa',met(H,newp)); pr('  tomando solo si cuota >= mínima',met(H[keep],newp[keep]))
print('\n== D. Defensa 2: exigir EV mínimo con la cuota REAL (p·cuota−1 ≥ τ) ==')
for d in (.12,.25):
    newp=H.price.values-d; ev=np.where(H.p.notna(),H.p.values*newp-1,0.08)
    pr(f'  cuota −{d:.2f} sin filtro',met(H,newp))
    for tau in (0.03,0.06,0.10): k=ev>=tau; pr(f'  cuota −{d:.2f}, solo EV>={tau:.2f}',met(H[k],newp[k]))
print('\n== E. Punto de quiebre: cuota media a la que el ROI se vuelve 0 con el acierto actual ==')
hit=H.y.mean(); print('  acierto %.3f → equilibrio en cuota %.3f (hoy %.2f): colchón de %.2f de cuota (%.0f%%)'%(hit,1/hit,H.price.mean(),H.price.mean()-1/hit,100*(1-1/hit/H.price.mean())))
H.to_pickle(D+'herr_bets22_st.pkl')

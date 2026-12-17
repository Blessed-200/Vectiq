"""Herramienta única (ST como generadoras + juez azul causal + sin set iniciado + tope 2 + 2ª si el puntaje no baja) y estudio de STAKE."""
import numpy as np,pandas as pd
D='/home/claude/data/'
M=pd.read_pickle(D+'op_scored2.pkl').sort_values('t').reset_index(drop=True)
ini=M.ini.fillna(0)==1
def herramienta(q=0.25,excl=('st5',),rule2=True,maxn=2):
    out=[]
    for w in (1,2):
        prev=M[(M.semn<w)&M.p_azul.notna()].p_azul; th=prev.quantile(q) if q>0 else -1
        x=M[(M.semn==w)&~(ini&M.st.isin(excl))]
        x=x[x.p_azul.isna()|(x.p_azul>=th)]
        taken={}
        for r in x.itertuples():
            lst=taken.setdefault(r.gid,[])
            if not lst: lst.append(r)
            elif len(lst)<maxn:
                f=lst[0]
                ok=(not rule2) or (pd.isna(r.p_azul) or pd.isna(f.p_azul) or r.p_azul>=f.p_azul)
                if ok and r.st!=f.st: lst.append(r)
        for g,l in taken.items():
            for i,r in enumerate(l): out.append(dict(t=r.t,gid=g,n=i+1,st=r.st,price=r.price,y=r.y,u=r.u,p=r.p_azul,dia=r.dia,semn=r.semn))
    return pd.DataFrame(out).sort_values('t').reset_index(drop=True)
def met(x,stake=None):
    x=x.copy(); st=np.ones(len(x)) if stake is None else np.asarray(stake,float); st=st/st.mean()   # misma apuesta media = 1u
    u=x.u.values*st; x['uu']=u; s=x.groupby('dia').uu.sum(); eq=np.cumsum(u); pk=np.maximum.accumulate(np.concatenate([[0],eq]))[1:]; dd=pk-eq
    tt=x.t.values/3.6e6; cur=mx=0
    for i in range(1,len(tt)):
        cur=cur+tt[i]-tt[i-1] if dd[i]>1e-9 else 0; mx=max(mx,cur)
    return dict(n=len(x)/x.dia.nunique(),roi=100*u.sum()/st.sum(),ud=s.mean(),sh=s.mean()/s.std(),dd=dd.max(),ddd=dd.max()/s.mean(),lag=mx,peor=s.min())
def pr(nm,m): print(f"{nm:44s} {m['n']:4.0f}/d ROI {m['roi']:+5.1f}% u/d {m['ud']:+5.1f} Sh {m['sh']:4.2f} caída {m['dd']:4.1f}u ({m['ddd']:.2f}d) laguna {m['lag']:4.1f}h peor {m['peor']:+.1f}")
print('== A. Definir el juez causal (un solo corte de puntaje de semanas previas) ==')
for q in (0,.1,.2,.25,.3,.4,.5):
    pr(f'corte = cuantil {int(q*100)} de semanas previas',met(herramienta(q)))
print('\n== B. Variantes de reglas (corte q25) ==')
pr('sin tope ni regla 2ª (todas, ST5 ini fuera)',met(herramienta(.25,rule2=False,maxn=9)))
pr('tope 2, 2ª sin condición de puntaje',met(herramienta(.25,rule2=False)))
pr('tope 2, 2ª solo si puntaje no baja (DEF.)',met(herramienta(.25)))
pr('tope 2 + ST3 también sin set iniciado',met(herramienta(.25,excl=('st5','st3'))))
pr('solo 1ª alerta por partido',met(herramienta(.25,maxn=1)))
H=herramienta(.25,excl=('st5','st3'))
print('\n== C. STAKE (misma apuesta media = 1u para comparar; base: tope 2 + ST3 y ST5 sin set iniciado) ==')
p=H.p.fillna(H.p.median()); imp=1/H.price
pr('plano 1u para todas',met(H))
lad=np.select([p>=.60,p>=.58,p>=.54],[2,1.5,1],0.5); pr('escalera A+/A/B/C x2/1.5/1/0.5',met(H,lad))
for lam in (.25,.5,1.0):
    kel=np.clip((p*H.price-1)/(H.price-1),0.0,None); pr(f'Kelly x{lam} con p del modelo',met(H,np.clip(lam*kel,0.02,None)))
for lam in (.25,):
    pc=0.5*p+0.5*imp; kel=np.clip((pc*H.price-1)/(H.price-1),0.0,None); pr(f'Kelly x{lam} con p encogida a la casa 50/50',met(H,np.clip(lam*kel,0.02,None)))
lin=np.clip((p-0.46)/0.10,0.3,2.5); pr('lineal en puntaje (0,3 en p=.49 → 2,5 en p≥.71)',met(H,lin))
for m2 in (0.5,1.0,1.5,2.0):
    s=np.where(H.n==2,m2,1.0); pr(f'plano, 2ª alerta x{m2} de la 1ª',met(H,s))
for m2 in (1.0,1.5,2.0):
    s=lad*np.where(H.n==2,m2,1.0); pr(f'escalera + 2ª alerta x{m2}',met(H,s))
print('\n== D. 2ª alerta: ¿cuánto vale según el puntaje que trae y la 1ª? ==')
f=H[H.n==1].set_index('gid'); s2=H[H.n==2].set_index('gid'); j=s2.join(f,rsuffix='1',how='inner')
j['dp']=j.p-j.p1; print('pares',len(j),'| ambas ganan %.3f | ambas pierden %.3f | solo 2ª gana %.3f | solo 1ª gana %.3f'%(((j.y==1)&(j.y1==1)).mean(),((j.y==0)&(j.y1==0)).mean(),((j.y==1)&(j.y1==0)).mean(),((j.y==0)&(j.y1==1)).mean()))
print(j.groupby(pd.cut(j.p,[0,.52,.56,.60,1]),observed=True).agg(n=('y','size'),acierto2=('y','mean'),roi2=('u','mean'),acierto1=('y1','mean')).round(3).to_string())
H.to_pickle(D+'herr_bets.pkl')

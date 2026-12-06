import pandas as pd, numpy as np, warnings; warnings.filterwarnings('ignore')
T=pd.read_pickle('T.pkl'); T['u']=np.where(T.y==1,T.cuota-1,-1.0)
def rungs(s):
    try: return sorted([tuple(map(float,x.split('/'))) for x in s.split('|')])
    except Exception: return []
R=[]
for r in T.itertuples():
    if r.ns>2 or pd.isna(r.total_final) or r.lado!='under': continue
    esc=getattr(r,f'escalera_k{r.ns}'); rg=rungs(esc if isinstance(esc,str) else '')
    ls=np.array([x[0] for x in rg]) if rg else np.array([])
    if len(ls)<2 or min(abs(ls-r.linea))>0.01: continue
    i=int(np.argmin(abs(ls-r.linea)))
    if i==0: continue
    l0,o0,u0=rg[i]; l1,o1,u1=rg[i-1]
    R.append(dict(g=r.game_id,e=r.estrategia,tipo=r.tipo,dia=r.dia_cuba,linea0=l0,u0=u0,w0=r.total_final<l0,linea1=l1,u1=u1,w1=r.total_final<l1,d=l0-l1))
R=pd.DataFrame(R); R['r0']=np.where(R.w0,R.u0-1,-1.0); R['r1']=np.where(R.w1,R.u1-1,-1.0)
rng=np.random.default_rng(3)
def cl(x,B=500):
    s=x.groupby(R.loc[x.index,'g']).agg(['sum','count']); n=len(s); ix=rng.integers(0,n,(B,n)); return np.percentile(s['sum'].values[ix].sum(1)/s['count'].values[ix].sum(1),[2.5,97.5])*100
print('Under en el MISMO partido: línea del boleto (0) vs un escalón MÁS BAJO (-1, menos línea, más cuota). Solo boletos con escalón inferior disponible.')
for lab,m in (('ST3',R.e=='ST3'),('ST5',R.e=='ST5'),('ST0',R.e=='ST0'),('ST (3)',R.tipo=='real'),('R sombra',R.tipo=='sombra'),('TODO',R.e!='')):
    x=R[m]; dlt=x.r1-x.r0; lo,hi=cl(dlt)
    print(f'{lab:9s} n={len(x):4d} | boleto: acierto {100*x.w0.mean():4.1f} ROI {100*x.r0.mean():+5.1f} cuota {x.u0.mean():.2f} | escalón -1: acierto {100*x.w1.mean():4.1f} ROI {100*x.r1.mean():+5.1f} cuota {x.u1.mean():.2f} (línea {x.d.mean():.1f} menos) | dif ROI {100*dlt.mean():+5.1f} [{lo:+5.1f},{hi:+5.1f}]')
x=R[R.tipo=='real']; x['sem']=pd.to_datetime(x.dia).dt.isocalendar().week
print('por semana (ST): dif ROI escalón -1 menos boleto:',x.groupby('sem').apply(lambda y: (round(100*(y.r1-y.r0).mean(),1),len(y))).to_dict())

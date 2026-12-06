import pandas as pd, numpy as np
pd.set_option('display.width',220)
T=pd.read_pickle('T.pkl'); T['u']=np.where(T.y==1,T.cuota-1,-1.0)
T['sem']=pd.cut(T.dia,pd.to_datetime(['2026-10-30','2026-11-10','2026-11-17','2026-11-24','2026-12-01','2026-12-07']),labels=['03-09/11','10-16/11','17-23/11','24-30/11','01-05/12'])
ST=T[T.tipo=='real']; R=T[T.tipo=='sombra']
def g(x):
    n=len(x); return pd.Series({'n':n,'acierto':round(100*x.y.mean(),1) if n else np.nan,'ROI':round(100*x.u.mean(),1) if n else np.nan})
filt={'recorte k1-k0<=-2 (ns>=1)':lambda d:(d.ns>=1)&(d.mov1<=-2),'cerca del centro |x|<2':lambda d:d.x_centro.abs()<2,'x_centro>=-2 (linea no muy bajo centro)':lambda d:d.x_centro>=-2,'conc_prev>=2':lambda d:d.conc_prev>=2,'jugador flojo pl_min<=-8':lambda d:d.pl_min<=-8}
for nm,f in filt.items():
    print('\n##',nm)
    for lab,D in (('ST',ST),('R',R)):
        a=D[f(D)]; b=D[~f(D)]
        print(lab,'CON filtro:',g(a).to_dict(),'| SIN:',g(b).to_dict())
    print('por semana ST (con / sin):'); print(pd.concat([ST[f(ST)].groupby('sem',observed=True).apply(g)[['n','ROI']].add_prefix('con_'),ST[~f(ST)].groupby('sem',observed=True).apply(g)[['n','ROI']].add_prefix('sin_')],axis=1).to_string())
    print('por estrategia ST (con/sin ROI):', {e:(round(100*ST[(ST.estrategia==e)&f(ST)].u.mean(),1),int((f(ST)&(ST.estrategia==e)).sum()),round(100*ST[(ST.estrategia==e)&~f(ST)].u.mean(),1)) for e in ('ST0','ST3','ST5')})

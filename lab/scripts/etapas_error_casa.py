"""Error de la casa por etapa del partido (universo de candidatas): acierto real vs probabilidad implícita (sin margen), ROI de apostar todo."""
import pandas as pd,numpy as np
d=pd.read_pickle('/home/claude/data/d.pkl')
print('filas',len(d),'partidos',d.gid.nunique(),'k:',sorted(d.k.unique()),'pl rango',d.pl.min(),d.pl.max())
d['u']=np.where(d.y==1,d.price-1,-1.0)
d['ini']=0  # CORREGIDO 17/12: 'pl' NO es set iniciado (es un nivel de jugador); el universo d solo tiene los 4 descansos k=0..3
# una fila por (partido, etapa, set iniciado, lado, línea): la primera vista
f=d.sort_values('t').drop_duplicates(['gid','k','ini','side','line'])
def tab(x,by):
    g=x.groupby(by).agg(n=('y','size'),partidos=('gid','nunique'),imp=('imp','mean'),acierto=('y','mean'),roi=('u','mean'),cuota=('price','mean'))
    g['error_pp']=100*(g.acierto-g.imp); g['se_pp']=100*np.sqrt(x.groupby(by).y.var()/x.groupby(by).gid.nunique())  # error estándar aprox. por partidos
    return g.round(3)
print('\n== Under, por etapa k (sets completos) y set iniciado ==')
print(tab(f[f.side=='under'],['k','ini']).to_string())
print('\n== Over ==')
print(tab(f[f.side=='over'],['k','ini']).to_string())
# error vs imp: por tramo de imp dentro de cada etapa (under)
u=f[f.side=='under'].copy()
for k in sorted(u.k.unique()):
    x=u[(u.k==k)&(u.ini==0)]
    if len(x)<2000: continue
    print(f'\n== Under etapa {k} en el descanso: acierto vs imp por tramo de imp ==')
    print(tab(x,pd.qcut(x.imp,5,duplicates='drop')).to_string())

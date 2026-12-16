"""Universo (cuantos partidos/dia, cuantas ganadoras 'siempre') + pruebas de racimos (ganadas agrupadas por bloque horario, liga-hora, dia) y perfil horario."""
import numpy as np,pandas as pd
D=pd.read_pickle('/home/claude/data/pd_D.pkl'); B=pd.read_pickle('/home/claude/data/c1_picks.pkl'); O=pd.read_pickle('/home/claude/data/op_ref.pkl')
D=D[D.centre.notna()].copy(); D['bajo']=(D.fin<D.centre).astype(int)
D['dia']=D.day-D.day.min()
print('== UNIVERSO (partidos completos con línea prepartido) ==')
g=D.groupby('day').agg(n=('gid','size'),bajo=('bajo','mean')); g=g[g.n>300]
print(f'partidos por día: mediana {g.n.median():.0f}, rango {g.n.min()}–{g.n.max()} ({len(g)} días completos)')
print(f'partidos que terminan BAJO la línea central de la casa: media {100*D.bajo.mean():.1f}% | por día: mín {100*g.bajo.min():.0f}% máx {100*g.bajo.max():.0f}% (ruido binomial esperado ±{100*1.96*np.sqrt(.25/g.n.median()):.1f}pp)')
print('por liga:',D.groupby('league').bajo.agg(['size','mean']).query('size>800').round(3).to_dict()['mean'])
# ¿elige la azul mejor que el azar, independientemente del precio?  compara tasa 'bajo centro' en partidos elegidos vs no elegidos (mismos dias)
picked=set(B.gid); op=set(O.gid)
D['azul']=D.gid.isin(picked); D['oper']=D.gid.isin(op)
W=D[D.day.isin(B.day.map(lambda x:x)) ] if False else D[(D.start>=B.t.min())&(D.start<=B.t.max())]
for nm in ('azul','oper'):
    a=W[W[nm]].bajo.mean(); b=W[~W[nm]].bajo.mean(); n1=W[nm].sum(); n0=(~W[nm]).sum()
    se=np.sqrt(a*(1-a)/n1+b*(1-b)/n0)
    print(f'{nm}: elige {n1} de {len(W)} partidos ({100*n1/len(W):.0f}%); terminan bajo el centro: elegidos {100*a:.1f}% vs no elegidos {100*b:.1f}% (dif {100*(a-b):+.1f} ±{196*se:.1f}pp)')
# ganadoras que perdemos: partidos 'bajo centro' no elegidos por azul/operacion
for nm in ('azul','oper'):
    tot=W.bajo.sum(); got=W[W[nm]].bajo.sum(); print(f'{nm}: de {tot} partidos que terminaron bajo el centro captura {got} ({100*got/tot:.0f}%); pierde {tot-got}')
print('\n== RACIMOS: ¿las ganadas vienen agrupadas más de lo que da el azar? (razón de varianza; 1 = independientes) ==')
rs=np.random.default_rng(0)
def razon(df,key,ycol='y'):
    r=df[ycol]-df[ycol].mean(); s=r.groupby(key).sum(); v=df[ycol].mean()*(1-df[ycol].mean())*len(df)
    return (s**2).sum()/v
def prueba(df,nm,keys):
    d1=df.drop_duplicates('gid') if 'gid' in df else df   # una apuesta por partido
    for kn,kf in keys.items():
        key=kf(d1); obs=razon(d1,key); null=[]
        yy=d1.y.values.copy()
        for _ in range(300):
            rs.shuffle(yy); x=d1.assign(y=yy); null.append(razon(x,key))
        print(f'  {nm:10s} bloque {kn:14s} razón {obs:5.2f} | azar {np.mean(null):.2f} (p95 {np.percentile(null,95):.2f}) → {"RACIMO" if obs>np.percentile(null,99) else "sin racimo"}')
for df,nm in ((B.assign(y=B.y.astype(int)),'azul'),(O.assign(y=O.y),'operación')):
    df=df.copy(); df['h']=df.t//3.6e6; df['m30']=df.t//1.8e6; df['m120']=df.t//7.2e6
    if 'league' not in df: df['league']='x'
    prueba(df,nm,{'30 min':lambda d:d.m30,'60 min':lambda d:d.h,'120 min':lambda d:d.m120,'día':lambda d:d.day})
# la operacion no tiene liga en op_ref; perfil horario con SE por dia
print('\n== PERFIL POR HORA CUBA (unidades por apuesta, error por día) ==')
for df,nm in ((O,'operación'),(B,'azul')):
    df=df.copy(); df['hc']=((df.t/3.6e6-5)%24).astype(int)
    r=[]
    for h,x in df.groupby('hc'):
        dm=x.groupby('day').u.mean(); r.append((h,len(x),100*x.u.mean(),100*1.96*dm.std()/np.sqrt(max(len(dm),2))))
    R=pd.DataFrame(r,columns=['hora','n','ROI%','±95%']); R['n']=R.n.astype(int)
    # prueba conjunta: dispersión entre horas vs ruido
    z=((R['ROI%']/ (R['±95%']/1.96))**2).sum()-0  # chi2 contra 0 no es lo relevante; usar contra la media
    mu=df.u.mean()*100; chi=(((R['ROI%']-mu)/(R['±95%']/1.96))**2).sum()
    print(nm,'| chi² de diferencias entre horas =',round(chi,1),'con 23 gl (p95 = 35.2)'); print(R.round(1).T.to_string(header=False))

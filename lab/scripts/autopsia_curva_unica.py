"""(1) Autopsia de las lagunas mas largas (operacion, azul, combinada) y (2) curva unica: sin duplicar partido, pesos fijados de antemano por edge/varianza."""
import numpy as np,pandas as pd
O=pd.read_pickle('/home/claude/data/op_ref.pkl'); B=pd.read_pickle('/home/claude/data/c1_picks.pkl')
t0,t1=B.t.min(),B.t.max(); O=O[(O.t>=t0)&(O.t<=t1)].copy()
cu=lambda ms:(pd.to_datetime(ms,unit='ms')-pd.Timedelta(hours=5)).strftime('%d/%m %H:%M')
def lagunas(d,top=3):
    d=d.sort_values('t').reset_index(drop=True); eq=d.u.cumsum().values; pk=np.maximum.accumulate(np.concatenate([[0],eq]))[1:]
    out=[];i=0;n=len(d)
    while i<n:
        if pk[i]-eq[i]>1e-9:
            j=i
            while j<n and pk[j]-eq[j]>1e-9: j+=1
            s=max(i-1,0); depth=(pk[i:j]-eq[i:j]).max()
            out.append((d.t[s],d.t[min(j,n-1)],(d.t[min(j,n-1)]-d.t[s])/3.6e6,depth,j-s,d.iloc[s:j].y.mean())); i=j
        else: i+=1
    L=pd.DataFrame(out,columns=['t_ini','t_fin','horas','prof_u','apuestas','acierto'])
    return L.sort_values('horas',ascending=False).head(top)
for nm,d in (('OPERACIÓN',O),('AZUL',B)):
    L=lagunas(d); mu=d.y.mean(); rate=len(d)/((d.t.max()-d.t.min())/3.6e6)
    print(f'\n== {nm}: 3 lagunas más largas (hora Cuba) | media global acierto {100*mu:.1f}%, {rate:.1f} apuestas/h ==')
    for r in L.itertuples():
        print(f'  {cu(r.t_ini)} → {cu(r.t_fin)} | {r.horas:5.1f} h | profundidad {r.prof_u:5.1f}u | {r.apuestas:4d} apuestas ({r.apuestas/r.horas:4.1f}/h) | acierto dentro {100*r.acierto:.1f}%')
# huecos de actividad: horas sin ninguna apuesta (operación)
x=O.sort_values('t').t.values; gaps=np.diff(x)/3.6e6; k=np.argsort(-gaps)[:4]
print('\nmayores huecos sin ninguna apuesta de la operación:',[(cu(x[i]),round(gaps[i],1)) for i in k])
print('\n== CURVA ÚNICA: partidos sin duplicar (si azul y operación apuestan el mismo partido y lado, cuenta UNA vez) ==')
B2=B[['gid','t','side','line','price','y','u']].copy(); B2['src']='b'
O2=O[['gid','t','side','line','price','y','u']].copy(); O2['src']='o'
def curva(w_b,w_o,nm,dedup=True):
    X=pd.concat([B2.assign(w=w_b),O2.assign(w=w_o)]).sort_values('t')
    if dedup:
        # una apuesta por partido y lado: se conserva la mas temprana; si coincide, pesa el mayor de los dos pesos
        mw=X.groupby(['gid','side']).w.transform('max'); X=X.assign(w=mw).drop_duplicates(['gid','side'])
    X['uw']=X.u*X.w; X['dia']=((X.t/1000-11*3600)//86400).astype(int)
    s=X.groupby('dia').uw.sum(); sr=s.mean()/s.std()
    eq=X.uw.cumsum().values; pk=np.maximum.accumulate(np.concatenate([[0],eq]))[1:]; dd=pk-eq
    tt=X.t.values/3.6e6; cur=mx=0
    for i in range(1,len(tt)):
        cur=cur+tt[i]-tt[i-1] if dd[i]>1e-9 else 0; mx=max(mx,cur)
    # sesiones de 60 min, entradas cada 10 min
    t=X.t.values/6e4; u=X.uw.values; r=[]
    for st in np.arange(t.min(),t.max()-60,10):
        m=(t>=st)&(t<st+60); 
        if m.any(): r.append(u[m].sum())
    r=np.array(r); stake=X.w.sum()
    print(f'{nm:34s} apuestas {len(X):5d} | u/día {s.mean():+6.1f} | ROI por unidad apostada {100*X.uw.sum()/stake:+5.1f}% | Sharpe diario {sr:4.2f} | caída máx {dd.max():5.1f}u ({dd.max()/s.mean():.2f} días de ganancia) | laguna más larga {mx:4.1f} h | P(sesión 60 min >0) {100*(r>0).mean():.0f}%')
curva(0,1,'solo operación (1u)',False); curva(1,0,'solo azul (1u)',False)
curva(1,1,'operación + azul, duplicados SÍ',False); curva(1,1,'operación + azul, sin duplicar')
curva(2,1,'sin duplicar, azul x2 (edge/varianza)')   # peso fijado de antemano: ROI/varianza por apuesta ~ 0.166 vs 0.103 -> ~1.6; se usa 2 por simplicidad
curva(1.5,1,'sin duplicar, azul x1.5')
n=len(set(zip(B2.gid,B2.side))&set(zip(O2.gid,O2.side))); print(f'\nmismo partido y lado en azul y operación: {n} de {len(B2)} apuestas azul ({100*n/len(B2):.0f}%)')

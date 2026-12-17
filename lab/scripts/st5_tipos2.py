"""Corrige: (1) ST5 'set ya iniciado' leyendo el marcador de la cinta (games.pkl) en el instante de la apuesta; (2) confirmacion CAUSAL (solo estrategias que ya habian alertado ANTES); (3) metricas sin esas ST5."""
import sqlite3,pickle,bisect,numpy as np,pandas as pd
G,META,FIN=pickle.load(open('/home/claude/data/games.pkl','rb'))
L='/home/claude/data/led/'; fr=[]
for s in ('st0','st3','st5'):
    d=pd.read_sql("select ts_ms t,game_id gid,sets,side,line,price,result from bets where result in ('W','L')",sqlite3.connect(L+s+'.sqlite')); d['st']=s; fr.append(d)
O=pd.concat(fr); O['y']=(O.result=='W').astype(int); O['u']=np.where(O.y==1,O.price-1,-1.0)
B=pd.read_pickle('/home/claude/data/c1_picks.pkl'); O=O[(O.t>=B.t.min())&(O.t<=B.t.max())].copy().reset_index(drop=True)
ts={g:[r[0] for r in rs] for g,rs in G.items()}
def estado(g,t):
    if g not in G: return (np.nan,np.nan)
    i=bisect.bisect_right(ts[g],t)-1
    if i<0: return (np.nan,np.nan)
    r=G[g][i]; sets=r[3]; wins=r[4]
    if not sets: return (0,0)
    enp=len(sets)>sum(wins); return (int(enp), sum(sets[-1]) if enp else 0)
est=[estado(g,t) for g,t in zip(O.gid,O.t)]; O['curso']=[e[0] for e in est]; O['pts']=[e[1] for e in est]
print('cobertura de la cinta:',round(O.curso.notna().mean(),3))
print('== (1) Por estrategia: apuesta con set YA INICIADO (≥1 punto jugado en el set) ==')
O['ini']=np.where(O.curso.isna(),np.nan,((O.curso==1)&(O.pts>=1)).astype(float))
print(O.groupby(['st','ini']).agg(n=('y','size'),acierto=('y','mean'),roi=('u','mean'),cuota=('price','mean')).round(3).to_string())
s5=O[(O.st=='st5')&(O.ini==1)]; print('\nST5 con set iniciado, por puntos ya jugados:'); print(s5.groupby(pd.cut(s5.pts,[0,1,2,4,7,30])).agg(n=('y','size'),acierto=('y','mean'),roi=('u','mean')).round(3).to_string())
print('\n== (2) Confirmación CAUSAL: nº de OTRAS estrategias (ST/azul) que ya habían alertado el mismo partido y lado ANTES de esta apuesta ==')
A=B[['gid','side','t']].assign(st='azul'); X=pd.concat([O[['gid','side','t','st']],A]); gk={k:g for k,g in X.groupby(['gid','side'])}
def previas(r):
    g=gk[(r.gid,r.side)]; return g[(g.t<r.t)&(g.st!=r.st)].st.nunique()
O['previas']=[previas(r) for r in O.itertuples()]
for st in ('st3','st5'):
    x=O[O.st==st]; print(st); print(x.groupby('previas').agg(n=('y','size'),acierto=('y','mean'),roi=('u','mean')).round(3).to_string())
M=pd.read_pickle('/home/claude/data/op_scored.pkl'); O['key']=list(zip(O.gid,O.st,O.side,O.line,O.t)); M['key']=list(zip(M.gid,M.st,M.side,M.line,M.t)); M=M.merge(O[['key','ini','previas']],on='key',how='left')
ev=M[M.semn>=1].copy(); keep=[]
for w in (1,2):
    thr=M[(M.semn<w)&M.sob&M.p_azul.notna()].p_azul.quantile(.7); x=ev[ev.semn==w]; keep.append(x[(~x.sob)|(x.p_azul>=thr)|x.p_azul.isna()])
F=pd.concat(keep)
def rep(nm,x):
    x=x.sort_values('t'); s=x.groupby('dia').u.sum(); eq=x.u.cumsum().values; pk=np.maximum.accumulate(np.concatenate([[0],eq]))[1:]; dd=pk-eq
    print(f'{nm:44s} {len(x)/len(s):4.0f}/día | acierto {100*x.y.mean():4.1f}% ROI {100*x.u.mean():+5.1f}% | u/día {s.mean():+5.1f} | Sharpe {s.mean()/s.std():4.2f} | caída {dd.max():4.1f}u ({dd.max()/s.mean():.2f} días) | peor día {s.min():+.0f}u')
q=lambda x:x[~((x.st=='st5')&(x.ini==1))]
print('\n== (3) Sin las ST5 con set iniciado =='); rep('operación completa',ev); rep('operación sin ST5 set iniciado',q(ev)); rep('filtrada',F); rep('filtrada sin ST5 set iniciado',q(F))

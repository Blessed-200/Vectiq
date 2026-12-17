"""(1) ST5: alertas al descanso vs con el set ya iniciado; (2) apuestas por partido en la operacion; (3) ¿coincidir varias estrategias confirma?; (4) filtrada sin las ST5 'set iniciado'."""
import sqlite3,numpy as np,pandas as pd
L='/home/claude/data/led/'; fr=[]
for s in ('st0','st3','st5'):
    d=pd.read_sql("select id,ts_ms t,game_id gid,sets,side,line,price,result from bets where result in ('W','L')",sqlite3.connect(L+s+'.sqlite')); d['st']=s; fr.append(d)
O=pd.concat(fr); O['y']=(O.result=='W').astype(int); O['u']=np.where(O.y==1,O.price-1,-1.0)
B=pd.read_pickle('/home/claude/data/c1_picks.pkl'); O=O[(O.t>=B.t.min())&(O.t<=B.t.max())].copy()
def en_curso(sets):
    if not isinstance(sets,str) or sets=='': return False
    a,b=map(int,sets.split(';')[-1].split('-')); return not (max(a,b)>=11 and abs(a-b)>=2)
O['curso']=[en_curso(x) for x in O.sets]
O['pts_set']=[sum(map(int,x.split(';')[-1].split('-'))) if isinstance(x,str) and x!='' else 0 for x in O.sets]
print('== (1) Por estrategia: alerta con el set YA INICIADO (marcador del set en curso) vs al descanso/prepartido ==')
g=O.groupby(['st','curso']).agg(n=('y','size'),acierto=('y','mean'),roi=('u','mean'),cuota=('price','mean'),pts_prom=('pts_set','mean')); print(g.round(3).to_string())
s5=O[(O.st=='st5')]; print('\nST5 con set iniciado por puntos ya jugados en ese set:'); 
print(s5[s5.curso].groupby(pd.cut(s5[s5.curso].pts_set,[0,2,4,8,30])).agg(n=('y','size'),acierto=('y','mean'),roi=('u','mean')).round(3).to_string())
print('\n== (2) Apuestas por partido en la operación ==')
n=O.groupby('gid').size(); print('apuestas por partido (media): %.2f | partidos con 1 / 2 / 3+ apuestas: %.0f%% / %.0f%% / %.0f%%'%(n.mean(),100*(n==1).mean(),100*(n==2).mean(),100*(n>=3).mean()))
print('\n== (3) ¿Cuando varias estrategias apuestan el MISMO partido y lado, rinde más? (cuenta ST0/ST3/ST5 + azul) ==')
k=O.groupby(['gid','side']).st.nunique().rename('nst'); ba=set(zip(B.gid,B.side))
O=O.join(k,on=['gid','side']); O['azul']=[(g,s) in ba for g,s in zip(O.gid,O.side)]; O['coinc']=O.nst+O.azul.astype(int)
print(O.groupby('coinc').agg(apuestas=('y','size'),acierto=('y','mean'),roi=('u','mean')).round(3).to_string())
print('\n== (4) Operación y filtrada si se quitan las ST5 con el set iniciado ==')
M=pd.read_pickle('/home/claude/data/op_scored.pkl'); M=M.merge(O[['id','st','curso']].rename(columns={'id':'id2'}),how='left',left_on=['gid','st','line','side'],right_on=['gid','st','line','side'],suffixes=('','_x')) if False else M
O['key']=list(zip(O.gid,O.st,O.side,O.line,O.t)); M['key']=list(zip(M.gid,M.st,M.side,M.line,M.t)); M=M.merge(O[['key','curso']],on='key',how='left')
ev=M[M.semn>=1].copy(); keep=[]
for w in (1,2):
    thr=M[(M.semn<w)&M.sob&M.p_azul.notna()].p_azul.quantile(.7); x=ev[ev.semn==w]; keep.append(x[(~x.sob)|(x.p_azul>=thr)|x.p_azul.isna()])
F=pd.concat(keep)
def rep(nm,x):
    x=x.sort_values('t'); s=x.groupby('dia').u.sum(); eq=x.u.cumsum().values; pk=np.maximum.accumulate(np.concatenate([[0],eq]))[1:]; dd=pk-eq
    print(f'{nm:46s} {len(x)/len(s):4.0f}/día | acierto {100*x.y.mean():4.1f}% ROI {100*x.u.mean():+5.1f}% | u/día {s.mean():+5.1f} | Sharpe {s.mean()/s.std():4.2f} | caída {dd.max():4.1f}u ({dd.max()/s.mean():.2f} días) | peor día {s.min():+.0f}u')
quitar=lambda x:x[~((x.st=='st5')&(x.curso==True))]
rep('operación completa',ev); rep('operación sin ST5 con set iniciado',quitar(ev)); rep('filtrada',F); rep('filtrada sin ST5 con set iniciado',quitar(F))
print('\nST5 con set iniciado dentro de ev:',int(((ev.st=='st5')&(ev.curso==True)).sum()),'de',int((ev.st=='st5').sum()),'apuestas ST5 | sin puntaje azul entre ellas: %.0f%%'%(100*ev[(ev.st=='st5')&(ev.curso==True)].p_azul.isna().mean()))

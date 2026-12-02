import sqlite3, numpy as np, pandas as pd
b=pd.read_pickle('an6/sombra.pkl')
print('src:',b.groupby(['src','result'],dropna=False).size().to_dict())
# 1) coherencia interna: recalcular el resultado a partir de final_total, línea y lado
s=b[b.result.isin(['W','L'])].copy()
win=np.where(s.side=='under',s.final_total<s.line,s.final_total>s.line)
print('recálculo W/L distinto del registrado:',int((win!=(s.result=='W')).sum()),'de',len(s),'| empates exactos línea=final:',int((s.final_total==s.line).sum()))
# 2) finales independientes: calibra.sqlite (mkt.final)
cal=pd.read_sql("select game_id,max(final) f from mkt where final is not null group by game_id",sqlite3.connect('led6/calibra.sqlite')).set_index('game_id').f
s['f2']=s.game_id.map(cal); k=s.dropna(subset=['f2'])
print('con final en calibra:',len(k),'de',len(s),'| finales distintos:',int((k.f2!=k.final_total).sum()))
# 3) tipo de apuesta: etapa y línea respecto al centro
g=pd.read_sql("select game_id,centre from games",sqlite3.connect('led6/sombra.sqlite')).set_index('game_id').centre
s['centre']=s.game_id.map(g); s['off']=s.line-s.centre
print(s.groupby('rule').agg(k_med=('k','median'),off_med=('off','median'),precio=('price','mean')).round(2).T.to_string())
# 4) solape con alertas reales
c3=sqlite3.connect('led6/st3.sqlite'); al=pd.read_sql("select game_id,kind,ts_ms from alerts where kind in ('bet','st5','st0')",c3)
al['kind']=al.kind.map({'bet':'ST3','st5':'ST5','st0':'ST0'})
first=al.groupby('game_id').ts_ms.min(); anyk=al.groupby('game_id').kind.apply(lambda x:'+'.join(sorted(set(x))))
b['real']=b.game_id.map(anyk); b['real_t']=b.game_id.map(first)
b['dt_s']=(b.ts_ms-b.real_t)/1000
rows=[]
for r,g in b[b.result.isin(['W','L'])].groupby('rule'):
    ov=g[g.real.notna()]; no=g[g.real.isna()]
    near=ov[ov.dt_s.abs()<=600]
    rows.append((r,len(g),len(ov),len(ov)/len(g)*100,len(near)/len(g)*100,ov.u.mean()*100 if len(ov) else np.nan,no.u.mean()*100 if len(no) else np.nan,len(no)))
print(pd.DataFrame(rows,columns=['regla','liq','con_alerta_real','%solape','%alerta_±10min','ROI_solapadas','ROI_sin_alerta_real','n_sin']).round(1).to_string(index=False))
# 5) partidos de sombra frente a partidos con alertas reales
allg=b[b.result.isin(['W','L'])].drop_duplicates('game_id')
print('partidos distintos en sombra:',allg.game_id.nunique(),'| con alguna alerta real:',int(allg.real.notna().sum()))
b.to_pickle('an6/sombra2.pkl')

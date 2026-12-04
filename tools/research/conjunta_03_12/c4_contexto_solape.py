import numpy as np, pandas as pd
pd.set_option('display.width',250)
b=pd.read_pickle('b.pkl'); real=pd.read_pickle('real.pkl')
l=b[b.result.isin(['W','L'])].copy().sort_values('ts_ms').reset_index(drop=True)
# alertas reales: primer ts por partido (alerta emitida = bet del libro con alerta; ts del libro)
rt=real.groupby('game_id').ts_ms.min()
l['real_t']=l.game_id.map(rt); l['real_antes']=l.real_t.notna()&(l.real_t<=l.ts_ms+60_000); l['real_alguna']=l.real_t.notna()
# reglas previas en el mismo partido y lado (otras reglas disparadas antes o a la vez)
def prev(i,r):
    g=l[(l.game_id==r.game_id)&(l.side==r.side)&(l.rule!=r.rule)&(l.ts_ms<=r.ts_ms+60_000)]
    return g.rule.nunique()
l['n_otras']=[prev(i,r) for i,r in l.iterrows()]
l['ctx']=np.where(l.real_antes,'con alerta real ya emitida',np.where(l.real_alguna,'alerta real llega después','sin alerta real en el partido'))
print('ROI de las apuestas de sombra según contexto (todas las reglas, 1 apuesta por regla)')
print(l.groupby('ctx').u.agg(n='size',roi=lambda x:x.mean()*100,hit=lambda x:(x>0).mean()*100).round(1))
print('\nPor nº de OTRAS reglas ya disparadas en el partido y lado')
print(l.groupby(l.n_otras.clip(upper=4)).u.agg(n='size',roi=lambda x:x.mean()*100,hit=lambda x:(x>0).mean()*100).round(1))
print('\nCruce contexto × otras reglas')
print(l.groupby(['ctx',l.n_otras.clip(upper=3)]).u.agg(n='size',roi=lambda x:x.mean()*100).round(1).unstack())
print('\nPOR REGLA: ROI [n] en partidos SIN alerta real, y ROI cuando es la PRIMERA regla de su partido')
rows=[]
for r,g in l.groupby('rule'):
    s=g[g.ctx=='sin alerta real en el partido']; s1=s[s.n_otras==0]
    rows.append((r,len(g),len(s),s.u.mean()*100,len(s1),s1.u.mean()*100,s[s.fase.str.startswith('B')].u.mean()*100,(s.fase.str.startswith('B')).sum()))
print(pd.DataFrame(rows,columns=['regla','n','n_sin_real','ROI_sin_real','n_primera','ROI_primera','ROI_sin_real_B','n_B']).round(1).to_string(index=False))
# partidos únicos incrementales: la primera apuesta de sombra por partido-lado sin alerta real
inc=l[(l.ctx=='sin alerta real en el partido')].sort_values('ts_ms').drop_duplicates(['game_id'])
print('\nPartidos incrementales (sin alerta real; primera regla que dispara):',len(inc),' ROI %.1f%% hit %.1f%%'%(inc.u.mean()*100,(inc.u>0).mean()*100),' por día %.1f partidos'%(len(inc)/6.3))
print(inc.groupby(inc.rule).u.agg(n='size',roi=lambda x:x.mean()*100).round(1).T.to_string())
l.to_pickle('l.pkl')

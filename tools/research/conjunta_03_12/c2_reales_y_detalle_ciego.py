import sqlite3, numpy as np, pandas as pd
pd.set_option('display.width',250); pd.set_option('display.max_columns',50)
b=pd.read_pickle('b.pkl'); CUT=pd.Timestamp('2026-12-02 01:02').value//10**6
def U(r): return np.where(r.result=='W',r.price-1,np.where(r.result=='L',-1.0,0.0))
real=[]
for f,k,kind in [('st3','ST3','bet'),('st5','ST5','st5'),('st0','ST0','st0')]:
    c=sqlite3.connect(f'led7/{f}.sqlite'); bets=pd.read_sql("select * from bets where result in ('W','L','V')",c)
    al=pd.read_sql(f"select game_id from alerts where kind='{kind}'",sqlite3.connect('led7/st3.sqlite'))
    bets=bets[bets.game_id.isin(al.game_id)].drop_duplicates('game_id'); bets=bets[bets.ts_ms>=b.ts_ms.min()-3600e3].copy()
    bets['u']=U(bets); bets['rule']=k; real.append(bets)
real=pd.concat(real); real['day']=((real.ts_ms/1000-10*3600)//86400).astype(int)
real['fase']=np.where(real.ts_ms<CUT,'A','B'); real.to_pickle('real.pkl')
print('ALERTAS REALES por fase (unitario)')
print(real[real.result.isin(['W','L'])].groupby(['rule','fase']).u.agg(n='size',roi=lambda x:x.mean()*100).round(1).unstack())
# precio implícito vs acierto  (si la cuota fuera justa, hit = 1/price ponderado)
l=b[b.result.isin(['W','L'])].copy(); l['imp']=1/l.price
print('\nACIERTO REAL vs IMPLÍCITO de la cuota (puntos), por regla y fase')
rows=[]
for r,g in l.groupby('rule'):
    for f,h in g.groupby('fase'):
        rows.append((r,f[0],len(h),h.imp.mean()*100,(h.result=='W').mean()*100,((h.result=='W').mean()-h.imp.mean())*100,h.price.mean()))
print(pd.DataFrame(rows,columns=['regla','fase','n','impl%','hit%','exceso_pts','cuota_media']).round(1).pivot(index='regla',columns='fase').round(1).to_string())
print('\nFASE B por lado y etapa (sets jugados)')
B=l[l.fase.str.startswith('B')]
print(B.groupby(['rule','side']).u.agg(n='size',roi=lambda x:x.mean()*100).round(1).unstack().to_string())
print(B.groupby(['rule','sets']).u.agg(n='size',roi=lambda x:x.mean()*100).round(0).unstack().to_string())
# mismo universo: ¿bajó el mercado en general en B? Under de ST3 por fase y alertas todo
print('\nTodas las apuestas del libro ST3 (incluye no-alertadas) por fase:')
c=sqlite3.connect('led7/st3.sqlite'); s3=pd.read_sql("select * from bets where result in ('W','L')",c); s3=s3[s3.ts_ms>=b.ts_ms.min()]
s3['u']=U(s3); s3['fase']=np.where(s3.ts_ms<CUT,'A','B'); print(s3.groupby(['side','fase']).u.agg(n='size',roi=lambda x:x.mean()*100).round(1).unstack())

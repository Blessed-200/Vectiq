import sys,sqlite3,pandas as pd,numpy as np,itertools
sys.path.insert(0,'/tmp/claude-0/-home-claude/7be6db57-c02e-55dc-9cc5-2acd316d0a0e/scratchpad/vq/src')
from vectiq.signals import conjunta as cj
b=pd.read_pickle('Rb.pkl'); W=cj.WEIGHTS
# ---- real ST alerts como "estrategias" con juego+lado
al=pd.read_sql("select game_id,kind,ts_ms as ats from alerts",sqlite3.connect('st3.sqlite')); km={'bet':'ST3','st5':'ST5','st0':'ST0'}; al=al[al.kind.isin(km)]
fr=[]
for n,leg in [('st3','ST3'),('st5','ST5'),('st0','ST0')]:
    x=pd.read_sql("select game_id,ts_ms,side,line,price,result from bets",sqlite3.connect(n+'.sqlite')); x['rule']=leg; fr.append(x)
S=pd.concat(fr); S=S[S.game_id.isin(al.game_id)&S.result.isin(['W','L'])].copy(); S['u']=np.where(S.result=='W',S.price-1,-1.0)
S=S.merge(al.assign(rule=al.kind.map(km))[['game_id','rule']],on=['game_id','rule'])
A=pd.concat([b[['rule','game_id','side','line','price','u','ts_ms']],S[['rule','game_id','side','line','price','u','ts_ms']]])
A['win']=(A.u>0).astype(int); names=sorted(A.rule.unique(),key=lambda r:(r.startswith('ST'),int(r[1:]) if r[0]=='R' else 0))
# ---- 1) solape: % de apuestas de A (fila) cuyo partido+lado ya tiene una apuesta de B (col)
key=A.groupby('rule').apply(lambda x:set(zip(x.game_id,x.side))).to_dict(); n=A.groupby('rule').size()
M=pd.DataFrame({B_:{A_:(len(key[A_]&key[B_])/len(key[A_])*100 if A_!=B_ else np.nan) for A_ in names} for B_ in names}).round(0)
print('% de los partido+lado de la FILA que la COLUMNA también apostó\n',M.to_string())
# ---- 2) correlación de aciertos cuando coinciden en partido+lado: misma línea vs distinta línea
rows=[]
for a_,b_ in itertools.combinations(names,2):
    x=A[A.rule==a_].merge(A[A.rule==b_],on=['game_id','side'],suffixes=('a','b'))
    if len(x)>=25:
        same=(x.linea==x.lineb) if False else (x.linea==x.lineb)
        phi=np.corrcoef(x.wina,x.winb)[0,1] if x.wina.std()>0 and x.winb.std()>0 else np.nan
        rows.append((a_,b_,len(x),phi,same.mean(), np.corrcoef(x.wina[same],x.winb[same])[0,1] if same.sum()>20 else np.nan, np.corrcoef(x.wina[~same],x.winb[~same])[0,1] if (~same).sum()>20 else np.nan))
P=pd.DataFrame(rows,columns=['A','B','pares','corr_aciertos','%misma_linea','corr_misma','corr_distinta']).round(2)
print('\nCorrelación de ACIERTOS cuando dos estrategias apuestan el mismo partido y lado (0 = independientes, 1 = la misma apuesta):'); print(P.sort_values('pares',ascending=False).head(24).to_string(index=False))
print('\nmedia ponderada de corr_aciertos: %.2f ; con la misma línea %.2f ; con distinta línea %.2f'%(np.average(P.corr_aciertos.fillna(0),weights=P.pares),np.nanmean(P.corr_misma),np.nanmean(P.corr_distinta)))
# ---- 3) por partido: cuántas estrategias distintas apuestan el mismo partido+lado y cuántas apuestas 'independientes' equivalen
A['day']=((A.ts_ms/1000-10*3600)//86400).astype(int)
g=A.groupby(['game_id','side']).agg(k=('rule','nunique'),u=('u','sum'),n=('u','size'),w=('win','mean'))
print('\nPor partido+lado: estrategias distintas que lo apuestan:'); print(g.k.clip(upper=6).value_counts().sort_index().to_string()); print('acierto medio por k:'); print(g.groupby(g.k.clip(upper=6)).w.mean().round(3).to_string())
# ---- 4) correlación de resultado diario entre patas y reglas (u por día)
D=A.pivot_table(index='day',columns='rule',values='u',aggfunc='sum').fillna(0)[names]; D=D[D.index>=20784]
print('\ncorrelación diaria de unidades (días desde 27/11):'); print(D.corr().round(2).to_string())
A.to_pickle('A_all.pkl')

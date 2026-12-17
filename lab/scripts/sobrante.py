"""¿Que separa ganadoras de perdedoras dentro del SOBRANTE de la operacion (apuestas que la azul no toma)? Puntaje azul walk-forward + rasgos de la propia apuesta."""
import sys,sqlite3,numpy as np,pandas as pd
sys.path.insert(0,'lab/scripts'); sys.path.insert(0,'src')
from sklearn.metrics import roc_auc_score
import azul_politica as ap
L='/home/claude/data/led/'; fr=[]
for s in ('st0','st3','st5'):
    d=pd.read_sql("select ts_ms t,game_id gid,league,sets,side,line,price,p_model,ev,closing_price,result from bets where result in ('W','L')",sqlite3.connect(L+s+'.sqlite')); d['st']=s; fr.append(d)
O=pd.concat(fr); O['y']=(O.result=='W').astype(int); O['u']=np.where(O.y==1,O.price-1,-1.0)
B=pd.read_pickle('/home/claude/data/c1_picks.pkl'); O=O[(O.t>=B.t.min())&(O.t<=B.t.max())].copy()
ks=set(zip(B.gid,B.side)); O['sob']=[(g,s) not in ks for g,s in zip(O.gid,O.side)]
O['k']=O.sets.fillna('').map(lambda x:0 if x=='' else x.count(';')+1)
# puntaje azul walk-forward para la misma fila (gid, lado, linea) mas cercana en el tiempo
Sx=pd.concat([ap.S[w][['gid','t','side','line','p','ev']] for w in ('2026-W48','2026-W49','2026-W50')]).rename(columns={'p':'p_azul','ev':'ev_azul'})
O=O.sort_values('t'); Sx=Sx.sort_values('t')
M=pd.merge_asof(O,Sx,on='t',by=['gid','side','line'],tolerance=90000,direction='nearest')
print('apuestas con puntaje azul:',M.p_azul.notna().mean().round(3),'| sobrante n =',int(M.sob.sum()))
S=M[M.sob&M.p_azul.notna()].copy(); T=M[(~M.sob)&M.p_azul.notna()].copy()
S['semana']=pd.to_datetime(S.t,unit='ms').dt.isocalendar().week
S['dif_cierre']=S.closing_price-S.price
S['liga']=S.league
print('\n== AUC (0.5 = azar) dentro del SOBRANTE / TRONCO, con IC95% por remuestreo de días ==')
S['dia']=((S.t/1000-11*3600)//86400).astype(int); T['dia']=((T.t/1000-11*3600)//86400).astype(int)
def auc_ci(df,col,B=300,rs=np.random.default_rng(0)):
    a=roc_auc_score(df.y,df[col]); days=df.dia.unique(); g={d:x for d,x in df.groupby('dia')}; r=[]
    for _ in range(B):
        x=pd.concat([g[d] for d in rs.choice(days,len(days))]); 
        if x.y.nunique()>1: r.append(roc_auc_score(x.y,x[col]))
    return a,np.percentile(r,2.5),np.percentile(r,97.5)
n_tests=0
for col in ['p_azul','ev_azul','p_model','ev','price','line','k']:
    for nm,df in (('sobrante',S),('tronco',T)):
        if df[col].notna().mean()>.9:
            a,lo,hi=auc_ci(df.dropna(subset=[col]),col); n_tests+=1
            print(f'{nm:9s} {col:9s} AUC {a:.3f} [{lo:.3f},{hi:.3f}] {"<<< fuera de azar" if lo>0.5 or hi<0.5 else ""}')
print('\n== SOBRANTE: acierto y ROI por quintil del puntaje azul (p_azul) ==')
S['q']=pd.qcut(S.p_azul,5,labels=False,duplicates='drop')
print(S.groupby('q').agg(n=('y','size'),p_azul=('p_azul','mean'),acierto=('y','mean'),roi=('u','mean'),cuota=('price','mean')).round(3).to_string())
print('\n== SOBRANTE por estrategia y etapa ==')
print(S.groupby(['st','k']).agg(n=('y','size'),acierto=('y','mean'),roi=('u','mean')).query('n>=80').round(3).to_string())
print('\n== SOBRANTE por liga ==')
print(S.groupby('liga').agg(n=('y','size'),acierto=('y','mean'),roi=('u','mean')).query('n>=150').round(3).to_string())
# regla de corte: sobrante con p_azul alto vs bajo (umbral fijado con W48-W49, probado en W50)
tr=S[S.dia<S.dia.max()-6]; te=S[S.dia>=S.dia.max()-6]
for thr in (tr.p_azul.quantile(.5),tr.p_azul.quantile(.7)):
    a=te[te.p_azul>=thr]; b=te[te.p_azul<thr]
    print(f'\nUmbral p_azul {thr:.3f} (fijado antes): última semana  ≥ umbral n={len(a)} acierto {100*a.y.mean():.1f}% ROI {100*a.u.mean():+.1f}% | < umbral n={len(b)} acierto {100*b.y.mean():.1f}% ROI {100*b.u.mean():+.1f}%')
print('\npruebas realizadas en este bloque (para corregir por múltiples comparaciones):',n_tests+5+8)

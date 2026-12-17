"""Politica: operacion = tronco completo + sobrante filtrado por puntaje azul (umbral fijado con semanas PREVIAS). Evalua W49-W50."""
import sys,sqlite3,numpy as np,pandas as pd
sys.path.insert(0,'lab/scripts'); sys.path.insert(0,'src')
import azul_politica as ap
L='/home/claude/data/led/'; fr=[]
for s in ('st0','st3','st5'):
    d=pd.read_sql("select ts_ms t,game_id gid,side,line,price,result from bets where result in ('W','L')",sqlite3.connect(L+s+'.sqlite')); d['st']=s; fr.append(d)
O=pd.concat(fr); O['y']=(O.result=='W').astype(int); O['u']=np.where(O.y==1,O.price-1,-1.0)
B=pd.read_pickle('/home/claude/data/c1_picks.pkl'); O=O[(O.t>=B.t.min())&(O.t<=B.t.max())].copy()
ks=set(zip(B.gid,B.side)); O['sob']=[(g,s) not in ks for g,s in zip(O.gid,O.side)]
Sx=pd.concat([ap.S[w][['gid','t','side','line','p']] for w in ('2026-W48','2026-W49','2026-W50')]).rename(columns={'p':'p_azul'}).sort_values('t')
M=pd.merge_asof(O.sort_values('t'),Sx,on='t',by=['gid','side','line'],tolerance=90000,direction='nearest')
M['dia']=((M.t/1000-11*3600)//86400).astype(int); M['semn']=(M.dia-M.dia.min())//7   # 0=W48,1=W49,2=W50
M.to_pickle('/home/claude/data/op_scored.pkl')
def rep(nm,x):
    x=x.sort_values('t'); s=x.groupby('dia').u.sum(); eq=x.u.cumsum().values; pk=np.maximum.accumulate(np.concatenate([[0],eq]))[1:]; dd=pk-eq
    tt=x.t.values/3.6e6; cur=mx=0
    for i in range(1,len(tt)):
        cur=cur+tt[i]-tt[i-1] if dd[i]>1e-9 else 0; mx=max(mx,cur)
    print(f'{nm:42s} {len(x)/len(s):4.0f}/día | acierto {100*x.y.mean():4.1f}% ROI {100*x.u.mean():+5.1f}% | u/día {s.mean():+5.1f} | Sharpe {s.mean()/s.std():4.2f} | caída {dd.max():4.1f}u ({dd.max()/s.mean():.2f} días) | laguna máx {mx:4.1f} h')
ev=M[M.semn>=1]; print('Evaluación W49–W50 (14 días), umbral = cuantil del p_azul del sobrante en semanas anteriores\n')
rep('operación completa',ev); rep('solo tronco',ev[~ev.sob])
res={}
for q in (0.3,0.5,0.7):
    keepA=[];keepB=[]
    for w in (1,2):
        thr=M[(M.semn<w)&M.sob&M.p_azul.notna()].p_azul.quantile(q); x=ev[ev.semn==w]
        okA=(~x.sob)|(x.p_azul>=thr)|x.p_azul.isna()      # A: sin puntaje se conserva
        okB=(~x.sob)|(x.p_azul>=thr)                       # B: sin puntaje se descarta
        keepA.append(x[okA]); keepB.append(x[okB])
    rep(f'tronco + sobrante con p_azul≥cuantil {int(q*100)} (A)',pd.concat(keepA)); rep(f'   igual, descartando sin puntaje (B)',pd.concat(keepB))

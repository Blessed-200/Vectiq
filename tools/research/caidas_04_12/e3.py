import sqlite3,pandas as pd,numpy as np
pd.set_option('display.width',250); pd.set_option('display.max_rows',500)
G=pd.read_pickle('G.pkl')
a=pd.read_sql("select game_id,kind,ts_ms as ats from alerts",sqlite3.connect('st3.sqlite')); km={'bet':'ST3','st5':'ST5','st0':'ST0'}; a=a[a.kind.isin(km)].copy(); a['leg']=a.kind.map(km)
fr=[]
for n,leg in [('st3','ST3'),('st5','ST5'),('st0','ST0')]:
    b=pd.read_sql("select game_id,ts_ms,players,league,sets,side,line,price,p_model,ev,closing_price,final_total,result,lead_min,start_ts from bets",sqlite3.connect(n+'.sqlite')); b['leg']=leg; fr.append(b)
B=pd.concat(fr).merge(a[['game_id','leg','ats']],on=['game_id','leg']); B=B[B.result.isin(['W','L'])].copy()
B['u']=np.where(B.result=='W',B.price-1,-1.0); B['t']=pd.to_datetime(B.ats,unit='ms'); B['day']=((B.ats/1000-10*3600)//86400).astype(int)
B['marg']=B.final_total-B.line      # >0 => Under pierde
B=B.merge(G[['c0','c1','res0','res1']],left_on='game_id',right_index=True,how='left')
B['clv']=B.price-B.closing_price
B.to_pickle('B_full.pkl')
t0=pd.Timestamp('2026-12-04 02:28'); t1=pd.Timestamp('2026-12-04 09:44')
inw=(B.t>=t0)&(B.t<=t1)
print('CALIBRACIÓN por pata: p_model medio vs acierto real | ventana y resto (últimos 30 d)')
for leg in ['ST3','ST5','ST0']:
    for nm,m in [('ventana',inw),('resto',~inw)]:
        x=B[(B.leg==leg)&m]; print(' %s %-7s n=%4d p_model %.3f acierto %.3f ROI %+.3f margen medio %.1f clv %.3f'%(leg,nm,len(x),x.p_model.mean(),(x.u>0).mean(),x.u.mean(),x.marg.mean(),x.clv.mean()))
print('\nST0 en la ventana:')
x=B[(B.leg=='ST0')&inw].sort_values('ats')
print(x[['t','league','players','line','price','p_model','lead_min','c0','final_total','marg','result']].round(2).to_string(index=False))

import sqlite3, pandas as pd, numpy as np
a=pd.read_sql("select game_id,kind,ts_ms as ats from alerts",sqlite3.connect('st3.sqlite'))
km={'bet':'ST3','st5':'ST5','st0':'ST0'}
a=a[a.kind.isin(km)]; a['leg']=a.kind.map(km)
fr=[]
for n,leg in [('st3','ST3'),('st5','ST5'),('st0','ST0')]:
    b=pd.read_sql("select ts_ms,game_id,side,line,price,result from bets",sqlite3.connect(n+'.sqlite')); b['leg']=leg; fr.append(b)
B=pd.concat(fr).merge(a[['game_id','leg','ats']],on=['game_id','leg'])
B['u']=np.where(B.result=='W',B.price-1,np.where(B.result=='L',-1.0,np.nan))
B['day']=((B.ats/1000-10*3600)//86400).astype(int)
D=B[B.day==20790].sort_values('ats').copy()
print('día',D.day.iloc[0],'alertas',len(D),'liquidadas',D.u.notna().sum(),'abiertas',D.u.isna().sum(),'u',D.u.sum().round(1))
S=D[D.u.notna()].copy()
# orden por momento de liquidación no existe; usar ts de alerta (como la gráfica de la página)
S['cum']=S.u.cumsum(); S['pk']=S.cum.cummax()
S['t']=pd.to_datetime(S.ats,unit='ms')

imax=S.cum.values.argmax(); print('pico',S.t.iloc[imax],'cum',S.cum.iloc[imax].round(1),'n°',imax)
dd=(S.cum-S.pk).values; j=dd.argmin(); print('valle',S.t.iloc[j],'cum',S.cum.iloc[j].round(1),'caída',dd[j].round(1),'n° alertas en la caída',j-imax)
seg=S.iloc[imax+1:j+1]; print('en la caída: apuestas',len(seg),'acierto',(seg.u>0).mean().round(3),'roi',seg.u.mean().round(3))
print(seg.groupby('leg').agg(n=('u','size'),wr=('u',lambda x:(x>0).mean()),u=('u','sum')).round(2))
pre=S.iloc[:imax+1]; print('antes del pico: n',len(pre),'wr',(pre.u>0).mean().round(3),'roi',pre.u.mean().round(3))
print(pre.groupby('leg').agg(n=('u','size'),wr=('u',lambda x:(x>0).mean()),u=('u','sum')).round(2))
# por hora UTC
S['h']=S.t.dt.floor('h'); print(S.groupby('h').agg(n=('u','size'),u=('u','sum'),wr=('u',lambda x:(x>0).mean())).round(2).to_string())
S.to_pickle('S_dia.pkl')

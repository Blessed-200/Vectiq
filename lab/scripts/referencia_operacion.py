"""Referencia operacional: ST0+ST3+ST5 (ledgers) vs azul/AZUL-P con la misma vara (1 unidad por apuesta, eje de tiempo = hora de alerta)."""
import sqlite3,numpy as np,pandas as pd,pickle
L='/home/claude/data/led/'
fr=[]
for s in ('st0','st3','st5'):
    d=pd.read_sql("select ts_ms t,game_id gid,side,line,price,result,src from bets where result in ('W','L','P')",sqlite3.connect(L+s+'.sqlite'));d['st']=s;fr.append(d)
O=pd.concat(fr); O['u']=np.where(O.result=='W',O.price-1,np.where(O.result=='L',-1.0,0.0)); O['y']=(O.result=='W').astype(int)
O['day']=((O.t/1000-11*3600)//86400).astype(int); O=O.sort_values('t').reset_index(drop=True)
print(O.groupby('st').agg(n=('u','size'),acierto=('y','mean'),roi=('u','mean'),desde=('t','min'),hasta=('t','max')).assign(desde=lambda x:pd.to_datetime(x.desde,unit='ms'),hasta=lambda x:pd.to_datetime(x.hasta,unit='ms')))
print(O.src.value_counts().head())
O.to_pickle('/home/claude/data/op_ref.pkl')

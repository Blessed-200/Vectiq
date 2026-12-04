import sqlite3, pandas as pd, numpy as np, datetime as dt
f=lambda ms: dt.datetime.fromtimestamp(ms/1000,dt.UTC).strftime('%d/%m %H:%M')
c=sqlite3.connect('sombra.sqlite')
print('primera conj',f(1796364044377),'| primera enviada',f(1796364280097),'| última',f(1796379553201))
# alertas ST por hora y día para ver si cambió el ritmo
a=pd.read_sql("select game_id,kind,ts_ms from alerts",sqlite3.connect('st3.sqlite')); a=a[a.kind.isin(['bet','st5','st0'])]
a['h']=pd.to_datetime(a.ts_ms,unit='ms').dt.floor('h'); a['hod']=a.h.dt.hour
cnt=a.groupby(['h','kind']).size().unstack(fill_value=0); cnt['tot']=cnt.sum(1)
cnt['hod']=cnt.index.hour
last=cnt[cnt.index>='2026-12-03 10:00']; prev=cnt[(cnt.index>='2026-11-27')&(cnt.index<'2026-12-03 10:00')]
cmp=pd.DataFrame({'hoy':last.groupby('hod').tot.sum(),'media_prev':prev.groupby('hod').tot.sum()/ (len(prev)/24)}).round(1)
print(cmp.T.to_string())
print('totales hoy',last.tot.sum(),'prev medio/día',round(prev.tot.sum()/(len(prev)/24),1))
# conj
cj=pd.read_sql("select c.*,b.result,b.pnl,b.stake,b.price,b.side,b.line,b.players from conj c join bets b on b.id=c.bet_id order by c.ts_ms",c)
cj['t']=cj.ts_ms.map(f); print(cj[['t','rule','c','status','pct','result','price']].to_string())

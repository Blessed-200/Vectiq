import sys,sqlite3, pandas as pd, numpy as np, datetime as dt
sys.path.insert(0,'/tmp/claude-0/-home-claude/7be6db57-c02e-55dc-9cc5-2acd316d0a0e/scratchpad/vq/src')
from vectiq.signals import conjunta as cj
f=lambda ms: dt.datetime.fromtimestamp(ms/1000,dt.UTC).strftime('%H:%M')
sdb=sqlite3.connect('sombra.sqlite'); st3=sqlite3.connect('st3.sqlite')
real={'st3':st3,'st5':sqlite3.connect('st5.sqlite'),'st0':sqlite3.connect('st0.sqlite')}
rows=sdb.execute("select c.bet_id,c.status,c.pct,b.rule,b.ts_ms,b.game_id,b.players,b.side,b.line,b.price,b.final_total,b.result,b.pnl,b.stake from conj c join bets b on b.id=c.bet_id order by c.ts_ms").fetchall()
for r in rows:
    if r[1]!='sent': continue
    bet=dict(id=r[0],rule=r[3],ts_ms=r[4],game_id=r[5],side=r[7],line=r[8],price=r[9])
    c,names=cj.confluence(sdb,bet,real,st3)
    ok=''
    if r[10] is not None:
        win = (r[10]>r[8]) if r[7]=='over' or r[7]=='OVER' else (r[10]<r[8])
        ok = 'W' if win else 'L'
    # resultado de las ST reales del mismo partido
    rr=[]
    for k,db in real.items():
        x=db.execute("select side,line,price,result,final_total from bets where game_id=?",(r[5],)).fetchall()
        for s in x: rr.append(f"{k}:{s[0][:1]}{s[1]}@{s[2]}={s[3]}")
    print(f(r[4]),r[5],r[3],r[7],r[8],r[9],'tot',r[10],'res',r[11],'chk',ok,'c',c,names,'|',rr)

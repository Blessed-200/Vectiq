import glob,pickle,sqlite3,collections,sys
import numpy as np, pandas as pd
G=collections.defaultdict(dict); bad=0; meta={}; intern={}
I=lambda x:intern.setdefault(x,x)
for f in sorted(glob.glob('/home/claude/data/ex/*.pkl')):
    rows,b=pickle.load(open(f,'rb')); bad+=b
    for (g,t,k,live,bo,sets,sw,L,wh,wa,lg,lid,h,a,st) in rows:
        meta.setdefault(g,(I(lg),lid,I(h),I(a),st,bo))
        key=(t//1,)
        G[g][t]=(t,k,live,I(sets),I(sw),I(L))
    del rows
for g in list(G):
    seq=[];prev=None
    for t in sorted(G[g]):
        v=G[g][t]; key=v[2:]
        if key!=prev: seq.append(v); prev=key
    G[g]=seq
def fin_from_tape(rs):
    for r in reversed(rs):
        sets,sw=r[3],r[4]
        if max(sw)>=4 and len(sets)==sum(sw) and all(max(a,b)>=11 and abs(a-b)>=2 for a,b in sets):
            return sum(a+b for a,b in sets)
L='/home/claude/data/ledger/'
led={}; conflicts=0
for k in ['st3','st5','st0','st2','st4','masters','sombra']:
    for gid,ft,src in sqlite3.connect(L+k+'.sqlite').execute("select game_id,final_total,src from bets where final_total is not null and result in('W','L','P') and coalesce(src,'observed') in('observed','results_api')"):
        led.setdefault(gid,(ft,src))
for gid,ft in sqlite3.connect(L+'calibra.sqlite').execute('select game_id,final from mkt where final is not null'):
    led.setdefault(gid,(ft,'calibra'))
F={}; src=collections.Counter(); dis=[]
for g,rs in G.items():
    a=fin_from_tape(rs); b=led.get(g)
    if a and b and abs(a-b[0])>0: dis.append((g,a,b))
    F[g]=a if a else (b[0] if b else None)
    src['tape' if a else ('ledger' if b else 'none')]+=1
pickle.dump((dict(G),meta,F),open('/home/claude/data/games.pkl','wb'),protocol=4)
print('games',len(G),'bad lines',bad,dict(src))
print('tape vs ledger final disagreements',len(dis),'of', sum(1 for g in G if fin_from_tape(G[g]) and g in led), dis[:5])

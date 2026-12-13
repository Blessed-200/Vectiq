import pickle,collections,math,sys,json
from functools import lru_cache
recs,res=pickle.load(open('BAD.pkl','rb'))
players,s,Hh=pickle.load(open('badstr.pkl','rb')); ix={p:i for i,p in enumerate(players)}
def over(x,y): return x>=30 or y>=30 or ((x>=21 or y>=21) and abs(x-y)>=2)
@lru_cache(None)
def pset(x,y,p):   # P(home wins the set) from score x:y
    if over(x,y): return 1.0 if x>y else 0.0
    return p*pset(x+1,y,p)+(1-p)*pset(x,y+1,p)
@lru_cache(None)
def pmatch(sa,sb,x,y,p):
    if sa==2: return 1.0
    if sb==2: return 0.0
    q=pset(x,y,p)
    return q*(pmatch(sa+1,sb,0,0,p) if sa+1<2 else 1.0)+(1-q)*(pmatch(sa,sb+1,0,0,p) if sb+1<2 else 0.0)
byg=collections.defaultdict(list)
for r in recs:
    if r['k']=='item' and r['d'].get('LE')=='CB 26. Champions League': byg[r['id']].append(r)
rows=[]
for gid,L in byg.items():
    L.sort(key=lambda r:r['t']); prev=None
    for r in L:
        d=r['d']; sc=d.get('SC') or {}; ps=sorted(sc.get('PS') or [],key=lambda x:x['Key'])
        fs=sc.get('FS') or {}; sa,sb=fs.get('S1',0),fs.get('S2',0)
        if not ps or sa>=2 or sb>=2: prev=None; continue
        cur=ps[-1]['Value']; x,y=cur.get('S1',0),cur.get('S2',0)
        if len(ps)!=sa+sb+1 or over(x,y): prev=None; continue
        q={ (e['G'],e['T'],e.get('P')):e['C'] for e in d.get('E') or [] if not e.get('B')}
        c1,c3=q.get((1,1,None)),q.get((1,3,None))
        if not c1 or not c3: prev=None; continue
        p=1/(1+math.exp(-(s[ix[d['O1']]]-s[ix[d['O2']]]+Hh)))
        pm=pmatch(sa,sb,x,y,round(p,3))
        state=(sa,sb,x,y)
        changed = prev is not None and prev[0]!=state
        rows.append((gid,r['t'],state,c1,c3,pm,changed,(r['t']-prev[1])/1000 if prev else None, d.get('SC',{}).get('TS')))
        prev=(state,r['t'])
print(len(rows),'live ticks')
def summ(sel,name):
    v=[x for x in rows if sel(x)]
    if not v: return
    e1=sum(x[3]*x[5]-1 for x in v)/len(v); e3=sum(x[4]*(1-x[5])-1 for x in v)/len(v)
    best=sum(max(x[3]*x[5]-1,x[4]*(1-x[5])-1) for x in v)/len(v)
    print(f'{name:38s} n={len(v):6d} EV home {e1*100:+.1f}%  EV away {e3*100:+.1f}%  EV best side {best*100:+.1f}%')
summ(lambda x:True,'all ticks')
summ(lambda x:x[6],'ticks right after a score change')
summ(lambda x:not x[6],'ticks with no score change')
summ(lambda x:x[2][0]+x[2][1]==0 and x[2][2]+x[2][3]<3,'start of set 1')
summ(lambda x:x[2][0]+x[2][1]>=1,'after set 1')
summ(lambda x:max(x[2][2],x[2][3])>=15,'late in a set (>=15 points)')
summ(lambda x:abs(x[5]-0.5)>0.3,'match nearly decided (|p-0.5|>.3)')
summ(lambda x:x[5]>0.85 or x[5]<0.15,'p>.85 or <.15')

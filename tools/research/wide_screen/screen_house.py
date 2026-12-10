"""Screen 3 (the valid one): every sport and main market, settled on the HOUSE results service (never on the tape).
Build the cache first: python wlib.py GR.pkl <dir1> <dir2> ...   then: python screen_house.py  (reads GR.pkl from cwd).
Discovery = first 60 % of time, holdout = last 40 %, Benjamini-Hochberg q=0.10 over all (sport|league x market x side) tests."""
"""All sports, all main markets, settled on the HOUSE results service; discovery (first 60 % of time) -> holdout (last 40 %)."""
import sys,pickle,collections,statistics,math
sys.path.insert(0,'.'); import wlib
G,R=pickle.load(open('GR.pkl','rb'))
SET={10,6,4,16,29,94,200,282}
def total_of(sp,ps):
    a,b,per=ps
    if sp in SET:
        return sum(x+y for x,y in per) if per else None
    return a+b
def pairs(m,gu,over,under):
    po={p:c for (g,t,p),c in m.items() if g==gu and t==over and p is not None}; pu={p:c for (g,t,p),c in m.items() if g==gu and t==under and p is not None}
    return [(abs(po[p]-pu[p]),p,po[p],pu[p]) for p in po if p in pu]
def settle(kind,x,ret):  # x: margin where >0 win, ==0 push
    return 0.0 if x==0 else (ret-1 if x>0 else -1.0)
bets=[]   # (t0, sport, league, market, side, unit)
unreliable=collections.Counter(); biasck=collections.defaultdict(list)
for gid,g in G.items():
    r=R.get(gid); o=g.get('open')
    if not r or not o: continue
    ps=wlib.parse_score(r['score']);
    if not ps: continue
    sp=g.get('sp') or r.get('sport'); le=g.get('le',''); t0=o[0]; m=o[2]; a,b,per=ps
    tot=total_of(sp,ps)
    # totals
    if tot is not None:
        pr=pairs(m,17,9,10)
        if pr:
            _,p,co,cu=min(pr)
            biasck[sp].append((tot-p)/max(p,1))
            bets.append((t0,sp,le,'TOTAL','under',settle('',p-tot,cu))); bets.append((t0,sp,le,'TOTAL','over',settle('',tot-p,co)))
    # handicap: T7 home with own P, T8 away with own P
    h7={p:c for (gr,t,p),c in m.items() if gr==2 and t==7 and p is not None}; h8={p:c for (gr,t,p),c in m.items() if gr==2 and t==8 and p is not None}
    cand=[(abs(h7[p]-h8[-p]),p,h7[p],h8[-p]) for p in h7 if -p in h8]
    if cand and sp not in SET:
        _,p,c7,c8=min(cand)
        bets.append((t0,sp,le,'HANDICAP','home',settle('',(a-b)+p,c7))); bets.append((t0,sp,le,'HANDICAP','away',settle('',(b-a)-p,c8)))
    # 1X2
    for t,side,x in ((1,'home',a-b),(2,'draw',0 if a==b else 1),(3,'away',b-a)):
        c=m.get((1,t,None))
        if c is None: continue
        if side=='draw': bets.append((t0,sp,le,'1X2',side,(c-1) if a==b else -1.0))
        else: bets.append((t0,sp,le,'1X2',side,(c-1) if x>0 else -1.0))
    # individual totals (team goals/points) only for non-set sports
    if sp not in SET:
        for grp,ov,un,score in ((15,11,12,a),(62,13,14,b)):
            pr=pairs(m,grp,ov,un)
            if pr:
                _,p,co,cu=min(pr)
                bets.append((t0,sp,le,'INDIV','under',settle('',p-score,cu))); bets.append((t0,sp,le,'INDIV','over',settle('',score-p,co)))
print('bets',len(bets),'games',len({1}))
# settlement sanity per sport: median relative gap total vs line
bad={sp for sp,v in biasck.items() if len(v)>=30 and abs(statistics.median(v))>0.25}
print('sports with implausible total settlement (excluded):',sorted(bad))
bets=[b for b in bets if b[1] not in bad]
bets.sort()
cut=bets[int(len(bets)*0.6)][0]
def agg(rows):
    n=len(rows); m=sum(rows)/n; sd=math.sqrt(sum((x-m)**2 for x in rows)/max(1,n-1)) or 1e-9
    return n,m,m/(sd/math.sqrt(n))
def normsf(z): return 0.5*math.erfc(z/math.sqrt(2))
groups=collections.defaultdict(lambda:([],[]))
for t0,sp,le,mk,sd,u in bets:
    for key in ((sp,'*',mk,sd),(sp,le,mk,sd)):
        groups[key][0 if t0<cut else 1].append(u)
tests=[]
for key,(d,h) in groups.items():
    if len(d)<60 or len(h)<30: continue
    n,m,z=agg(d); tests.append((normsf(z),key,agg(d),agg(h)))
tests.sort(); M=len(tests); print('tests',M)
# Benjamini-Hochberg q=0.10 on discovery
kmax=0
for i,(p,*_) in enumerate(tests,1):
    if p<=0.10*i/M: kmax=i
print('BH survivors in discovery:',kmax)
names={1:'Football',2:'IceHockey',3:'Basketball',4:'Tennis',6:'Volleyball',8:'Handball',10:'TableTennis',85:'FIFA/Esoccer',91:'eBasketball',89:'eHockey',103:'MortalKombat',144:'PES',145:'Tekken',16:'Badminton',66:'Cricket',219:'TABS'}
print('\nsport|league|market|side | DISCOVERY N ROI z | HOLDOUT N ROI z')
shown=0
for p,key,dd,hh in tests[:max(kmax,0)+15]:
    sp,le,mk,sd=key
    flag='*' if (dd[1]>0 and hh[1]>0 and hh[2]>1.0) else ' '
    print(f"{flag}{names.get(sp,sp)}|{le[:34]}|{mk}|{sd} | {dd[0]} {dd[1]*100:+.1f}% z{dd[2]:+.1f} | {hh[0]} {hh[1]*100:+.1f}% z{hh[2]:+.1f}")

print('\n--- control: Table Tennis (sport 10), all leagues, discovery+holdout pooled ---')
for mk,sd in (('TOTAL','under'),('TOTAL','over'),('INDIV','under'),('HANDICAP','home')):
    rows=[u for t0,sp,le,m,s,u in bets if sp==10 and m==mk and s==sd]
    if len(rows)>20: n,m,z=agg(rows); print(f"TT {mk} {sd}: N={n} ROI={m*100:+.1f}% z={z:+.1f}")
print('\n--- volume per sport (games with open snapshot + house result), top 12 ---')
cnt=collections.Counter(); 
for t0,sp,le,mk,sd,u in bets:
    if mk=='TOTAL' and sd=='under': cnt[sp]+=1
print([(names.get(k,k),v) for k,v in cnt.most_common(12)])
se=lambda n: 1/math.sqrt(n)
print('detectable ROI at z=3.5 with N games: ', {n: f"{3.5*se(n)*100:.0f}%" for n in (200,1000,4000,15000)})

print('\n--- directional bias before vig: (Under ROI - Over ROI)/2 per game; positive = house line too high (Under is the better side) ---')
pair=collections.defaultdict(dict)
# rebuild per-game pairs
idx=collections.defaultdict(dict)
for t0,sp,le,mk,sd,u in bets:
    if mk in('TOTAL','INDIV') and sd in('under','over'): pass
# bets list lost game ids; recompute quickly from G,R for totals only
rows=collections.defaultdict(list)
for gid,g in G.items():
    r=R.get(gid); o=g.get('open')
    if not r or not o: continue
    ps=wlib.parse_score(r['score'])
    if not ps: continue
    sp=g.get('sp') or r.get('sport')
    if sp in bad: continue
    tot=total_of(sp,ps)
    if tot is None: continue
    pr=pairs(o[2],17,9,10)
    if not pr: continue
    _,p,co,cu=min(pr)
    ru=settle('',p-tot,cu); ro=settle('',tot-p,co)
    rows[(sp,g.get('le',''))].append((o[0],(ru-ro)/2,tot-p))
    rows[(sp,'*')].append((o[0],(ru-ro)/2,tot-p))
out=[]
for k,v in rows.items():
    if len(v)<150: continue
    v.sort(); c=int(len(v)*0.6); d=[x[1] for x in v[:c]]; h=[x[1] for x in v[c:]]
    nd,md,zd=agg(d); nh,mh,zh=agg(h)
    out.append((abs(zd),k,nd,md,zd,nh,mh,zh,statistics.mean(x[2] for x in v)))
out.sort(reverse=True)
print('sport|league | discovery N half-spread z | holdout N half-spread z | mean(final-line)')
for _,k,nd,md,zd,nh,mh,zh,b in out[:14]:
    same='SAME' if md*mh>0 else 'flip'
    print(f"{names.get(k[0],k[0])}|{k[1][:32]} | {nd} {md*100:+.1f}% z{zd:+.1f} | {nh} {mh*100:+.1f}% z{zh:+.1f} {same} | {b:+.2f}")
tt=[x for x in out if x[1]==(10,'*')]
print('TT all leagues:',[(x[2],round(x[3]*100,1),round(x[4],1),x[5],round(x[6]*100,1),round(x[7],1)) for x in tt])

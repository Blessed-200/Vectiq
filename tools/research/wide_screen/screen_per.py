import sys,pickle,collections,statistics,math
sys.path.insert(0,'.'); import wlib
G,R=pickle.load(open('GR.pkl','rb')); snaps,info=pickle.load(open('PER.pkl','rb'))
SET={10,6,4,16,29,94,200,282}
def total_of(sp,ps):
    a,b,per=ps
    if sp in SET: return sum(x+y for x,y in per) if per else None
    return a+b
def pairs(m,gu,o,u):
    po={p:c for (g,t,p),c in m.items() if g==gu and t==o and p is not None}; pu={p:c for (g,t,p),c in m.items() if g==gu and t==u and p is not None}
    return [(abs(po[p]-pu[p]),p,po[p],pu[p]) for p in po if p in pu]
st=lambda x,r: 0.0 if x==0 else (r-1 if x>0 else -1.0)
bets=[]; biasck=collections.defaultdict(list)
for gid,sn in snaps.items():
    r=R.get(gid)
    if not r or not sn or gid not in info: continue
    ps=wlib.parse_score(r['score'])
    if not ps: continue
    sp,le=info[gid][0],info[gid][1]; a,b,per=ps; tot=total_of(sp,ps)
    for k,(ts,ca,cb,psl,m,cps) in sn.items():
        if tot is not None:
            pr=pairs(m,17,9,10)
            if pr:
                _,p,co,cu=min(pr); biasck[sp].append((tot-p)/max(p,1))
                bets.append((gid,sp,le,k,'TOTAL','under',st(p-tot,cu))); bets.append((gid,sp,le,k,'TOTAL','over',st(tot-p,co)))
        h7={p:c for (g,t,p),c in m.items() if g==2 and t==7 and p is not None}; h8={p:c for (g,t,p),c in m.items() if g==2 and t==8 and p is not None}
        cand=[(abs(h7[p]-h8[-p]),p,h7[p],h8[-p]) for p in h7 if -p in h8]
        if cand and sp not in SET:
            _,p,c7,c8=min(cand)
            bets.append((gid,sp,le,k,'HANDICAP','home',st((a-b)+p,c7))); bets.append((gid,sp,le,k,'HANDICAP','away',st((b-a)-p,c8)))
        for t,side,x in ((1,'home',a-b),(3,'away',b-a)):
            c=m.get((1,t,None))
            if c is not None: bets.append((gid,sp,le,k,'1X2',side,(c-1) if x>0 else -1.0))
        c=m.get((1,2,None))
        if c is not None: bets.append((gid,sp,le,k,'1X2','draw',(c-1) if a==b else -1.0))
        if sp not in SET:
            for grp,ov,un,score in ((15,11,12,a),(62,13,14,b)):
                pr=pairs(m,grp,ov,un)
                if pr:
                    _,p,co,cu=min(pr); bets.append((gid,sp,le,k,'INDIV','under',st(p-score,cu))); bets.append((gid,sp,le,k,'INDIV','over',st(score-p,co)))
bad={sp for sp,v in biasck.items() if len(v)>=30 and abs(statistics.median(v))>0.25}
print('after-period bets',len(bets),'| excluded sports',sorted(bad))
bets=[b for b in bets if b[1] not in bad]; bets.sort()
cut=bets[int(len(bets)*0.6)][0]
def agg(v):
    n=len(v); m=sum(v)/n; sd=math.sqrt(sum((x-m)**2 for x in v)/max(1,n-1)) or 1e-9; return n,m,m/(sd/math.sqrt(n))
sf=lambda z:0.5*math.erfc(z/math.sqrt(2))
grp=collections.defaultdict(lambda:([],[]))
for gid,sp,le,k,mk,sd,u in bets:
    for key in ((sp,'*',k,mk,sd),(sp,le,k,mk,sd)):
        grp[key][0 if gid<cut else 1].append(u)
tests=[]
for key,(d,h) in grp.items():
    if len(d)<80 or len(h)<40: continue
    n,m,z=agg(d); tests.append((sf(z),key,agg(d),agg(h)))
tests.sort(); M=len(tests); kmax=0
for i,(p,*_) in enumerate(tests,1):
    if p<=0.10*i/M: kmax=i
print('tests',M,'| BH survivors (discovery):',kmax)
names={1:'Football',2:'IceHockey',3:'Basketball',4:'Tennis',6:'Volleyball',8:'Handball',10:'TableTennis',85:'FIFA/Esoccer',91:'eBasketball',89:'eHockey',103:'MortalKombat',144:'PES',16:'Badminton'}
print('flag sport|league|clock|market|side | DISC N ROI z | HOLD N ROI z')
for p,key,dd,hh in tests[:max(kmax,0)+18]:
    sp,le,k,mk,sd=key
    flag='*' if dd[1]>0 and hh[1]>0 and hh[2]>1.0 else ' '
    print(f"{flag}{names.get(sp,sp)}|{le[:30]}|after P{k}|{mk}|{sd} | {dd[0]} {dd[1]*100:+.1f}% z{dd[2]:+.1f} | {hh[0]} {hh[1]*100:+.1f}% z{hh[2]:+.1f}")
# TT control (Masters live)
print('\nTT control (all leagues, pooled):')
for k in (1,2,3):
    for sd in ('under','over'):
        v=[u for gid,sp,le,kk,mk,s,u in bets if sp==10 and kk==k and mk=='TOTAL' and s==sd]
        if len(v)>30: n,m,z=agg(v); print(f"  clock after P{k} {sd}: N={n} ROI={m*100:+.1f}% z={z:+.1f}")

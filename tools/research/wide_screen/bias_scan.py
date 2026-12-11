import sys,pickle,collections,statistics,math
sys.path.insert(0,'.'); import wlib
G,R=pickle.load(open('GR.pkl','rb'))
SET={10,6,4,16,29,94,200,282}
def total_of(sp,ps):
    a,b,per=ps
    if sp in SET: return sum(x+y for x,y in per) if per else None
    return a+b
def pairs(m,gu,o,u):
    po={p:c for (g,t,p),c in m.items() if g==gu and t==o and p is not None}; pu={p:c for (g,t,p),c in m.items() if g==gu and t==u and p is not None}
    return [(abs(po[p]-pu[p]),p,po[p],pu[p]) for p in po if p in pu]
sf=lambda z:0.5*math.erfc(abs(z)/math.sqrt(2))*2
rows=collections.defaultdict(list)   # (sport,league,kind) -> [(t0, value)]
for gid,g in G.items():
    r=R.get(gid); o=g.get('open')
    if not r or not o: continue
    ps=wlib.parse_score(r['score'])
    if not ps: continue
    sp=g.get('sp') or r.get('sport'); le=g.get('le',''); a,b,_=ps; t0=o[0]; m=o[2]
    tot=total_of(sp,ps)
    if tot is not None:
        pr=pairs(m,17,9,10)
        if pr: _,p,co,cu=min(pr); rows[(sp,le,'TOTAL')].append((t0,tot-p))
    if sp not in SET:
        for grp,ov,un,sc,nm in ((15,11,12,a,'INDIV1'),(62,13,14,b,'INDIV2')):
            pr=pairs(m,grp,ov,un)
            if pr: _,p,co,cu=min(pr); rows[(sp,le,nm)].append((t0,sc-p))
        h7={p:c for (gr,t,p),c in m.items() if gr==2 and t==7 and p is not None}; h8={p:c for (gr,t,p),c in m.items() if gr==2 and t==8 and p is not None}
        cand=[(abs(h7[p]-h8[-p]),p) for p in h7 if -p in h8]
        if cand: _,p=min(cand); rows[(sp,le,'HCAP')].append((t0,(a-b)+p))
tests=[]
for k,v in rows.items():
    if len(v)<150: continue
    v.sort(); c=int(len(v)*0.6); d=[x[1] for x in v[:c]]; h=[x[1] for x in v[c:]]
    sd=statistics.pstdev(d) or 1e-9; z=statistics.mean(d)/(sd/math.sqrt(len(d)))
    sh=statistics.pstdev(h) or 1e-9; zh=statistics.mean(h)/(sh/math.sqrt(len(h)))
    tests.append((sf(z),k,len(d),statistics.mean(d),z,len(h),statistics.mean(h),zh,statistics.mean(abs(x[1]) for x in v)))
tests.sort(); M=len(tests); kmax=0
for i,t in enumerate(tests,1):
    if t[0]<=0.10*i/M: kmax=i
print('tests',M,'BH survivors',kmax)
names={1:'Football',2:'IceHockey',3:'Basketball',4:'Tennis',6:'Volleyball',8:'Handball',10:'TableTennis',85:'FIFA/Esoccer',91:'eBasketball',89:'eHockey',103:'MortalKombat',144:'PES'}
print('sport|league|market | DISC N mean z | HOLD N mean z | mean|dev|')
for p,k,nd,md,zd,nh,mh,zh,ad in tests[:max(kmax,0)+14]:
    f='*' if md*mh>0 and abs(zh)>1.5 else ' '
    print(f"{f}{names.get(k[0],k[0])}|{k[1][:32]}|{k[2]} | {nd} {md:+.2f} z{zd:+.1f} | {nh} {mh:+.2f} z{zh:+.1f} | {ad:.2f}")

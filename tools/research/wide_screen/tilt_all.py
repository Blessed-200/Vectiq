"""All sports/leagues: does the house line deviate from the league's own history in a way the final total corrects?
tilt = line - mean(final totals of the league's previous games); residual = final - line. Slope < 0 => when the line is above history the final comes in lower (Under value), > 0 the opposite."""
import sys,pickle,collections,statistics,math
sys.path.insert(0,'.'); import wlib
G,R=pickle.load(open('GR.pkl','rb'))
SET={10,6,4,16,29,94,200,282}
def total_of(sp,ps):
    a,b,per=ps
    if sp in SET: return sum(x+y for x,y in per) if per else None
    return a+b
def central(m):
    po={p:c for (g,t,p),c in m.items() if g==17 and t==9 and p is not None}; pu={p:c for (g,t,p),c in m.items() if g==17 and t==10 and p is not None}
    both=[(abs(po[p]-pu[p]),p,po[p],pu[p]) for p in po if p in pu]
    return min(both)[1:] if both else None
ev=collections.defaultdict(list)
for gid,g in G.items():
    r=R.get(gid); o=g.get('open')
    if not r or not o: continue
    ps=wlib.parse_score(r['score'])
    if not ps: continue
    sp=g.get('sp') or r.get('sport'); tot=total_of(sp,ps)
    if tot is None: continue
    c=central(o[2])
    if not c: continue
    p,co,cu=c; ev[(sp,g.get('le',''))].append((o[0],p,tot,co,cu))
sf=lambda z:0.5*math.erfc(abs(z)/math.sqrt(2))*2
res=[]
for k,v in ev.items():
    if len(v)<120: continue
    v.sort(); hist=[]; rows=[]
    for t0,p,tot,co,cu in v:
        if len(hist)>=30: rows.append((t0,p-statistics.mean(hist[-100:]),tot-p,co,cu,tot,p))
        hist.append(tot)
    n=len(rows)
    if n<90: continue
    c=int(n*0.6)
    def slope(rr):
        x=[a[1] for a in rr]; y=[a[2] for a in rr]; mx,my=statistics.mean(x),statistics.mean(y)
        sxx=sum((a-mx)**2 for a in x) or 1e-9; b=sum((a-mx)*(b-my) for a,b in zip(x,y))/sxx
        resid=[yy-(my+b*(xx-mx)) for xx,yy in zip(x,y)]; se=math.sqrt(sum(e*e for e in resid)/(len(x)-2)/sxx); return b,b/se
    bd,zd=slope(rows[:c]); bh,zh=slope(rows[c:])
    res.append((sf(zd),k,c,bd,zd,n-c,bh,zh))
res.sort(); M=len(res); kmax=0
for i,t in enumerate(res,1):
    if t[0]<=0.10*i/M: kmax=i
print('leagues tested',M,'BH survivors',kmax)
for p,k,nd,bd,zd,nh,bh,zh in res[:12]:
    f='*' if bd*bh>0 and abs(zh)>1.5 else ' '
    print(f"{f}{k[0]}|{k[1][:34]} | DISC N={nd} slope={bd:+.2f} z={zd:+.1f} | HOLD N={nh} slope={bh:+.2f} z={zh:+.1f}")

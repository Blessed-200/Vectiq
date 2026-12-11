"""Vig-free ladder calibration: for every priced pair of lines, d = 1[Under wins] - fair prob (no-vig from the two prices); averaged within game, t-test across games."""
import sys,pickle,collections,statistics,math
sys.path.insert(0,'.'); import wlib
G,R=pickle.load(open('GR.pkl','rb'))
SET={10,6,4,16,29,94,200,282}
def total_of(sp,ps):
    a,b,per=ps
    if sp in SET: return sum(x+y for x,y in per) if per else None
    return a+b
sf=lambda z:0.5*math.erfc(abs(z)/math.sqrt(2))*2
rows=collections.defaultdict(list)
for gid,g in G.items():
    r=R.get(gid); o=g.get('open')
    if not r or not o: continue
    ps=wlib.parse_score(r['score'])
    if not ps: continue
    sp=g.get('sp') or r.get('sport'); le=g.get('le',''); a,b,_=ps; t0=o[0]; m=o[2]
    tot=total_of(sp,ps)
    def ladder(grp,ov,un,val,name):
        ds=[]
        for (gg,t,p),cu in m.items():
            if gg==grp and t==un and p is not None and (grp,ov,p) in m and val is not None and val!=p:
                co=m[(grp,ov,p)]; q=(1/cu)/((1/cu)+(1/co)); ds.append((1.0 if val<p else 0.0)-q)
        if ds:
            v=sum(ds)/len(ds); rows[(sp,le,name)].append((t0,v)); rows[(sp,'ALL',name)].append((t0,v))
            fam=('Penalty' if 'Penalty' in le else 'Simulation' if 'Simulation' in le else 'Short Football' if 'Short Football' in le else 'FC-championship' if le.startswith('FC 2') or le.startswith('FC2') or le.startswith('FC 26') else 'Masters' if 'Masters' in le else 'Rush/3x3/4x4' if any(x in le for x in ('3x3','4x4','5x5')) else None)
            if fam: rows[(sp,'FAMILY '+fam,name)].append((t0,v))
    ladder(17,9,10,tot,'TOTAL under')
    if sp not in SET:
        ladder(15,11,12,a,'INDIV1 under'); ladder(62,13,14,b,'INDIV2 under')
tests=[]
for k,v in rows.items():
    if len(v)<300: continue
    v.sort(); c=int(len(v)*0.6); d=[x[1] for x in v[:c]]; h=[x[1] for x in v[c:]]
    z=statistics.mean(d)/((statistics.pstdev(d) or 1e-9)/math.sqrt(len(d))); zh=statistics.mean(h)/((statistics.pstdev(h) or 1e-9)/math.sqrt(len(h)))
    tests.append((sf(z),k,len(d),statistics.mean(d)*100,z,len(h),statistics.mean(h)*100,zh))
tests.sort(); M=len(tests); kmax=0
for i,t in enumerate(tests,1):
    if t[0]<=0.10*i/M: kmax=i
print('tests',M,'BH survivors',kmax)
names={1:'Football',2:'IceHockey',3:'Basketball',10:'TableTennis',85:'FIFA/Esoccer',91:'eBasketball',89:'eHockey',103:'MortalKombat',144:'PES',6:'Volleyball',4:'Tennis',16:'Badminton',8:'Handball'}
print('sport|league|market | DISC N d(pp) z | HOLD N d(pp) z   (d>0 => Under wins more often than the no-vig price says)')
for p,k,nd,md,zd,nh,mh,zh in tests[:max(kmax,0)+16]:
    f='*' if md*mh>0 and abs(zh)>1.5 else ' '
    print(f"{f}{names.get(k[0],k[0])}|{k[1][:32]}|{k[2]} | {nd} {md:+.1f} z{zd:+.1f} | {nh} {mh:+.1f} z{zh:+.1f}")

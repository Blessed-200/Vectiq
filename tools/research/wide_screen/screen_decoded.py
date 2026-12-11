import sys,pickle,collections,math
sys.path.insert(0,'.'); import wlib
GAMES=pickle.load(open('GAMES.pkl','rb')); G,R=pickle.load(open('GR.pkl','rb'))
EXC={10,82,198,268,254,146,153,167,188,236,257,258,284,287,274,301,292,199,306,304}
def feats(a,b,per):
    f={'total':a+b,'margin':a-b,'home':a,'away':b}
    if per and len(per)>=2:
        f.update(p1tot=per[0][0]+per[0][1],p2tot=per[1][0]+per[1][1],p1mar=per[0][0]-per[0][1],p2mar=per[1][0]-per[1][1],p1home=per[0][0],p1away=per[0][1],p2home=per[1][0],p2away=per[1][1])
    return f
# outcome of a bet: 1 win,0 lose,None push ; rule over/under/hc(v+P>0)/hcn(-v+P>0 i.e. P-v>0)
def res(rule,v,P):
    if rule=='over': x=v-P
    elif rule=='under': x=P-v
    elif rule=='hc': x=v+P
    else: x=P-v
    return None if x==0 else (1 if x>0 else 0)
RULES=['over','under','hc','hcn']
data=collections.defaultdict(list)
for gid,(ts,sp,le,ents) in GAMES.items():
    if sp in EXC or gid not in R: continue
    ps=wlib.parse_score(R[gid]['score'])
    if not ps or ps[2] is None: continue
    f=feats(*ps)
    for g,t,P,C in ents:
        if P is None or C<=1.01 or (P*2)%1!=0 and (P*4)%1!=0: continue
        if (P*2)%1!=0: continue   # skip quarter lines
        data[(sp,g,t)].append((ts,gid,f,P,C))
print('keys',len(data))
out=[]
for key,rs in data.items():
    if len(rs)<400: continue
    rs.sort(key=lambda r:r[0]); k=int(len(rs)*0.6); D,H=rs[:k],rs[k:]
    best=None
    for fn in rs[0][2]:
        for rl in RULES:
            w=[];q=[]
            for r in D:
                if fn not in r[2]: break
                o=res(rl,r[2][fn],r[3])
                if o is not None: w.append(o); q.append(1/r[4])
            else:
                if len(w)<200: continue
                n=len(w); mw=sum(w)/n; mq=sum(q)/n
                cov=sum((a-mw)*(b-mq) for a,b in zip(w,q)); sw=sum((a-mw)**2 for a in w); sq=sum((b-mq)**2 for b in q)
                c=cov/math.sqrt(sw*sq) if sw*sq>0 else 0
                rr=sum((r[4]-1) if o2 else -1 for r,o2 in [(r,res(rl,r[2][fn],r[3])) for r in D] if o2 is not None)/n
                if not (-0.12<=rr<=0.05): continue
                if best is None or c>best[0]: best=(c,fn,rl)
    if not best or best[0]<0.2: continue
    _,fn,rl=best
    def roi(S):
        pl=collections.defaultdict(float);n=0
        for ts,gid,f,P,C in S:
            if fn not in f: continue
            o=res(rl,f[fn],P)
            if o is None: continue
            pl[gid]+= (C-1) if o else -1; n+=1
        if n<30: return n,0,0,0
        v=list(pl.values()); m=sum(v)/len(v); sd=math.sqrt(sum((x-m)**2 for x in v)/max(1,len(v)-1))
        return n,sum(pl.values())/n, (m/(sd/math.sqrt(len(v))) if sd>0 else 0), len(v)
    d=roi(D); h=roi(H)
    out.append((key,best,d,h))
print('tested',len(out))
# stats on holdout; split by price side: also all bets
import math
def p(z): return math.erfc(abs(z)/math.sqrt(2))
res_l=sorted(out,key=lambda o:-o[3][2])
m=len(out)
print('plausible-gate; top by holdout z (mapping fixed on discovery):')
for i,(k,b,d,h) in enumerate(res_l[:25]):
    pv=p(h[2]); print(k,b[1],b[2],f"corr={b[0]:.2f} | disc N={d[0]} ROI={d[1]*100:+.1f}% z={d[2]:.1f} | hold N={h[0]} ROI={h[1]*100:+.1f}% z={h[2]:.1f} p={pv:.4f} BHthr={0.1*(i+1)/m:.4f}")
pos=sum(1 for o in out if o[3][2]>0); print('holdout z>0 in',pos,'of',m)

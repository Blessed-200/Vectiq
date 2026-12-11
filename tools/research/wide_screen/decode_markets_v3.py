import sys,pickle,collections,math,random
sys.path.insert(0,'.'); import wlib
G,R=pickle.load(open('G2.pkl','rb'))
EXC={10,82,198,268,254,146,153,167,188,236,257,258,284,287,274,301,292,199,306,304}
random.seed(1)
def pfeat(a,b): return {'tot':a+b,'mar':a-b,'h':a,'a':b,'max':max(a,b),'min':min(a,b)}
PRED={'over':lambda v,P:v>P,'under':lambda v,P:v<P,'ge':lambda v,P:v>=P,'le':lambda v,P:v<=P,'eq':lambda v,P:v==P,'hc':lambda v,P:v+P>0,'hcn':lambda v,P:P-v>0}
def cands(si,ps,per,pnums,P):
    """yield (name, outcome in {1,0,None}) for quote with parameter P. features come from main (si=0) or period pnums[si-1]"""
    a,b=ps[0],ps[1]
    if si>0:
        j=pnums[si-1] if si-1<len(pnums) else None
        if not per or j is None or j>len(per): return
        a,b=per[j-1]
    f=pfeat(a,b)
    if P is None:
        for fn,v in f.items():
            yield (fn+':gt0',1 if v>0 else 0); yield (fn+':eq0',1 if v==0 else 0); yield (fn+':lt0',1 if v<0 else 0)
        yield ('tot:odd',f['tot']%2); yield ('btts',1 if a>0 and b>0 else 0); yield ('btts_no',0 if (a>0 and b>0) else 1)
        return
    if (P*2)%1==0:
        for fn in ('tot','mar','h','a'):
            for rn,rl in PRED.items():
                v=f[fn]
                x=rl(v,P)
                if rn in('over','under','hc','hcn') and v==P and rn in('over','under'): yield (fn+':'+rn,None)
                elif rn in('hc','hcn') and v+P==0 if rn=='hc' else (P-v==0 if rn=='hcn' else False): yield (fn+':'+rn,None)
                else: yield (fn+':'+rn,1 if x else 0)
    # period-index / pair encodings
    if per and P==int(P) and 1<=P<=len(per) and si==0:
        pa,pb=per[int(P)-1]; g=pfeat(pa,pb)
        for fn,v in g.items():
            yield ('perP.'+fn+':gt0',1 if v>0 else 0); yield ('perP.'+fn+':eq0',1 if v==0 else 0); yield ('perP.'+fn+':lt0',1 if v<0 else 0)
    pi=int(P); pf=round((P-pi)*1000)
    for n1 in ('tot','h','a','max','min'):
        yield ('pair.'+n1+'=int',1 if f[n1]==pi else 0)
        for n2 in ('h','a','max','min','mar'):
            if n1!=n2: yield ('pair.'+n1+'=int,'+n2+'=frac',1 if (f[n1]==pi and f[n2]==pf) else 0)
def build():
    rows=collections.defaultdict(list)
    ng=0
    for gid,g in G.items():
        sp=g['sp']
        if sp in EXC or gid not in R: continue
        ps=wlib.parse_score(R[gid]['score'])
        if not ps: continue
        ng+=1
        t,e,pn=g['first']; per=ps[2]
        S1=collections.defaultdict(lambda:[0.0,0]); S2=collections.defaultdict(lambda:[0.0,0])
        for (si,gg,tt,P),C in e.items():
            k1=(si,gg,abs(P) if P is not None else None); S1[k1][0]+=1/C; S1[k1][1]+=1
            S2[(si,gg)][0]+=1/C; S2[(si,gg)][1]+=1
        for (si,gg,tt,P),C in e.items():
            a=S1[(si,gg,abs(P) if P is not None else None)]
            qn=(1/C)/a[0] if a[1]>=2 else (1/C)/S2[(si,gg)][0]
            rows[(sp,'m' if si==0 else 'p',gg,tt)].append((t,gid,si,P,C,ps,pn,qn))
    print('games with result and detail',ng,'keys',len(rows)); return rows
def main():
    rows=build(); out=[]
    for key,rs in rows.items():
        if len(rs)<400: continue
        rs.sort(key=lambda r:r[0]); k=int(len(rs)*0.6); D,H=rs[:k],rs[k:]
        samp=random.sample(D,min(len(D),2500))
        agg=collections.defaultdict(lambda:[0,0.0,0.0,[],[]])
        for t,gid,si,P,C,ps,pn,qn in samp:
            for nm,o in cands(si,ps,ps[2],pn,P):
                if o is None: continue
                a=agg[nm]; a[0]+=1; a[1]+=(o-qn)**2; a[2]+=(o-qn); a[3].append(o); a[4].append(qn)
        best=None
        for nm,a in agg.items():
            n=a[0]
            if n<150: continue
            bias=a[2]/n; brier=a[1]/n
            if abs(bias)>0.02: continue
            if best is None or brier<best[0]: best=(brier,nm,bias)
        if not best: continue
        # skill: compare against Brier of the always-q baseline variance: require brier < 0.2
        if best[0]>0.2: continue
        _,nm,_=best
        def ev(S):
            pl=collections.defaultdict(float);n=0
            for t,gid,si,P,C,ps,pn,qn in S:
                for nm2,o in cands(si,ps,ps[2],pn,P):
                    if nm2==nm:
                        if o is None: break
                        pl[gid]+=(C-1) if o else -1; n+=1; break
            if n<30: return (n,0,0)
            v=list(pl.values()); m=sum(v)/len(v); sd=math.sqrt(sum((x-m)**2 for x in v)/max(1,len(v)-1))
            return (n,sum(pl.values())/n,m/(sd/math.sqrt(len(v))) if sd>0 else 0)
        out.append((key,best,ev(D),ev(H)))
    pickle.dump(out,open('dec3_out.pkl','wb'))
    out.sort(key=lambda o:-o[3][2])
    print('decoded',len(out))
    for key,b,d,h in out[:40]:
        print(key,b[1],f"brier={b[0]:.3f} bias={b[2]:+.3f} | disc N={d[0]} ROI={d[1]*100:+.1f}% z={d[2]:.1f} | hold N={h[0]} ROI={h[1]*100:+.1f}% z={h[2]:.1f}")
main()

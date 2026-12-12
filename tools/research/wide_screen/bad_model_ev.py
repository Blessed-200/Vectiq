import pickle,collections,math,sys,numpy as np
sys.path.insert(0,'.'); from rally import set_dist
F,OUT,Q,first=pickle.load(open('BADQ.pkl','rb')); players,s,H=pickle.load(open('badstr.pkl','rb')); ix={p:i for i,p in enumerate(players)}
rng=np.random.default_rng(7); NS=150000
cache={}
def sample(p):
    key=round(p,4)
    if key in cache: return cache[key]
    D=set_dist(key); ks=list(D); pr=np.array([D[k] for k in ks]); pr/=pr.sum()
    A=np.array([k[0] for k in ks]); B=np.array([k[1] for k in ks])
    idx=rng.choice(len(ks),size=(NS,3),p=pr)
    a=A[idx]; b=B[idx]                       # NS x 3
    w=(a>b)
    sa=w[:,0].astype(int)+w[:,1]; sb=2-sa if True else 0
    two=(w[:,0]==w[:,1])                     # decided in 2 sets
    third=~two
    sa=np.where(two,2*w[:,0],1+w[:,2]); sb=np.where(two,2*(~w[:,0]),1+(~w[:,2]))
    valid=np.stack([np.ones(NS,bool),np.ones(NS,bool),third],1)
    ma=(a*valid).sum(1); mb=(b*valid).sum(1)
    cache[key]=dict(a=a,b=b,valid=valid,sa=sa,sb=sb,ma=ma,mb=mb); return cache[key]
def prob(smp,scope,G,T,P):
    if scope==0:
        a,b,sa,sb=smp['ma'],smp['mb'],smp['sa'],smp['sb']; ok=np.ones(NS,bool)
    else:
        a,b=smp['a'][:,scope-1],smp['b'][:,scope-1]; ok=smp['valid'][:,scope-1]; sa=sb=None
    tot=a+b; mar=a-b
    def m(x): return float(np.mean(x&ok)/np.mean(ok)) if ok.mean()>0 else float('nan')
    if G==1: return m(a>b) if scope else m(sa>sb) if T==1 else (m(a<b) if scope else m(sa<sb))
    if G==4: return m(tot>P) if T==9 else m(tot<P)
    if G==3: return m(mar+P>0) if T==7 else m(-mar+P>0)
    if G==5: return m(a>P) if T==11 else m(a<P)
    if G==6: return m(b>P) if T==13 else m(b<P)
    if G==22: return m(tot%2==1) if T==182 else m(tot%2==0)
    if G==113 and scope==0: return m(sa-sb+P>0) if T==732 else m(sb-sa+P>0)
    if G==180 and scope==0: nsets=sa+sb; return m(nsets>P) if T==971 else m(nsets<P)
    return None
H_by={}
for o in OUT: H_by[o[0]]=o
rows=[]
for gid,(t,d) in first.items():
    p1,p2=d['O1'],d['O2']
    p=1/(1+math.exp(-(s[ix[p1]]-s[ix[p2]]+H))); smp=sample(p)
    for (scope,G,T,P,C) in Q[gid]:
        pm=prob(smp,scope,G,T,P)
        if pm is None: continue
        rows.append((gid,scope,G,T,P,C,pm))
pickle.dump(rows,open('badrows.pkl','wb')); print(len(rows),'priced quotes')
# compare model prob to house implied (per market, 2-way vig-free)
grp=collections.defaultdict(list)
byg=collections.defaultdict(dict)
for gid,sc,G,T,P,C,pm in rows: byg[(gid,sc,G)][(T,P)]=(C,pm)
agg=collections.defaultdict(lambda:[0,0.0,0.0,0.0])
for (gid,sc,G),dd in byg.items():
    for (T,P),(C,pm) in dd.items():
        ev=C*pm-1; a=agg[(min(sc,1),G,T)]; a[0]+=1; a[1]+=ev; a[2]+=pm-1/C; a[3]+=(1/C)
for k,a in sorted(agg.items()): print('scope',k[0],'G',k[1],'T',k[2],'N',a[0],'mean model EV %+.1f%%'%(a[1]/a[0]*100),'mean(model p - 1/C) %+.3f'%(a[2]/a[0]))

import pickle,collections,math,numpy as np
F,OUT,Q,first=pickle.load(open('BADQ.pkl','rb'))
rng=np.random.default_rng(11); NS=300000; L=60
def sim(p):
    w=rng.random((NS,L))<p               # True = home wins rally
    ca=np.cumsum(w,1); cb=np.cumsum(~w,1)
    done=((ca>=21)|(cb>=21))&(np.abs(ca-cb)>=2)|(ca>=30)|(cb>=30)
    end=done.argmax(1)                  # first index set over
    a=ca[np.arange(NS),end]; b=cb[np.arange(NS),end]
    return w,ca,cb,end,a,b
def streak_max(w,end,who=None):
    # longest run of consecutive rally wins by one side (who None = either) within set
    n=w.shape[1]; best=np.zeros(NS,int); cur=np.zeros(NS,int); prev=np.zeros(NS,bool)
    idx=np.arange(n)[None,:]; valid=idx<=end[:,None]
    for j in range(n):
        v=valid[:,j]; x=w[:,j]
        same=(x==prev)&(j>0)
        cur=np.where(same,cur+1,1); prev=x
        if who is None: m=cur
        elif who=='h': m=np.where(x,cur,0)
        else: m=np.where(~x,cur,0)
        best=np.where(v&(m>best),m,best)
    return best
def feats(p):
    w,ca,cb,end,a,b=sim(p); f={'a':a,'b':b,'end':end}
    for k in (4,8,12,16,20):
        ok=end+1>=k; f[('lead',k)]=(np.where(ok,ca[:,k-1]-cb[:,k-1],0),ok)
    for m in (5,10,15):
        fa=np.where((ca>=m).any(1),(ca>=m).argmax(1),99); fb=np.where((cb>=m).any(1),(cb>=m).argmax(1),99); f[('race',m)]=(fa<fb,fa>fb)
    f['smax']=streak_max(w,end); f['hmax']=streak_max(w,end,'h'); f['amax']=streak_max(w,end,'a')
    return f
import sys
players,s,H=pickle.load(open('badstr.pkl','rb')); ix={p:i for i,p in enumerate(players)}
cache={}
def get(p):
    k=round(p,3)
    if k not in cache: cache[k]=feats(k)
    return cache[k]
rows=collections.defaultdict(list)
for gid,(t,d) in first.items():
    p=1/(1+math.exp(-(s[ix[d['O1']]]-s[ix[d['O2']]]+H))); f=get(p)
    for scope,G,T,P,C in Q[gid]:
        if scope!=1 or G in(1,3,4,5,6,22): continue
        pm={}
        if G==95: pm[('race home first',)]=f[('race',int(P))][0].mean() if T==1868 else f[('race',int(P))][1].mean()
        if G==172:
            ld,ok=f[('lead',int(P))]; n=ok.mean()
            pm[('lead after P pts',)]={883:(ld>0)&ok,884:(ld==0)&ok,885:(ld<0)&ok}[T].sum()/ok.sum()
        if G in(591,433,112):
            for nm in('smax','hmax','amax'):
                v=(f[nm]>=int(P)).mean(); pm[(nm+'>=P',)]=v if T in(2235,1782,1774) else 1-v
        if G==33 and T==731:
            P_=round(P,3); w_=int(P_); l=round((P_-w_)*1000)
            if w_==21 and l<=19: pm[('exact h21:l',)]=((f['a']==21)&(f['b']==l)).mean()
            elif l==21: pm[('exact a21',)]=((f['b']==21)&(f['a']==w_)).mean()
        for k,v in pm.items(): rows[(G,T,k)].append((P,C,v))
print('G,T,def: n  mean(model p)  mean(1/C)  ratio')
for key,v in sorted(rows.items()):
    if len(v)<20: continue
    mp=sum(x[2] for x in v)/len(v); mi=sum(1/x[1] for x in v)/len(v); print(key,len(v),'%.3f %.3f ratio %.2f'%(mp,mi,mp/mi))

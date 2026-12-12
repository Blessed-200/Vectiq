import math,collections,pickle
from functools import lru_cache
def set_dist(p,cap=30,tgt=21):
    """exact distribution of final (a,b) for a rally set where P(a wins rally)=p"""
    D={}
    @lru_cache(None)
    def f(a,b):
        # prob of reaching (a,b) from (0,0)
        if a==0 and b==0: return 1.0
        s=0.0
        if a>0:
            pa,pb=a-1,b
            if not term(pa,pb): s+=f(pa,pb)*p
        if b>0:
            pa,pb=a,b-1
            if not term(pa,pb): s+=f(pa,pb)*(1-p)
        return s
    def term(a,b):
        if a>=cap or b>=cap: return True
        if (a>=tgt or b>=tgt) and abs(a-b)>=2: return True
        return False
    for a in range(0,cap+1):
        for b in range(0,cap+1):
            if term(a,b) and (a>b)!=(a<b):
                pr=f(a,b)
                if pr>0: D[(a,b)]=pr
    return D
if __name__=='__main__':
    F,OUT,Q,first=pickle.load(open('BADQ.pkl','rb'))
    emp=collections.Counter(); 
    for o in OUT:
        for a,b in o[5]: emp[(a,b)]+=1
    n=sum(emp.values()); print('sets',n)
    best=None
    for p in [0.5+0.0025*k for k in range(-6,7)]:
        D=set_dist(p); 
        ll=sum(emp[k]*math.log(D.get(k,1e-12)) for k in emp)
        print(round(p,4),round(ll,1)); 
        if best is None or ll>best[0]: best=(ll,p)
    p=0.5; D=set_dist(0.5)
    print('sum prob',sum(D.values()))
    chi=0;dfc=0
    for k in sorted(set(emp)|set(D)):
        e=D.get(k,0)*n
        if e>=5: chi+=(emp[k]-e)**2/e; dfc+=1
    print('chi2',round(chi,1),'cells',dfc)
    for k in [(21,19),(21,18),(21,17),(21,10),(19,21),(22,20),(23,21),(30,29),(29,30)]:
        print(k,emp[k],round(D.get(k,0)*n,1))

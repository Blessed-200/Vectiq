import pickle,collections,math,sys,numpy as np
sys.path.insert(0,'.'); from rally import set_dist
F,OUT,Q,first=pickle.load(open('BADQ.pkl','rb'))
# 1) player strengths from rally points: p(i beats j)=sigmoid(s_i-s_j)
players=sorted({o[1] for o in OUT}|{o[2] for o in OUT}); ix={p:i for i,p in enumerate(players)}
pairs=collections.defaultdict(lambda:[0,0])  # ordered (i,j): points i, points j
for o in OUT:
    a=sum(p for p,q in o[5]); b=sum(q for p,q in o[5]); k=(ix[o[1]],ix[o[2]]); pairs[k][0]+=a; pairs[k][1]+=b
s=np.zeros(len(players)); H=0.0
for it in range(2000):
    g=np.zeros_like(s); gh=0.0
    for (i,j),(a,b) in pairs.items():
        p=1/(1+math.exp(-(s[i]-s[j]+H))); n=a+b; g[i]+=a-n*p; g[j]-=a-n*p; gh+=a-n*p
    s+=g/ (sum(a+b for a,b in pairs.values())/8)*0.5; H+=gh/sum(a+b for a,b in pairs.values())*0.5
    s-=s.mean()
print('strengths (logit pts):',{players[i]:round(s[i],4) for i in range(len(players))},'home adv',round(H,4))
def pr(i,j): return 1/(1+math.exp(-(s[ix[i]]-s[ix[j]]+H)))
pickle.dump((players,s,H),open('badstr.pkl','wb'))

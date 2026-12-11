import sys,pickle,collections,math
sys.path.insert(0,'.'); import wlib
GAMES=pickle.load(open('GAMES.pkl','rb')); G,R=pickle.load(open('GR.pkl','rb'))
SPORTS=set(int(x) for x in sys.argv[1].split(','))
def feats(a,b,per):
    f={'total':a+b,'margin':a-b,'home':a,'away':b}
    if per and len(per)>=2:
        f['p1tot']=per[0][0]+per[0][1]; f['p2tot']=per[1][0]+per[1][1]; f['p1mar']=per[0][0]-per[0][1]; f['p2mar']=per[1][0]-per[1][1]; f['p1home']=per[0][0]; f['p1away']=per[0][1]; f['p2home']=per[1][0]; f['p2away']=per[1][1]
    f['btts']=1 if (a>0 and b>0) else 0
    f['odd']=(a+b)%2
    return f
RULES={'over':lambda v,P:v>P,'under':lambda v,P:v<P,'hc':lambda v,P:v+P>0,'hc_neg':lambda v,P:-v+P>0,'gt0':lambda v,P:v>0,'eq0':lambda v,P:v==0,'lt0':lambda v,P:v<0,'is1':lambda v,P:v==1,'is0':lambda v,P:v==0}
rows=collections.defaultdict(list)   # (G,T) -> [(feats, P, C)]
n=0
for gid,(ts,sp,le,ents) in GAMES.items():
    if sp not in SPORTS or gid not in R: continue
    ps=wlib.parse_score(R[gid]['score'])
    if not ps or ps[2] is None: continue
    f=feats(*ps); n+=1
    for g,t,P,C in ents: rows[(g,t)].append((f,P,C))
print('games used',n)
def corr(x,y):
    mx=sum(x)/len(x); my=sum(y)/len(y); sx=math.sqrt(sum((a-mx)**2 for a in x)); sy=math.sqrt(sum((b-my)**2 for b in y))
    return sum((a-mx)*(b-my) for a,b in zip(x,y))/(sx*sy) if sx*sy>0 else 0
out=[]
for (g,t),rs in rows.items():
    if len(rs)<300: continue
    hasP=sum(1 for r in rs if r[1] is not None)/len(rs)>0.5
    best=None
    for fname in rs[0][0]:
        for rn,rule in RULES.items():
            if hasP and rn in('gt0','eq0','lt0','is1','is0'): continue
            if not hasP and rn in('over','under','hc','hc_neg'): continue
            try: w=[1.0 if rule(r[0].get(fname,0),r[1] if r[1] is not None else 0) else 0.0 for r in rs]
            except Exception: continue
            q=[1/r[2] for r in rs]
            c=corr(q,w); m=sum(wi-qi for wi,qi in zip(w,q))/len(w)
            if best is None or c>best[0]: best=(c,fname,rn,m,sum(w)/len(w))
    out.append((len(rs),g,t,hasP,best))
out.sort(reverse=True)
print('G,T | quotes | lines? | best mapping (function,rule) corr(win,1/C) | mean(win-1/C)')
for nq,g,t,hp,b in out[:60]:
    if b: print(f"G{g} T{t} | {nq} | {'P' if hp else '-'} | {b[1]}:{b[2]} corr={b[0]:.2f} resid={b[3]*100:+.1f}pp win={b[4]*100:.0f}%")

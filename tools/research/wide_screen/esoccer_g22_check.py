import sys,pickle,collections,math
sys.path.insert(0,'.'); import wlib
G,R=pickle.load(open('G2.pkl','rb'))
rows=[]
for gid,g in G.items():
    if g['sp']!=85 or gid not in R: continue
    ps=wlib.parse_score(R[gid]['score'])
    if ps and ps[2]: rows.append((g['first'][0],gid,g['first'][1],g['first'][2],ps))
rows.sort(key=lambda r:r[0]); n=len(rows); print(n,'games with halves'); 
print('sample per:',rows[0][4], 'pn',rows[0][3])
res=collections.defaultdict(list)
prices=collections.Counter()
for i,(t,gid,e,pn,ps) in enumerate(rows):
    per=ps[2]
    for (si,gg,tt,P),c in e.items():
        if gg!=22 or tt not in(182,183): continue
        if si==0: a,b=ps[0],ps[1]
        else:
            j=pn[si-1] if si-1<len(pn) else None
            if j is None or j>len(per): continue
            a,b=per[j-1]
        tot=a+b
        prices[round(c,2)]+=1
        for nm,w in(('odd',tot%2==1),('even',tot%2==0),('a>0',b>0),('h>0',a>0),('btts',a>0 and b>0)):
            res[(si,tt,nm)].append((i,(c-1) if w else -1))
def st(v):
    if len(v)<30: return f'N={len(v)}'
    m=sum(v)/len(v); sd=math.sqrt(sum((x-m)**2 for x in v)/(len(v)-1)); return f'N={len(v)} ROI {m*100:+.1f}% z={m/(sd/math.sqrt(len(v))):.1f}'
print(prices.most_common(5))
for k in sorted(res):
    v=res[k]; cut=int(n*.6); d=[x for i,x in v if i<cut]; h=[x for i,x in v if i>=cut]
    print(k,'all',st([x for _,x in v]),'| disc',st(d),'| hold',st(h))

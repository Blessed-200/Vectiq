import sys,pickle,collections,math
sys.path.insert(0,'.'); import wlib
G,R=pickle.load(open('G2.pkl','rb'))
rows=[]
for gid,g in G.items():
    if g['sp']!=85 or gid not in R: continue
    ps=wlib.parse_score(R[gid]['score'])
    if ps: rows.append((g['first'][0],gid,g['first'][1],ps))
rows.sort(key=lambda r:r[0]); n=len(rows); cut=int(n*.6)
def val(T,ps): return {9:ps[0]+ps[1],10:ps[0]+ps[1],11:ps[0],12:ps[0],13:ps[1],14:ps[1]}[T]
def stat(v):
    if len(v)<30: return f'N={len(v)}'
    m=sum(v)/len(v); sd=math.sqrt(sum((x-m)**2 for x in v)/(len(v)-1)); return f'N={len(v)} ROI {m*100:+.1f}% z={m/(sd/math.sqrt(len(v))):.1f}'
for T in (9,10,11,12,13,14):
    g=4 if T in(9,10) else (5 if T in(11,12) else 6)
    by=collections.defaultdict(lambda:([],[]))
    for i,(t,gid,e,ps) in enumerate(rows):
        for (si,gg,tt,P),c in e.items():
            if si==0 and gg==g and tt==T and P is not None:
                v=val(T,ps); x=(v-P) if T%2==1 else (P-v)
                if x==0: continue
                o=(c-1) if x>0 else -1
                by[P][0 if i<cut else 1].append(o)
    print('G',g,'T',T)
    for P in sorted(by):
        d,h=by[P]
        if len(d)+len(h)>300: print('  line',P,'disc',stat(d),'| hold',stat(h))

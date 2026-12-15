import pickle,numpy as np,pandas as pd
F,L=pickle.load(open('/home/claude/data/otros.pkl','rb'))
rows=[]
for g,(t,q,lg) in F.items():
    if g not in L or 'China' in (lg or '') or 'Super' in (lg or ''): continue
    sets=[((p.get('Value') or {}).get('S1',0),(p.get('Value') or {}).get('S2',0)) for p in L[g][1]]
    if sum(max(a,b)>=11 and abs(a-b)>=2 for a,b in sets)!=len(sets) or max(sum(a>b for a,b in sets),sum(b>a for a,b in sets))<4: continue
    fin={'tot':sum(a+b for a,b in sets),'p1':sum(a for a,b in sets),'p2':sum(b for a,b in sets)}
    for mk,(G,o,u) in {'tot':(17,9,10),'p1':(15,11,12),'p2':(62,13,14)}.items():
        lad={}
        for gg,tt,P,C,B in q:
            if gg==G and P is not None and not B and C and C>1: lad.setdefault(P,{})[tt]=C
        lad=sorted((P,v[o],v[u]) for P,v in lad.items() if o in v and u in v)
        if not lad: continue
        cand=[x for x in lad if 1.5<=x[2]<=2.7]
        if not cand: continue
        main=min(lad,key=lambda x:abs(x[1]-x[2])); low=cand[0]
        for kind,(P,ov,un) in (('principal',main),('mas baja',low)):
            if fin[mk]==P: continue
            y=fin[mk]<P; imp=(1/un)/(1/un+1/ov)
            rows.append(dict(g=g,t=t,mk=mk,kind=kind,line=P,price=un,y=int(y),u=un-1 if y else -1,imp=imp,n=len(lad)))
d=pd.DataFrame(rows); d['wk']=pd.to_datetime(d.t-10*3600000,unit='ms').dt.strftime('%V'); d['per']=np.where(d.wk<'50','27nov-6dic','7-14dic')
d['mercado']=d.mk.map({'tot':'total partido','p1':'total jugador 1','p2':'total jugador 2'})
print('UNDER a ciegas antes de empezar (sin modelo)')
print(d.groupby(['mercado','kind','per']).agg(n=('u','size'),rend=('u','mean'),gana=('y','mean'),cuota=('price','mean'),prob_casa=('imp','mean'),lineas=('n','mean')).round(3).to_string())
x=d[d.kind=='principal'].pivot_table(index='g',columns='mk',values='u').dropna()
print('\ncorrelacion de resultados en el mismo partido'); print(x.corr().round(2).to_string())

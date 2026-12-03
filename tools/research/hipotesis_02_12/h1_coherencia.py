import pandas as pd, numpy as np
raw=pd.read_pickle('an9/coh_raw.pkl'); f=pd.read_pickle('an7/finals.pkl'); m=pd.read_parquet('zipx/results/matches.parquet').set_index('gid')
def fitc(L,aref):
    ln,pu=L; lg=np.log(np.clip(pu,1e-3,1-1e-3)/(1-np.clip(pu,1e-3,1-1e-3)))
    if len(ln)>=2 and ln.max()>ln.min():
        a,b=np.polyfit(ln,lg,1)
        if a>0.005: return -b/a,a
    return ln[0]+lg[0]/aref, aref     # una sola línea: desplazamiento con pendiente de referencia
# pendientes de referencia por grupo
sl={0:[],1:[],2:[]}
for (g,k),(ts,T,H,A,_,_) in list(raw.items())[:20000]:
    for i,L in enumerate((T,H,A)):
        if len(L[0])>=2:
            a=np.polyfit(L[0],np.log(np.clip(L[1],1e-3,1-1e-3)/(1-np.clip(L[1],1e-3,1-1e-3))),1)[0]
            if 0.005<a<1: sl[i].append(a)
aref=[float(np.median(sl[i])) if sl[i] else 0.07 for i in range(3)]; print('pendiente de referencia (total, ind1, ind2):',np.round(aref,3))
rows=[]
for (g,k),(ts,T,H,A,_,_) in raw.items():
    cT,aT=fitc(T,aref[0]); cH,_=fitc(H,aref[1]); cA,_=fitc(A,aref[2]); rows.append((g,k,ts,cT,aT,cH,cA))
D=pd.DataFrame(rows,columns=['gid','k','ts','cT','aT','cH','cA']); D['coh']=D.cT-(D.cH+D.cA); D['final']=D.gid.map(f.final); D['league']=D.gid.map(m.league).str.replace('Masters. ','',regex=False)
D['y']=D.final-D.cT; D['dayn']=((D.ts-36_000_000)//86_400_000).astype(int); D['hnorm']=(D.cH-D.cA)
D=D[(D.cT>40)&(D.cT<260)&(D.coh.abs()<30)].copy(); D.to_pickle('an9/coh.pkl')
print('estados',len(D),'con final',D.final.notna().sum()); print(D.groupby('k').coh.describe().round(2).to_string())
print(D.groupby('league').coh.agg(['mean','std','size']).round(2).sort_values('size',ascending=False).head(8).to_string())
E=D[D.final.notna()&(D.y.abs()<80)].copy()
print('\ncorr(coh,y) por etapa:',{k:round(g.coh.corr(g.y),3) for k,g in E.groupby('k')})

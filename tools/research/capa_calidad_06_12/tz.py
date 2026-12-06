import pickle, pandas as pd, numpy as np, collections
pd.set_option('display.width',230); pd.set_option('display.max_rows',100)
A=pickle.load(open('tx.pkl','rb'))
print(len(A),collections.Counter(v['sls'] for v in A.values()).most_common(6))
rows=[]
for gid,v in A.items():
    if not v['lad'] or not v.get('last'): continue
    ps=v['last']; rows.append(dict(gid=gid,lg=v['lg'],tl=v['tl']/1000,fs=max(v['fs']),nsets=len(ps),tot=sum(a+b for a,b in ps),lad=v['lad'],o1=v['o1'],o2=v['o2'],ladt=v['ladt']/1000,start=v['start']))
D=pd.DataFrame(rows)
need=D[D.fs>=2].groupby('lg').fs.agg(lambda s:s.value_counts().index[0])
D['need']=D.lg.map(need); tmax=D.tl.max()
D['fin']=(D.fs>=D.need)&(D.tl<tmax-3600)&(D.nsets>=D.need)
print('con escalera prepartido:',len(D),' terminados:',int(D.fin.sum()))
def rg(lad):
    a=np.array(lad); return a
out=[]
for r in D[D.fin].itertuples():
    a=np.array(r.lad); i=int(np.argmin(abs(a[:,1]-a[:,2])))   # peldaño principal (cuotas más parejas)
    ov,un=a[i,1],a[i,2]; pu=(1/un)/(1/un+1/ov); centre=a[i,0]+0.5*0  # centro aprox = línea principal ajustada
    # centro interpolado: línea donde P(under)=0.5
    ps=[(l,(1/u)/(1/u+1/o)) for l,o,u in a]; ps.sort()
    c=a[i,0]
    for (l0,p0),(l1,p1) in zip(ps,ps[1:]):
        if (p0-0.5)*(p1-0.5)<=0 and p1!=p0: c=l0+(l1-l0)*(0.5-p0)/(p1-p0); break
    L=a[i,0]; row=dict(gid=r.gid,lg=r.lg,tot=r.tot,centro=c,linea=L,uP=un,oP=ov,under=float(r.tot<L),need=r.need,t=r.ladt)
    row['U_main']=(un-1) if r.tot<L else -1.0
    if i>0: l,o,u=a[i-1]; row['U_low']=(u-1) if r.tot<l else -1.0; row['low_line']=l
    if i<len(a)-1: l,o,u=a[i+1]; row['U_high']=(u-1) if r.tot<l else -1.0
    row['O_main']=(ov-1) if r.tot>L else -1.0
    out.append(row)
R=pd.DataFrame(out); R['resid']=R.tot-R.centro
R.to_pickle('R_ligas.pkl')
g=R.groupby('lg').agg(n=('gid','size'),vict=('need','first'),total_medio=('tot','mean'),centro=('centro','mean'),sesgo=('resid','mean'),sd=('resid','std'),precioU=('uP','mean'),U_main=('U_main','mean'),U_low=('U_low','mean'),O_main=('O_main','mean'))
g['ep']=g.sd/np.sqrt(g.n); g[['U_main','U_low','O_main']]*=100
print(g[g.n>=150].sort_values('n',ascending=False).round(2).to_string())

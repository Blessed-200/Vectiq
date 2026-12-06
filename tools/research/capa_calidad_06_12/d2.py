import sqlite3, pandas as pd, numpy as np, json, warnings; warnings.filterwarnings('ignore')
pd.set_option('display.width',230); pd.set_option('display.max_rows',200)
L='led9/'
mk=pd.read_pickle('lab2/mk_pool.pkl'); mk=mk[mk.league.str.contains('Masters',na=False)&(mk.k.isin([1,2]))]
ob={}
for g,k,d in sqlite3.connect(L+'st2.sqlite').execute("select game_id,k,data from obs where k in (1,2)"):
    try: j=json.loads(d); s=j.get('sets') or []
    except Exception: continue
    ob[(g,k)]=s
rows=[]
for r in mk.itertuples():
    s=ob.get((r.game_id,r.k))
    if not s: continue
    s=[x for x in s]; pts=sum(a+b for a,b in s); n=len(s); m1=abs(s[0][0]-s[0][1]); mlast=abs(s[-1][0]-s[-1][1]); plast=sum(s[-1])
    try: lad=json.loads(r.ladder)
    except Exception: continue
    for l,o,u in lad:
        rows.append((r.game_id,r.k,r.dia,r.sel,l-r.centre,l,o,u,r.final,pts,n,m1,mlast,plast,l-pts))
P=pd.DataFrame(rows,columns=['g','k','dia','sel','d','l','o','u','f','pts','n','m1','ml','pl','rem'])
P['U']=np.where(P.f<P.l,P.u-1,-1.0); P['O']=np.where(P.f>P.l,P.o-1,-1.0); P['h']=np.where(P.dia<=P.dia.median(),1,2)
print('filas',len(P),'partidos',P.g.nunique())
# rejilla de segmentos (todos los partidos Masters, elegidos o no) para OVER y UNDER
segs={}
P['dB']=pd.cut(P.d,[-40,-4,-2,0,2,4,40]); P['plB']=pd.cut(P.pl,[0,15,18,21,24,60]); P['mlB']=pd.cut(P.ml,[-1,3,6,9,30]); P['ptsB']=pd.cut(P.pts/P.n,[0,18,20,22,24,60])
out=[]
for kk in (1,2):
    X=P[P.k==kk]
    for fcols in (['dB'],['plB'],['mlB'],['ptsB'],['dB','plB'],['dB','mlB'],['dB','ptsB'],['ptsB','mlB']):
        for key,g in X.groupby(fcols,observed=True):
            if len(g)<250: continue
            for side in ('O','U'):
                a=g[g.h==1][side]; b=g[g.h==2][side]
                out.append(dict(k=kk,cols='+'.join(fcols),seg=str(key),side=side,n=len(g),juegos=g.g.nunique(),ROI=100*g[side].mean(),h1=100*a.mean(),h2=100*b.mean(),sel_pct=100*g.sel.mean()))
O=pd.DataFrame(out); print('segmentos explorados:',len(O))
best=O[(O.h1>8)&(O.h2>8)&(O.ROI>8)].sort_values('ROI',ascending=False); print('Segmentos con ROI>8% en AMBAS mitades:'); print(best.round(1).head(25).to_string(index=False))
print('\nOVER: mejores segmentos'); print(O[O.side=='O'].sort_values('ROI',ascending=False).head(8).round(1).to_string(index=False))
P.to_pickle('lab2/P_scan.pkl')

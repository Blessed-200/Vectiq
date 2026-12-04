import pandas as pd,numpy as np
S=pd.read_pickle('SETS.pkl'); G=pd.read_pickle('G.pkl'); B=pd.read_pickle('B_full.pkl')
LAM=20.0; HALF=30.0
names=sorted(set(S.a)|set(S.b)); ix={p:i for i,p in enumerate(names)}; P=len(names)
S['ia']=S.a.map(ix); S['ib']=S.b.map(ix); S['day']=S.ts/86.4e6
def fit(upto_day):
    X=S[S.day<upto_day]; 
    if len(X)<2000: return None
    w=0.5**((upto_day-X.day.values)/HALF); A=np.zeros((P,P))
    # d = s_a - s_b  -> fila x=e_a-e_b
    ia,ib=X.ia.values,X.ib.values
    np.add.at(A,(ia,ia),w); np.add.at(A,(ib,ib),w); np.add.at(A,(ia,ib),-w); np.add.at(A,(ib,ia),-w)
    A[np.diag_indices(P)]+=LAM; y=X.d.values; rhs=np.zeros(P); np.add.at(rhs,ia,w*y); np.add.at(rhs,ib,-w*y)
    return np.linalg.solve(A,rhs)
# ratings por día (reajuste diario con datos anteriores a ese día)
days=sorted(set((B.ats/86.4e6).astype(int))|set((G.ts1/86.4e6).astype(int)))
R={d:fit(d) for d in days}
G['dd']=(G.ts1/86.4e6).astype(int); G['ia']=G.a.map(ix); G['ib']=G.b.map(ix)
def feats(df,ia,ib,dd):
    ab=[];sm=[]
    for i,j,d in zip(ia,ib,dd):
        r=R.get(d)
        if r is None or pd.isna(i) or pd.isna(j): ab.append(np.nan); sm.append(np.nan)
        else: ab.append(abs(r[int(i)]-r[int(j)])); sm.append(r[int(i)]+r[int(j)])
    return ab,sm
G['mis'],G['sum']=feats(G,G.ia,G.ib,G.dd)
X=G.dropna(subset=['mis']).copy(); X=X[X.day>=X.day.min()+0]  # primeros días sin ratings ya quedan NaN
print('partidos con rating previo:',len(X),'| correlación mis vs total final: %.3f ; vs residuo pre-partido: %.3f ; vs residuo set1: %.3f'%(X.mis.corr(X.final),X.mis.corr(X.res0.where(X.res0.notna())),X.mis.corr(X.res1)))
X['q']=pd.qcut(X.mis,5,labels=False)
print(X.groupby('q').agg(mis=('mis','mean'),n=('final','size'),total=('final','mean'),res0=('res0','mean'),res1=('res1','mean'),corto=('final',lambda s:(s<=95).mean())).round(2))
G.to_pickle('G2.pkl')
import pickle; pickle.dump((R,ix),open('R.pkl','wb'))
# alertas
B['dd']=(B.ats/86.4e6).astype(int); gi=G.set_index(G.index)
B['ia']=B.game_id.map(G.ia); B['ib']=B.game_id.map(G.ib)
B['mis'],B['sum']=feats(B,B.ia,B.ib,B.dd)
Y=B.dropna(subset=['mis']).copy(); print('\nalertas con rating:',len(Y))
for leg in ['ST0','ST3','ST5']:
    y=Y[Y.leg==leg].copy(); y['q']=pd.qcut(y.mis,5,labels=False,duplicates='drop')
    print(leg); print(y.groupby('q').agg(mis=('mis','mean'),n=('u','size'),wr=('u',lambda s:(s>0).mean()),roi=('u','mean'),marg=('marg','mean')).round(3))
Y.to_pickle('Y_mis.pkl')

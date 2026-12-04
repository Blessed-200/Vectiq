import numpy as np, pandas as pd
S=pd.read_pickle('S.pkl'); W={'R1':1.47,'R2':1.08,'R3':1.01,'R4':1.33,'R5':.65,'R7':1.06,'R10':.98,'R12':.52,'R13':.72,'R37':1.19}
x=S[(~S.es_real)&(S.c>=2)].copy(); x=x[x.ts_ms>=pd.Timestamp('2026-11-28 10:00').value//10**6].sort_values('ts_ms'); x['w']=x.rule.map(W)
x['grp']=x.game_id.astype(str)+x.side+(x.ts_ms//60000).astype(str)
rep=x.loc[x.groupby('grp').w.idxmax()].sort_values('ts_ms'); m=rep.u.mean()
print('alertas consolidadas',len(rep),'ROI %.1f%%'%(m*100))
blk=(rep.ts_ms//(6*3600e3)).astype(int); B=[g.u.values for _,g in rep.groupby(blk)]; rng=np.random.default_rng(2)
def trip(edge,W_,th,N=1500,days=30):
    t=0;f=[]
    for _ in range(N):
        pick=rng.integers(0,len(B),days*4); s=np.concatenate([B[i] for i in pick])-m+edge; rm=np.convolve(s,np.ones(W_)/W_,'valid'); h=np.where(rm<th)[0]
        if len(h): t+=1; f.append(h[0]+W_)
    return t/N,(np.median(f) if f else np.nan)
print('ventana / umbral        +20% borde   +10% borde   0% borde (alerta en)')
for W_,th in [(200,-.05),(250,-.05),(300,-.05),(300,-.08),(400,-.05)]:
    a=trip(.2,W_,th);b=trip(.1,W_,th);z=trip(0,W_,th); print('%3d alertas ROI<%2.0f%%      %4.0f%%        %4.0f%%        %4.0f%% (mediana %d alertas ≈ %.1f días)'%(W_,th*100,a[0]*100,b[0]*100,z[0]*100,z[1],z[1]/142))

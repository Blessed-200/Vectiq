import numpy as np, pandas as pd
S=pd.read_pickle('S.pkl'); x=S[(~S.es_real)&(S.c>=2)].copy(); x=x[x.ts_ms>=pd.Timestamp('2026-11-28 10:00').value//10**6].sort_values('ts_ms')
blk=(x.ts_ms//(6*3600e3)).astype(int); B=[g.u.values for _,g in x.groupby(blk)]; m=x.u.mean(); rng=np.random.default_rng(11)
print('alertas',len(x),'ROI observado %.1f%%'%(m*100),'| bloques 6h',len(B))
def serie(edge,days=30):
    k=int(days*4); pick=rng.integers(0,len(B),k); s=np.concatenate([B[i] for i in pick]); return s-m+edge     # recentra al borde deseado
def trip(edge,W,th,N=1500,days=30):
    t=0; first=[]
    for _ in range(N):
        s=serie(edge,days); rm=np.convolve(s,np.ones(W)/W,'valid'); h=np.where(rm<th)[0]
        if len(h): t+=1; first.append(h[0]+W)
    return t/N,(np.median(first) if first else np.nan)
print('\nFalsas alarmas y potencia por configuración (bloques de 6 h, 30 días ≈ %d alertas)'%(len(x)/6.5*30))
print('%-22s %-20s %-20s %-26s'%('ventana / umbral','borde +20% (30 d)','borde +10% (30 d)','borde 0% -> alerta en'))
for W,th in [(100,-.05),(150,-.08),(300,-.08),(300,-.05),(500,-.05),(500,-.03),(800,-.03),(800,0.0)]:
    a=trip(.20,W,th); b=trip(.10,W,th); z=trip(0.0,W,th)
    print('%-22s %-20s %-20s %-26s'%(f'{W} alertas, ROI<{th*100:.0f}%',f'{a[0]*100:.0f}%',f'{b[0]*100:.0f}%',f'{z[0]*100:.0f}% (mediana {z[1]:.0f} alertas ≈ {z[1]/235:.1f} d)'))

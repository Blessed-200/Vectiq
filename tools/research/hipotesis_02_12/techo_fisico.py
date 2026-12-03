import numpy as np, pandas as pd
rng=np.random.default_rng(11)
def sim(p,n=4000):
    tot=np.zeros(n); win=np.zeros(n)
    for i in range(n):
        a=b=0; t=0
        while a<4 and b<4:
            x=y=0
            while True:
                if rng.random()<p: x+=1
                else: y+=1
                if (x>=11 or y>=11) and abs(x-y)>=2: break
            t+=x+y
            if x>y: a+=1
            else: b+=1
        tot[i]=t; win[i]=a>b
    return tot.mean(),tot.var(),win.mean()
grid=np.arange(0.50,0.70,0.01); tab=np.array([sim(p) for p in grid]); 
print('p punto | total medio | sd | P(gana mejor)'); 
for p,(m,v,w) in zip(grid[::3],tab[::3]): print(f' {p:.2f}   {m:6.1f}  {v**.5:5.1f}   {w:.3f}')
st=pd.read_pickle('an5/stage_all.pkl'); k0=st[(st.k==0)&st.win.notna()]
fav=np.clip(k0.fav_win0.dropna().values,0.5,0.97); print('prob. de ganar del favorito (casa): media %.3f, sd %.3f'%(fav.mean(),fav.std()))
pm=np.interp(fav,tab[:,2],grid)   # p por punto implícito
Em=np.interp(pm,grid,tab[:,0]); Vw=np.interp(pm,grid,tab[:,1])
print('Con p conocido: sd del total dentro de partido ≈ %.1f ; total medio esperado entre partidos varía con sd %.2f pts'%(np.sqrt(Vw.mean()),Em.std()))
print('Varianza total del total (real) ≈ 21,4² = %.0f ; explicada por conocer p (con el reparto que da la casa): %.2f %%'%(21.4**2,Em.var()/21.4**2*100))
# si la verdad tuviese el doble de dispersión de fuerza que la casa
for mult in [1,2,3]:
    p2=np.clip(0.5+(pm-0.5)*mult,0.5,0.69); E2=np.interp(p2,grid,tab[:,0]); print(f' dispersión de fuerza ×{mult}: R² máximo preprtido ≈ {E2.var()/ (E2.var()+np.interp(p2,grid,tab[:,1]).mean())*100:.1f} %  (sd medio del total esperado {E2.std():.1f} pts)')

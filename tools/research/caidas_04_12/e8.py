import pandas as pd,numpy as np,pickle,json
from scipy import stats
R,ix=pickle.load(open('R.pkl','rb')); Y=pd.read_pickle('Y2.pkl')
def psets(x):
    try: return [[int(v) for v in p.split('-')] for p in str(x).split(';') if p]
    except Exception: return None
Y['sl']=Y.sets.map(psets); Y['s1diff']=Y.sl.map(lambda x:abs(x[0][0]-x[0][1]) if x else np.nan); Y['nsets']=Y.sl.map(lambda x:len(x) if x else np.nan)
def ws(r):
    d=R.get(r.dd); 
    if d is None or pd.isna(r.ia) or pd.isna(r.ib) or not r.sl: return np.nan
    s=r.sl[0]; sign=1 if s[0]>s[1] else -1
    return (d[int(r.ia)]-d[int(r.ib)])*sign       # >0: quien ganó el set 1 es el más fuerte según el historial
Y['ws']=[ws(r) for r in Y.itertuples()]
print('ws disponible:',Y.ws.notna().sum())
for leg in ['ST3','ST5','ST0']:
    y=Y[(Y.leg==leg)].dropna(subset=['ws']).copy()
    if leg=='ST0': print('ST0: ws no aplica (pre-partido, set 1 no existe)'); continue
    y['q']=pd.qcut(y.ws,5,labels=False)
    g=y.groupby('q').agg(ws=('ws','mean'),n=('u','size'),wr=('u',lambda s:(s>0).mean()),roi=('u','mean'),marg=('marg','mean'),ptot=('final_total','mean'))
    print('\n',leg); print(g.round(3))
    # regresión: ¿gana más cuando quien ganó el set 1 es el más fuerte? (controlando por p_model)
    import statsmodels.api as sm
    X=sm.add_constant(y[['ws','p_model']].astype(float)); m=sm.Logit((y.u>0).astype(float),X).fit(disp=0); print('logit acierto ~ ws + p_model: coef ws %.3f (z=%.2f, p=%.4f)'%(m.params['ws'],m.tvalues['ws'],m.pvalues['ws']))
    for h in (0,1):
        z=y[y.half==h]; 
        if len(z)>200: m=sm.Logit((z.u>0).astype(float),sm.add_constant(z[['ws']].astype(float))).fit(disp=0); print('   mitad %d: n=%d coef %.3f p=%.3f'%(h,len(z),m.params['ws'],m.pvalues['ws']))
    # ROI top vs bottom
    lo=y[y.q==0].u.values; hi=y[y.q==4].u.values; print('   ROI Q5−Q1: %.3f (se %.3f)'%(hi.mean()-lo.mean(),np.sqrt(hi.var()/len(hi)+lo.var()/len(lo))))
Y.to_pickle('Y3.pkl')
# la ventana de la caída
t0=pd.Timestamp('2026-12-04 02:28'); t1=pd.Timestamp('2026-12-04 09:44'); w=Y[(Y.t>=t0)&(Y.t<=t1)&(Y.leg=='ST3')]
print('\nST3 en la ventana: ws medio %.3f (resto %.3f) ; %% de alertas donde el ganador del set 1 era el MÁS débil: %.2f (resto %.2f)'%(w.ws.mean(),Y[(Y.leg=='ST3')&~((Y.t>=t0)&(Y.t<=t1))].ws.mean(),(w.ws<0).mean(),(Y[(Y.leg=='ST3')&~((Y.t>=t0)&(Y.t<=t1))].ws<0).mean()))

import pandas as pd,numpy as np,json
from scipy import stats
Y=pd.read_pickle('Y_mis.pkl'); G=pd.read_pickle('G2.pkl')
print(Y.sets.iloc[0],Y[Y.leg=='ST3'].sets.iloc[0])
def sj(s):
    try: return json.loads(s)
    except Exception: return None
Y['sl']=Y.sets.map(sj); Y['nsets']=Y.sl.map(lambda x:len(x) if x else np.nan)
Y['s1diff']=Y.sl.map(lambda x:abs(x[0][0]-x[0][1]) if x else np.nan); Y['s1tot']=Y.sl.map(lambda x:sum(x[0]) if x else np.nan)
Y['gap']=Y.c0-Y.line; Y['hod']=Y.t.dt.hour; Y['dow']=Y.t.dt.dayofweek; Y['half']=(Y.day>=Y.day.median()).astype(int)
Y['nalerts']=Y.groupby('game_id').game_id.transform('size')
res=[]
def scan(leg,feat,cat=False):
    y=Y[(Y.leg==leg)].dropna(subset=[feat]).copy()
    if len(y)<300: return
    y['b']=y[feat] if cat else pd.qcut(y[feat],5,labels=False,duplicates='drop')
    g=y.groupby('b').u.agg(['size','mean']); g=g[g['size']>=30]
    if len(g)<2: return
    # prueba de heterogeneidad (ANOVA) y estabilidad entre mitades
    F,p=stats.f_oneway(*[y[y.b==k].u.values for k in g.index])
    ha=y[y.half==0].groupby('b').u.mean(); hb=y[y.half==1].groupby('b').u.mean(); idx=ha.index.intersection(hb.index)
    corr=np.corrcoef(ha[idx],hb[idx])[0,1] if len(idx)>=3 else np.nan
    res.append((leg,feat,len(y),g['mean'].min(),g['mean'].max(),p,corr))
for leg in ['ST0','ST3','ST5']:
    for f in ['line','price','p_model','ev','gap','c0','lead_min','hod','mis','sum','s1diff','s1tot','nsets']: scan(leg,f)
    for f in ['league','dow']: scan(leg,f,cat=True)
R=pd.DataFrame(res,columns=['pata','variable','n','roi_min','roi_max','p_anova','corr_mitades']).sort_values('p_anova')
print(R.round(4).to_string(index=False)); print('\n# pruebas:',len(R),'-> umbral Bonferroni 0.05/n =',round(0.05/len(R),4))
Y.to_pickle('Y2.pkl')

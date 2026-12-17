"""SELECTA-tipo (walk-forward) vs azul como JUEZ de las apuestas de la operación (sin ST5 set iniciado). W49-W50."""
import pickle,numpy as np,pandas as pd
from sklearn.metrics import roc_auc_score
D='/home/claude/data/'
SC,_,_=pickle.load(open(D+'selecta_wf.pkl','rb')); T=SC['b) + micro (logistica)']
Sx=pd.concat([T[w][['gid','t','side','line','p']] for w in (48,49,50)]).rename(columns={'p':'p_sel'}).sort_values('t')
M=pd.read_pickle(D+'op_scored2.pkl').sort_values('t').drop(columns=['p_sel'],errors='ignore')
M=pd.merge_asof(M,Sx,on='t',by=['gid','side','line'],tolerance=90000,direction='nearest')
M['p_ave']=(M.p_azul.rank(pct=True)+M.p_sel.rank(pct=True))/2
q=lambda x:x[~((x.st=='st5')&(x.ini==1))]
M=q(M); ev=M[M.semn>=1]
print('con puntaje azul %.2f, con puntaje sel %.2f, ambos %.2f'%(ev.p_azul.notna().mean(),ev.p_sel.notna().mean(),(ev.p_azul.notna()&ev.p_sel.notna()).mean()))
b=ev[ev.p_azul.notna()&ev.p_sel.notna()]
print('correlación de puntajes %.3f'%b.p_azul.corr(b.p_sel))
for nm,x in (('todo',b),('sobrante',b[b.sob]),('tronco',b[~b.sob])):
    print(f'{nm:9s} n={len(x):5d} AUC azul {roc_auc_score(x.y,x.p_azul):.3f} | AUC sel {roc_auc_score(x.y,x.p_sel):.3f} | AUC promedio {roc_auc_score(x.y,x.p_ave):.3f}')
def quint(x,c,k=5):
    g=x.groupby(pd.qcut(x[c],k,duplicates='drop'),observed=True).agg(n=('y','size'),acierto=('y','mean'),roi=('u','mean'),cuota=('price','mean')); g['acierto']=g.acierto.round(3); g['roi']=g.roi.round(3); g['cuota']=g.cuota.round(2); return g
for c in ('p_azul','p_sel'):
    print('\nquintiles',c,'(todo lo puntuado):'); print(quint(b,c).to_string())
# ¿aporta SELECTA cuando la azul ya juzgó? residual: dentro de cada tercio de azul, sel alto vs bajo
b=b.copy(); b['ta']=pd.qcut(b.p_azul,3,labels=['azul baja','azul media','azul alta'])
print('\nDentro de cada tercio de azul: SELECTA alto (mitad superior) vs bajo')
for t,x in b.groupby('ta',observed=True):
    h=x[x.p_sel>=x.p_sel.median()]; l=x[x.p_sel<x.p_sel.median()]
    print(f' {t}: sel alto n={len(h)} {100*h.y.mean():.1f}% ROI {100*h.u.mean():+.1f} | sel bajo n={len(l)} {100*l.y.mean():.1f}% ROI {100*l.u.mean():+.1f}')
def rep(nm,x):
    x=x.sort_values('t'); s=x.groupby('dia').u.sum(); eq=x.u.cumsum().values; pk=np.maximum.accumulate(np.concatenate([[0],eq]))[1:]; dd=pk-eq
    tt=x.t.values/3.6e6; cur=mx=0
    for i in range(1,len(tt)):
        cur=cur+tt[i]-tt[i-1] if dd[i]>1e-9 else 0; mx=max(mx,cur)
    print(f'{nm:40s} {len(x)/len(s):4.0f}/d {100*x.y.mean():4.1f}% ROI {100*x.u.mean():+5.1f} u/d {s.mean():+5.1f} Sh {s.mean()/s.std():4.2f} caída {dd.max()/s.mean():.2f}d laguna {mx:4.1f}h peor {s.min():+.0f}')
print('\n== Política: tronco completo + sobrante con juez ≥ cuantil 70 de semanas previas (A: sin puntaje se conserva) ==')
def pol(col,qn=.7):
    keep=[]
    for w in (1,2):
        thr=M[(M.semn<w)&M.sob&M[col].notna()][col].quantile(qn); x=ev[ev.semn==w]; keep.append(x[(~x.sob)|(x[col]>=thr)|x[col].isna()])
    return pd.concat(keep)
rep('base: sin filtro',ev)
for col in ('p_azul','p_sel'): rep('juez '+col,pol(col))
# juez combinado: ambos
keep=[]
for w in (1,2):
    ta=M[(M.semn<w)&M.sob&M.p_azul.notna()].p_azul.quantile(.7); ts=M[(M.semn<w)&M.sob&M.p_sel.notna()].p_sel.quantile(.5)
    x=ev[ev.semn==w]; keep.append(x[(~x.sob)|((x.p_azul>=ta)&(x.p_sel>=ts))|x.p_azul.isna()|x.p_sel.isna()])
rep('juez azul>=70 Y sel>=50',pd.concat(keep))
keep=[]
for w in (1,2):
    ts=M[(M.semn<w)&M.sob&M.p_sel.notna()].p_sel.quantile(.7); x=ev[ev.semn==w]; keep.append(x[(x.p_sel>=ts)|x.p_sel.isna()])
rep('juez SELECTA a TODO (tronco y sobrante) >=70',pd.concat(keep))
M.to_pickle(D+'op_scored3.pkl')

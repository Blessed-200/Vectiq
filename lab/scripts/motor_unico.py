"""Motor único sin nombres vs operación vs filtrada (misma ventana W49-W50 + ciego) + universo de eventos + alertas repetidas."""
import pickle,numpy as np,pandas as pd
D='/home/claude/data/'
SC,_,_=pickle.load(open(D+'selecta_wf.pkl','rb')); T=SC['b) + micro (logistica)']
C=pd.concat([T[w][['gid','t','side','line','price','y','p']].assign(w=w) for w in (48,49,50,'ciego')]); C=C[C.side=='under'].copy()
C['k']=C.groupby('gid').t.rank(method='dense').astype(int)-1; C['ev']=C.p*C.price-1; C['dia']=((C.t/1000-11*3600)//86400).astype(int)
print('partidos con 4 instantes: %.2f'%(C.groupby('gid').k.max().ge(3).mean()))
B=C.sort_values('ev',ascending=False).drop_duplicates(['gid','k']).sort_values(['gid','k'])   # mejor línea por descanso
def tau(w,Q,col='ev'):
    x=B[B.w==w]; m=x.groupby('gid')[col].max(); days=x.dia.nunique()
    return m.quantile(max(0,1-Q*days/len(m)))
def motor(w,prev,Q,delta=None,maxn=2,col='ev'):
    th=tau(prev,Q,col); out=[]
    for g,x in B[B.w==w].groupby('gid'):
        x=x[x[col]>=th]
        if x.empty: continue
        f=x.iloc[0]; out.append(f)
        if delta is not None:
            s=x[(x.k>f.k)&(x.p>=f.p+delta)]
            if len(s) and maxn>1: out.append(s.iloc[0])
    r=pd.DataFrame(out); r['u']=np.where(r.y==1,r.price-1,-1.0); return r
def rep(nm,x):
    x=x.sort_values('t'); s=x.groupby('dia').u.sum(); eq=x.u.cumsum().values; pk=np.maximum.accumulate(np.concatenate([[0],eq]))[1:]; dd=pk-eq
    tt=x.t.values/3.6e6; cur=mx=0
    for i in range(1,len(tt)):
        cur=cur+tt[i]-tt[i-1] if dd[i]>1e-9 else 0; mx=max(mx,cur)
    nd=x.dia.nunique(); sh=s.mean()/s.std() if len(s)>2 else np.nan
    print(f'{nm:44s} {len(x)/nd:4.0f}/d {100*x.y.mean():4.1f}% ROI {100*x.u.mean():+5.1f} u/d {s.mean():+5.1f} Sh {sh:4.2f} caída {dd.max()/max(s.mean(),1e-9):.2f}d laguna {mx:4.1f}h peor {s.min():+.0f}'); return s
print('\n== COMPARACIÓN W49–W50 (14 días, 1u por apuesta) ==')
M0=pd.read_pickle(D+'op_scored2.pkl'); ev=M0[M0.semn>=1]; q=lambda x:x[~((x.st=='st5')&(x.ini==1))]
keep=[]
for w in (1,2):
    thr=M0[(M0.semn<w)&M0.sob&M0.p_azul.notna()].p_azul.quantile(.7); x=M0[M0.semn==w]; keep.append(x[(~x.sob)|(x.p_azul>=thr)|x.p_azul.isna()])
F=pd.concat(keep); S={}
S['1 OPERACIÓN (como llega)']=rep('1 OPERACIÓN (como llega)',ev)
S['2 FILTRADA (ST + juez azul)']=rep('2 FILTRADA (ST + juez azul)',F)
S['2b filtrada sin ST5 set iniciado']=rep('2b filtrada sin ST5 set iniciado',q(F))
for col in ('ev','p'):
  for Q in (150,200,250,350):
    for dl,nm in ((None,'1 x partido'),(0.02,'1ª+2ª si sube')):
        a=motor(49,48,Q,dl,col=col); b=motor(50,49,Q,dl,col=col); r=pd.concat([a,b]); S[f'3 MOTOR [{col}] Q{Q} {nm}']=rep(f'3 MOTOR rank {col} cupo {Q}, {nm}',r)
print('\n== VENTANA CIEGA (13/12 22:09 → 15/12 02:45, ~1,2 días; solo sanity) ==')
for Q in (150,250):
    r=motor('ciego',50,Q,0.02,col='p'); n=r.dia.nunique(); print(f'motor Q{Q} 1ª+2ª: {len(r)} apuestas, {100*r.y.mean():.1f}% acierto, ROI {100*r.u.mean():+.1f}%, u {r.u.sum():+.1f} en {n} días-calendario')
print('\n== DÍA 7/12 (dia más cercano) ==')
d7=sorted(ev.dia.unique())[8]
for k,s in S.items(): print(f'  {k:40s} {s.get(d7,np.nan):+.1f}u')
pickle.dump(S,open(D+'motor_S.pkl','wb'))

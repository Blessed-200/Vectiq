import pandas as pd, numpy as np, warnings; warnings.filterwarnings('ignore')
O=pd.read_pickle('O.pkl').sort_values('ts')
O['dec']=pd.qcut(O.ev,10,labels=False)
print('ROI por decil de EV del modelo (OOS):'); print(O.groupby('dec').apply(lambda x: pd.Series({'ev_med':round(x.ev.median(),2),'n':len(x),'acierto':round(100*x.y.mean(),1),'ROI':round(100*x.u.mean(),1)})).T.to_string())
def st(w,lab,x=O):
    uu=x.u*w; d=uu.groupby(x.dia_cuba).sum(); c=uu.cumsum().values; pk=np.maximum.accumulate(np.r_[0,c])[1:]; dd=(pk-c).max()
    fl=np.mean([min(0,(g.u*w.loc[g.index]).cumsum().min()) for _,g in x.groupby('dia_cuba')])
    print(f'{lab:34s} u/día {d.mean():+6.1f} | sd {d.std():5.1f} | u/día÷sd {d.mean()/d.std():.2f} | ROI sobre lo apostado {100*uu.sum()/w.sum():+5.1f}% | caída máx {dd:5.1f} | suelo medio día {fl:+5.1f} | días<0 {int((d<0).sum())}')
one=pd.Series(1.0,index=O.index); st(one,'plano (todos x1)')
for k,lo,hi in ((0.2,0.3,2.0),(0.15,0.25,2.5),(0.3,0.4,1.8)):
    w=((O.ev+0.05)/k).clip(lo,hi); w=w/w.mean(); st(w,f'peso ∝ EV (k={k}) media=1')
w=np.where(O.ev>=0.2,1.5,np.where(O.ev>=0.05,1.0,0.4)); w=pd.Series(w/np.mean(w),index=O.index); st(w,'escalones 1.5/1/0.4 (media=1)')
# mismo con solo ST
S=O[O.tipo=='real']; st(pd.Series(1.0,index=S.index),'ST plano',S); w=((S.ev+0.05)/0.2).clip(0.3,2.0); st(w/w.mean(),'ST peso ∝ EV',S)
# sobre el grupo dedup
D=O.sort_values('ev',ascending=False).drop_duplicates(['game_id','lado']).sort_values('ts'); st(pd.Series(1.0,index=D.index),'dedup plano',D); w=((D.ev+0.05)/0.2).clip(0.3,2.0); st(w/w.mean(),'dedup peso ∝ EV',D)

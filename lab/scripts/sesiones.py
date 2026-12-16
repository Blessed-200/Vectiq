"""Evaluador independiente de sesiones (30/60/120 min): entradas en instantes NO elegidos (rejilla cada 5 min).
Compara azul (c1_picks) y AZUL-P (p>=0.576, EV>=0.139, walk-forward, primera cruza por partido). W48-W50."""
import sys,pickle,numpy as np,pandas as pd
sys.path.insert(0,'lab/scripts'); sys.path.insert(0,'src')
import azul_politica as ap
info=pickle.load(open('/home/claude/data/info.pkl','rb'))
blue=pd.read_pickle('/home/claude/data/c1_picks.pkl')
PS=0.576
ps=[]
for wk in ('2026-W48','2026-W49','2026-W50'):
    q=ap.S[wk]; ps.append(ap.first_cross(q,'p',PS,0.139))
pp=pd.concat(ps); pp['u']=np.where(pp.y==1,pp.price-1,-1.0)
def tier(p): return 2.0 if p>=.60 else 1.5 if p>=.58 else 1.0 if p>=.54 else .5
for df in (blue,pp):
    df['end']=[info[g].get('end') or t+1.8e6 for g,t in zip(df.gid,df.t)]
    df['st']=df.p.map(tier)
def sesiones(df,L,col='u',step=5):
    t=df.t.values/6e4; e=df.end.values/6e4; u=df[col].values
    a0,a1=t.min(),t.max(); rows=[]
    for s in np.arange(a0,a1-L,step):
        m=(t>=s)&(t<s+L); n=m.sum()
        rows.append((n,u[m].sum(),(e[m]>s+L).sum(),(u[m]>0).sum()))
    return pd.DataFrame(rows,columns=['n','pnl','pend','w'])
def stats(df,name,col='u'):
    print(f'\n== {name}: {len(df)} alertas, acierto {df.y.mean()*100:.1f}%, ROI {df[col].sum()/ (df.st.sum() if col=="us" else len(df))*100:+.1f}%')
    for L in (30,60,120):
        S=sesiones(df,L,col); act=S[S.n>0]
        pnl=act.pnl
        es=pnl[pnl<=pnl.quantile(.05)].mean()
        print(f' {L:3d} min | sin actividad {100*(S.n==0).mean():4.1f}% | alertas/ses mediana {act.n.median():.0f} | P(+) {100*(pnl>0).mean():4.1f}% P(-) {100*(pnl<0).mean():4.1f}% | mediana {pnl.median():+.2f}u p10 {pnl.quantile(.1):+.2f} p90 {pnl.quantile(.9):+.2f} | ES5% {es:+.2f}u | pendientes al cierre {act.pend.mean():.1f}')
def curva(df,name,col='u'):
    d=df.sort_values('end'); eq=d[col].cumsum().values; peak=np.maximum.accumulate(np.concatenate([[0],eq]))[1:]
    dd=peak-eq; uw=(dd>1e-9); 
    mdd=dd.max(); ulcer=np.sqrt((dd**2).mean())
    # tiempo bajo el agua (horas) por tiempo real
    tt=d.end.values/3.6e6; tuw=0;cur=0
    for i in range(1,len(tt)):
        if uw[i]: cur+=tt[i]-tt[i-1]; tuw=max(tuw,cur)
        else: cur=0
    y=d.y.values; rach=[];c=0
    for a in y:
        if a==0: c+=1
        else:
            if c: rach.append(c)
            c=0
    rach=np.array(rach); days=d.day.nunique()
    stk=0.01*d[col].values if col=='u' else 0.01*d[col].values
    print(f' {name}: MDD {mdd:.1f}u | Ulcer {ulcer:.2f} | mayor tiempo bajo agua {tuw:.1f} h | rachas>=4: {(rach>=4).sum()/days:.2f}/día >=5: {(rach>=5).sum()/days:.2f} >=6: {(rach>=6).sum()/days:.2f} máx {rach.max()} | crecim.log (1% por unidad) {np.log1p(stk).mean()*1e4:.2f} bp/apuesta')
if __name__=='__main__':
    for nm,df in (('AZUL (C1)',blue),('AZUL-P',pp)):
        stats(df,nm); curva(df,nm)
    blue['us']=blue.u*blue.st; stats(blue,'AZUL + escalera de niveles','us')
    pp['us']=pp.u*pp.st; stats(pp,'AZUL-P + escalera de niveles','us')
    pickle.dump(pp,open('/home/claude/data/azulp_wf.pkl','wb'))

"""Lagunas y 'cerrar en positivo': misma vara para la operación real (ST0+ST3+ST5), azul, AZUL-P y combinaciones. Ventana común W48-W50."""
import numpy as np,pandas as pd
O=pd.read_pickle('/home/claude/data/op_ref.pkl'); B=pd.read_pickle('/home/claude/data/c1_picks.pkl'); A=pd.read_pickle('/home/claude/data/azulp_wf.pkl')
t0,t1=B.t.min(),B.t.max(); O=O[(O.t>=t0)&(O.t<=t1)]
def prep(d,nm):
    d=d[['t','u','y']].copy(); d['day']=((d.t/1000-11*3600)//86400).astype(int); d['n']=nm; return d.sort_values('t').reset_index(drop=True)
S={'OPERACIÓN (ST0+ST3+ST5)':prep(O,'o'),'AZUL':prep(B,'b'),'AZUL-P':prep(A,'a')}
S['OPERACIÓN + AZUL-P']=prep(pd.concat([O,A]),'oa'); S['OPERACIÓN + AZUL']=prep(pd.concat([O,B]),'ob')
def lag(d):
    eq=d.u.cumsum().values; pk=np.maximum.accumulate(np.concatenate([[0],eq]))[1:]; dd=pk-eq; t=d.t.values/3.6e6
    uw=dd>1e-9; tuw=cur=0.0; durs=[]; start=None
    for i in range(len(t)):
        if uw[i] and start is None: start=t[i-1] if i else t[i]; depth=0
        if uw[i]: depth=max(depth,dd[i])
        if (not uw[i]) and start is not None:
            if depth>=5: durs.append(t[i]-start)
            start=None
    if start is not None and depth>=5: durs.append(t[-1]-start)
    cur=0
    for i in range(1,len(t)):
        cur=cur+t[i]-t[i-1] if uw[i] else 0; tuw=max(tuw,cur)
    pct=(np.diff(t)*uw[1:]).sum()/(t[-1]-t[0])
    return dd.max(),tuw,pct,np.array(durs)
def cerrar(d,n=60):
    u=d.u.values; c=np.concatenate([[0],np.cumsum(u)]); N=len(u)-n; fin=[];ever=[];low=[]
    for i in range(0,N,3):
        p=c[i+1:i+n+1]-c[i]; fin.append(p[-1]>0); ever.append((p>0).any()); low.append(p.min())
    low=np.array(low); return np.mean(fin),np.mean(ever),np.percentile(low,10),low.min()
print('ventana',pd.to_datetime(t0,unit='ms'),'→',pd.to_datetime(t1,unit='ms'))
for nm,d in S.items():
    dayu=d.groupby('day').u.sum(); dayh=d.groupby('day').y.mean(); dayn=d.groupby('day').size()
    mdd,tuw,pct,durs=lag(d); f60,e60,p10,mn=cerrar(d,60)
    print(f'\n## {nm}: {len(d)} apuestas ({len(d)/d.day.nunique():.0f}/día), acierto {100*d.y.mean():.1f}%, ROI {100*d.u.mean():+.1f}%, unidades/día {dayu.mean():+.1f}')
    print(f'  días: mejor {dayu.max():+.0f}u | peor {dayu.min():+.0f}u | días positivos {100*(dayu>0).mean():.0f}% | acierto diario mín {100*dayh.min():.0f}% (n día {dayn[dayh.idxmin()]})')
    print(f'  lagunas: caída máx {mdd:.1f}u | laguna más larga {tuw:.1f} h | tiempo total bajo el agua {100*pct:.0f}% | caídas ≥5u: {len(durs)}, duran mediana {np.median(durs) if len(durs) else 0:.1f} h, máx {durs.max() if len(durs) else 0:.1f} h')
    print(f'  "no salir hasta positivo" (entrada en cualquier alerta, 60 apuestas): termina >0 {100*f60:.0f}% | toca >0 en algún momento {100*e60:.0f}% | peor hundimiento p10 {p10:.1f}u, peor absoluto {mn:.1f}u')

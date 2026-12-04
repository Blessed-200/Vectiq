from sim import *
S=pd.read_pickle('S.pkl'); X=S[~S.es_real].copy()
pd.set_option('display.width',250)
def shrink_w(df,n0=55,lo=0.3,hi=1.6):
    h=df[df.c>=2]; g=h.groupby('rule').u.agg(['mean','size']); pooled=h.u.mean()
    post=pooled+(g['mean']-pooled)*g['size']/(g['size']+n0)
    w=(post/post.mean()).clip(lo,hi); return w.to_dict(),post.round(3).to_dict()
def conj_events(base=0.5,w=None,thr=2,gfun=lambda c:1.0,gcap=None,rules=None,df=X):
    ev=[]; used={}
    d=df[df.c>=thr]
    if rules: d=d[d.rule.isin(rules)]
    for r in d.sort_values('ts_ms').itertuples():
        m=base*(w[r.rule] if w else 1.0)*gfun(r.c)
        if gcap is not None:
            key=(r.game_id,r.side); room=gcap-used.get(key,0.0); m=min(m,max(room,0))
            used[key]=used.get(key,0)+m
        if m>0: ev.append((r.ts_ms,r.game_id,r.rule,m,r.u))
    return pd.DataFrame(ev,columns=['ts','gid','rule','p','u'])
base=events()
def run(name,E,tag=''):
    M=pd.concat([base,E]).sort_values('ts'); 
    out={}
    for lab,(a,b_) in {'todo':(None,None),'A':(None,CUT),'B':(CUT,None)}.items():
        m=metrics(M,a,b_); m0=metrics(base,a,b_)
        inc=metrics(E,a,b_) if len(E[(E.ts>=(a or 0))&(E.ts<(b_ or 9e18))]) else None
        out[lab]=(m['gan']-m0['gan'],m['maxdd'],m['gan_dd'],(inc['roi_pond'] if inc else np.nan),(inc['exposicion'] if inc else 0))
    return name,out
w_all,post=shrink_w(X); print('peso por regla (todo, encogido):',{k:round(v,2) for k,v in w_all.items()},'\nROI posterior:',post)
XA=X[X.fase.str.startswith('A')]; w_A,_=shrink_w(XA); print('pesos solo con fase A:',{k:round(v,2) for k,v in w_A.items()})
V={}
V['C1 c>=2 plano 0,5']=conj_events()
V['C2 c>=2 plano 0,5 tope juego 1,0']=conj_events(gcap=1.0)
V['C3 c>=3 plano 0,5']=conj_events(thr=3)
V['C4 c>=2 pesos(todo) 0,5']=conj_events(w=w_all)
V['C5 c>=2 pesos(solo A) 0,5']=conj_events(w=w_A)
V['C6 c>=2 pesos(todo), g(c)=1,1.25,1.5']=conj_events(w=w_all,gfun=lambda c:{2:1.0,3:1.25}.get(c,1.5))
V['C7 c>=2 pesos(todo) g + tope 1,0']=conj_events(w=w_all,gfun=lambda c:{2:1.0,3:1.25}.get(c,1.5),gcap=1.0)
V['C8 sin R5,R12 plano 0,5']=conj_events(rules=[r for r in R if r not in('R5','R12')])
rows=[]
for k,E in V.items():
    n,o=run(k,E)
    rows.append([k,len(E),E.p.sum()]+[x for lab in('todo','A','B') for x in (o[lab][0],o[lab][1],o[lab][2],o[lab][3])])
cols=['variante','n','expos']+[f'{a}_{b}' for a in('todo','A','B') for b in('dgan','maxdd','gan/dd','roi_inc')]
print('\nBase trío: todo',{k:round(v,2) for k,v in metrics(base).items() if k in('gan','maxdd','gan_dd')},'| A',{k:round(v,2) for k,v in metrics(base,t1=CUT).items() if k in('gan','maxdd','gan_dd')},'| B',{k:round(v,2) for k,v in metrics(base,t0=CUT).items() if k in('gan','maxdd','gan_dd')})
print(pd.DataFrame(rows,columns=cols).round(1).to_string(index=False))

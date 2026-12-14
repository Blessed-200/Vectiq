import pickle,sys,sqlite3,numpy as np,pandas as pd
sys.path.insert(0,'/home/claude/vectiq/src')
from vectiq.feed.schema import MatchState,Quote
from vectiq.signals import st0,st3,st5,sombra
G,meta,F=pickle.load(open('/home/claude/data/games.pkl','rb'))
def state(g,v):
    t,k,live,sets,sw,L=v; lg,lid,h,a,st,bo=meta[g]
    q=[]
    for ln,o,u,blk in L:
        q.append(Quote(g,'match',17,'total','over',ln,o,False,blk)); q.append(Quote(g,'match',17,'total','under',ln,u,False,blk))
    return MatchState(g,None,st,None,t,lg,lid,h,a,None,None,int(bo) if bo else None,'',live,sw,0,list(sets),None,q)
def later(seq,i,line,delay):
    """(price of the same line `delay` s after the signal, or None if the line is no longer offered)"""
    t0=seq[i][0]; cur=seq[i]
    for v in seq[i+1:]:
        if v[0]-t0>delay*1000: break
        if v[1]!='i': continue
        cur=v
    for ln,o,u,blk in cur[5]:
        if ln==line: return None if blk else u
    return None
out=[];mk=[]
for g,seq in G.items():
    lg=meta[g][0].lower(); final=F[g]
    if 'china' in lg or 'super' in lg: continue
    done={}; seenk=set()
    for i,v in enumerate(seq):
        t,kind,live,sets,sw,L=v
        if not L or kind!='i': continue
        comp=[s for s in sets if max(s)>=11 and abs(s[0]-s[1])>=2]; k=len(comp)
        ip=sum(sets[-1]) if sets and len(sets)>k else 0
        # market centre at first clean snapshot of each stage
        if k not in seenk and k<=3 and ip<=4 and (k==0 or live):
            lad=[x for x in L if not x[3]]
            if len(lad)>=2:
                seenk.add(k)
                Ls=[x[0] for x in lad]; O=np.array([x[1] for x in lad]); U=np.array([x[2] for x in lad])
                c=sombra.centre_of(Ls,(1/U)/(1/U+1/O))
                mk.append((g,t,k,meta[g][0],c,final,np.mean(1/O+1/U)-1,lad[0][0],lad[0][2],lad[0][1]))
        if len(done)==3 or k>2 or ip>4: continue
        s=None
        if 'st0' not in done and k==0 and ip==0:
            s=state(g,v); al=st0.evaluate(s,0.0)
            if al: done['st0']=(i,al,True,None)
        if 'st3' not in done and k==1 and live:
            s=s or state(g,v); al=st3.evaluate(s)
            if al: done['st3']=(i,al,al.price>=2.10-1e-9,None)
        if 'st5' not in done and k>=1 and live:
            s=s or state(g,v); al=st5.evaluate(s)
            if al: done['st5']=(i,al,len(al.sets)<=2 and 0.15<al.ev<=0.30+1e-9,al.p)
    for name,(i,al,elig,p) in done.items():
        t=seq[i][0]
        d=dict(rule=name,g=g,t=t,line=al.line,price=al.price,elig=elig,p=p,final=final,league=meta[g][0],home=meta[g][2],away=meta[g][3])
        for dl in (15,30,60): d[f'p{dl}']=later(seq,i,al.line,dl)
        out.append(d)
pd.DataFrame(out).to_pickle('/home/claude/data/replay.pkl')
pd.DataFrame(mk,columns=['g','t','k','league','centre','final','vig','low_line','low_under','low_over']).to_pickle('/home/claude/data/market.pkl')

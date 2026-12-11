import sys,pickle,collections,statistics,math
sys.path.insert(0,'.'); exec(open('tilt_all.py').read().split("sf=lambda")[0])
def stats(v):
    n=len(v)
    if n<8: return None
    m=statistics.mean(v); z=m/((statistics.pstdev(v) or 1e-9)/math.sqrt(n)); return n,m*100,z,sum(1 for x in v if x>0)/n*100
for key in ((89,'NHL 26. Penalty shootouts'),(145,'Best5Fight'),(85,'Italy. Serie A. Simulation')):
    v=sorted(ev[key]); hist=[]; rows=[]
    for t0,p,tot,co,cu in v:
        if len(hist)>=30:
            tilt=p-statistics.mean(hist[-100:])
            ru=0.0 if tot==p else (cu-1 if tot<p else -1.0); ro=0.0 if tot==p else (co-1 if tot>p else -1.0)
            rows.append((t0,tilt,ru,ro))
        hist.append(tot)
    c=int(len(rows)*0.6)
    print('\n',key,'games with tilt',len(rows),'| mean price under/over',round(statistics.mean(x[3] for x in v),2) if False else '')
    for thr in (0.0,0.3,0.6):
        for name,rs in (('DISC',rows[:c]),('HOLD',rows[c:])):
            sel=[(r[2] if r[1]>0 else r[3]) for r in rs if abs(r[1])>thr]   # sign rule: Under if line above history, Over if below
            s=stats(sel)
            if s: print(f"  |tilt|>{thr}: {name} N={s[0]} ROI={s[1]:+.1f}% z={s[2]:+.1f} win%={s[3]:.0f}")

"""FROZEN RULE (9-10 Dec 2026, found in-sample on the first 12.5 h of the all-sports capture):
  Short Football (any league whose name contains it): Under on the CENTRAL total line (over/under prices closest)
  of the first ladder read with match clock <= 60 s (pre-match or kick-off), unit stake, settled on the final total.
  In-sample (N=282 complete matches): win 68 %, Under ROI +39 % (z 7.8), stable over time quarters (+19, +41, +48, +48 %).
  Walk-forward test: python sf_forward.py <dir with extracted chunks> <after_ms>  (only matches read after the freeze).
  Freeze point: 2026-12-10 00:35 UTC = 1796862900000 ms. Do NOT retune on data after this point.
"""
import sys,glob,collections,statistics,math,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'src')); sys.path.insert(0,str(Path(__file__).parent))
from vectiq.store.tape import read_tape
import screen
opened={}; gone={}
for p in sorted(glob.glob(sys.argv[1]+'/**/*.zst',recursive=True)):
    for r in read_tape(p):
        gid,d,t=r['id'],r['d'],r['t']
        le=d.get('LE') or d.get('L') or ''
        if 'Short Football' not in le: continue
        if r['k']=='gone': gone[gid]=(t,d); continue
        ts=(d.get('SC') or {}).get('TS') or 0
        if gid not in opened and ts<=60:          # ladder as it stood at kick-off / pre-match (first minute)
            ct=screen.central_total(d)
            if ct: opened[gid]=(t,)+ct
def roi(rows,i):
    n=len(rows); xs=[r[i] for r in rows]; m=sum(xs)/n; sd=math.sqrt(sum((x-m)**2 for x in xs)/max(1,n-1)) or 1e-9
    return m*100, m/(sd/math.sqrt(n))
MINTS=485.0                       # frozen: the match clock must have passed 8:00 (complete match)
AFTER=int(sys.argv[2]) if len(sys.argv)>2 else 0   # walk-forward: only matches whose ladder was read after this ms timestamp
out=[]
for gid,(t0,line,po,pu) in opened.items():
    if gid not in gone: continue
    if t0<AFTER: continue
    d=gone[gid][1]; sc=d.get('SC') or {}
    ts=sc.get('TS')
    if not isinstance(ts,(int,float)) or ts<MINTS: continue     # 8-minute match complete
    tp=screen.total_points({'SC':sc,'SI':1})
    if tp is None: continue
    ru=0.0 if tp==line else (pu-1 if tp<line else -1.0)
    ro=0.0 if tp==line else (po-1 if tp>line else -1.0)
    out.append((t0,d.get('LE'),line,tp,ru,ro,pu,po))
out.sort()
print('N',len(out))
def rep(name,rows):
    if len(rows)<8: return
    a,za=roi(rows,4); b,zb=roi(rows,5)
    bias=statistics.mean(r[3]-r[2] for r in rows)
    wr=sum(1 for r in rows if r[3]<r[2])/len(rows)
    print(f"{name:34s} N={len(rows):4d} bias={bias:+5.2f} Under win%={wr*100:4.0f} UnderROI={a:+6.1f}% z={za:+4.1f}  OverROI={b:+6.1f}% z={zb:+4.1f}")
rep('ALL Short Football',out)
h=len(out)//2
rep('1st half of time',out[:h]); rep('2nd half of time',out[h:])
q=len(out)//4
for i in range(4): rep(f'quarter {i+1}',out[i*q:(i+1)*q if i<3 else len(out)])
by=collections.defaultdict(list)
for r in out: by[r[1]].append(r)
for k,v in sorted(by.items(),key=lambda kv:-len(kv[1])): rep(k,v)
# line level
bl=collections.defaultdict(list)
for r in out: bl[round(r[2])].append(r)
for k,v in sorted(bl.items()): rep(f'open line ~{k}',v)
import datetime
print('from',datetime.datetime.fromtimestamp(out[0][0]/1000,datetime.UTC),'to',datetime.datetime.fromtimestamp(out[-1][0]/1000,datetime.UTC))

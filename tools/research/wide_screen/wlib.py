"""Compact loader: per game keep the OPEN snapshot of every market + last state at 'gone' + house result."""
import sys,glob,re,collections,json,math,pickle
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]; sys.path.insert(0,str(ROOT/'src')); sys.path.insert(0,str(Path(__file__).parent))
from vectiq.store.tape import read_tape
import screen
SC=re.compile(r'^\s*(\d+)\s*:\s*(\d+)\s*(?:\((.*)\))?\s*$')
def parse_score(t):
    m=SC.match((t or '').strip())
    if not m: return None
    per=[]
    if m[3]:
        for x in m[3].split(','):
            q=re.match(r'\s*(\d+):(\d+)\s*$',x)
            if not q: return (int(m[1]),int(m[2]),None)
            per.append((int(q[1]),int(q[2])))
    return (int(m[1]),int(m[2]),per)
def markets(d):
    """{(G,T,P): C} for all quoted outcomes in the record (live list, line list or game detail)"""
    out={}
    for e in screen.entries(d):
        g,t,c=e.get('G'),e.get('T'),e.get('C')
        if g is None or t is None or c is None or e.get('B'): continue
        out[(g,t,e.get('P'))]=float(c)
    return out
def load(dirs):
    G={}; R={}
    for dd in dirs:
        for p in sorted(glob.glob(dd+'/**/*.zst',recursive=True)):
            for r in read_tape(p):
                k,gid,d,t=r['k'],r['id'],r['d'],r['t']
                if k=='result':
                    for it in (d['payload'].get('items') or []):
                        R[int(it['id'])]={'score':it.get('score'),'sport':it.get('sportId'),'champ':it.get('champName'),'t0':it.get('dateStart')}
                    continue
                g=G.get(gid)
                if g is None: g=G[gid]={'open':None,'pre':None}
                if k=='gone':
                    sc=d.get('SC') or {}
                    g['gone']=(t,{'FS':sc.get('FS'),'PS':sc.get('PS'),'TS':sc.get('TS')}); g.setdefault('sp',d.get('SI') or d.get('_sp')); g.setdefault('le',d.get('LE') or d.get('L') or '')
                    continue
                sc=d.get('SC') or {}
                ts=sc.get('TS')
                if k=='item':
                    g['sp']=d.get('SI') or d.get('_sp'); g['le']=d.get('LE') or d.get('L') or g.get('le','')
                    g['li']=d.get('LI'); g['start']=d.get('S')
                    if g['open'] is None and (ts is None or ts<=60):      # state at kick-off / pre-match
                        m=markets(d)
                        if m: g['open']=(t,ts or 0,m,{'FS':sc.get('FS')})
                elif k=='line' and g['pre'] is None:
                    m=markets(d)
                    if m: g['pre']=(t,m)
    return G,R
if __name__=='__main__':
    G,R=load(sys.argv[2:]); print(len(G),len(R)); pickle.dump((G,R),open(sys.argv[1],'wb'))

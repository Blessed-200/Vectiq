"""Two passes over the tape: (1) league length D from last match clock of finished matches; (2) in-play snapshots at 25/50/75 % of D."""
import sys,glob,pickle,collections
sys.path.insert(0,'.'); import wlib
from vectiq.store.tape import read_tape
dirs=sys.argv[1:]
files=[p for dd in dirs for p in sorted(glob.glob(dd+'/**/*.zst',recursive=True))]
lastts=collections.defaultdict(list); meta={}
for p in files:
    for r in read_tape(p):
        if r['k']=='gone':
            d=r['d']; ts=(d.get('SC') or {}).get('TS')
            if isinstance(ts,(int,float)): lastts[(d.get('SI') or d.get('_sp'), d.get('LE') or d.get('L') or '')].append(ts)
D={k:sorted(v)[int(0.8*(len(v)-1))] for k,v in lastts.items() if len(v)>=15}
print('leagues with D',len(D))
KEEP={1,2,15,17,62}
snaps=collections.defaultdict(dict)   # gid -> {k: (TS, a, b, {(G,T,P):C})}
info={}
for p in files:
    for r in read_tape(p):
        if r['k']!='item': continue
        d=r['d']; sc=d.get('SC') or {}; ts=sc.get('TS')
        if not isinstance(ts,(int,float)): continue
        key=(d.get('SI') or d.get('_sp'), d.get('LE') or d.get('L') or '')
        Dk=D.get(key)
        if not Dk: continue
        f=ts/Dk; gid=r['id']
        for k in (0.25,0.5,0.75):
            if k<=f<k+0.12 and k not in snaps[gid]:
                m={kk:v for kk,v in wlib.markets(d).items() if kk[0] in KEEP}
                if not m: continue
                fs=sc.get('FS') or {}
                snaps[gid][k]=(ts,int(fs.get('S1',0)),int(fs.get('S2',0)),m)
        info[gid]=(key[0],key[1])
pickle.dump((snaps,info,D),open('LIVE.pkl','wb'))
print('games with snapshots',len(snaps))

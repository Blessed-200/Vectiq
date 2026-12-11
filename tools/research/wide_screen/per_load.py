"""Snapshots right after period j ends (first record with CP == j+1), all sports, plus final house results come from GR.pkl."""
import sys,glob,pickle,collections
sys.path.insert(0,'.'); import wlib
from vectiq.store.tape import read_tape
KEEP={1,2,15,17,62}
snaps=collections.defaultdict(dict); info={}
for dd in sys.argv[1:]:
    for p in sorted(glob.glob(dd+'/**/*.zst',recursive=True)):
        for r in read_tape(p):
            if r['k']!='item': continue
            d=r['d']; sc=d.get('SC') or {}; cp=sc.get('CP')
            if not isinstance(cp,int) or cp<2 or cp>4: continue
            j=cp-1; gid=r['id']
            if j in snaps[gid]: continue
            m={k:v for k,v in wlib.markets(d).items() if k[0] in KEEP}
            if not m: continue
            fs=sc.get('FS') or {}
            ps=[(x['Key'],x['Value'].get('S1',0),x['Value'].get('S2',0)) for x in (sc.get('PS') or []) if 'Value' in x]
            snaps[gid][j]=(r['t'],int(fs.get('S1',0)),int(fs.get('S2',0)),ps,m,sc.get('CPS'))
            info[gid]=(d.get('SI') or d.get('_sp'), d.get('LE') or d.get('L') or '', d.get('O1'), d.get('O2'))
pickle.dump((dict(snaps),info),open('PER.pkl','wb')); print('games',len(snaps))

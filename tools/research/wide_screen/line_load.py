import sys,glob,pickle,re,collections
sys.path.insert(0,'.'); import wlib
from vectiq.store.tape import read_tape
KEEP={1,2,15,17,62}
nz=lambda s: re.sub(r'[^a-z0-9]','',(s or '').lower())
LINE={}; RES={}; SUB=collections.Counter()
for dd in sys.argv[1:]:
    for p in sorted(glob.glob(dd+'/**/*.zst',recursive=True)):
        for r in read_tape(p):
            k,d=r['k'],r['d']
            if k=='result':
                for it in (d['payload'].get('items') or []):
                    if it['id'] in RES: continue
                    RES[it['id']]=(it.get('sportId'),nz(it.get('opp1')),nz(it.get('opp2')),it.get('dateStart'),it.get('score'),it.get('champName'))
            elif k=='line':
                if d.get('TN'): SUB[d.get('TN')]+=1; continue
                gid=r['id']
                if gid in LINE: continue
                m={kk:v for kk,v in wlib.markets(d).items() if kk[0] in KEEP}
                if not m: continue
                LINE[gid]=(r['t'],d.get('SI') or d.get('_sp'),d.get('LE') or d.get('L') or '',nz(d.get('O1E') or d.get('O1')),nz(d.get('O2E') or d.get('O2')),d.get('S'),m)
pickle.dump((LINE,RES),open('LINE.pkl','wb')); print('line games',len(LINE),'results',len(RES),'subgame kinds',SUB.most_common(8))

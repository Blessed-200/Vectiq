import sys,glob,pickle
sys.path.insert(0,'vq/src')
from vectiq.store.tape import read_tape
N={}
for dd in sys.argv[1:]:
    for p in sorted(glob.glob(dd+'/**/*.zst',recursive=True)):
        for r in read_tape(p):
            if r['k']!='item': continue
            d=r['d']
            if (d.get('SI') or d.get('_sp'))!=85 or r['id'] in N: continue
            N[r['id']]=(d.get('O1'),d.get('O2'),d.get('O1E'),d.get('O2E'))
pickle.dump(N,open('NAMES85.pkl','wb')); print(len(N), list(N.items())[:3])

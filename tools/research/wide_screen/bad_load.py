import sys,glob,pickle,json
sys.path.insert(0,'vq/src')
from vectiq.store.tape import read_tape
recs=[]; res={}
for dd in ['wd3','wd4','wd5','wd6']:
    for p in sorted(glob.glob(dd+'/**/*.zst',recursive=True)):
        for r in read_tape(p):
            k=r['k']
            if k=='result':
                for it in (r['d']['payload'].get('items') or []):
                    if it.get('sportId')==16: res[int(it['id'])]=it
                continue
            d=r['d']
            if (d.get('SI') or d.get('_sp'))==16: recs.append(r)
pickle.dump((recs,res),open('BAD.pkl','wb'))
import collections
print(len(recs),collections.Counter(r['k'] for r in recs),len(res))

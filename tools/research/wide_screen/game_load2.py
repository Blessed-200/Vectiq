import sys,glob,pickle,re
sys.path.insert(0,'vq/src')
from vectiq.store.tape import read_tape
G={}; R={}
def ents(d):
    o={}
    for si,blk in enumerate([d]+(d.get('SG') or [])):
        for ge in blk.get('GE') or []:
            g=ge.get('G')
            for row in ge.get('E') or []:
                for e in (row if isinstance(row,list) else [row]):
                    if e.get('C') is None or e.get('B'): continue
                    o[(si,g,e.get('T'),e.get('P'))]=float(e['C'])
    return o
def pn(d):
    out=[]
    for sg in d.get('SG') or []:
        m=re.search(r'\d+',sg.get('PN') or ''); out.append(int(m[0]) if m else None)
    return out
for dd in sys.argv[2:]:
    for p in sorted(glob.glob(dd+'/**/*.zst',recursive=True)):
        for r in read_tape(p):
            k=r['k']
            if k=='result':
                for it in (r['d']['payload'].get('items') or []):
                    R[int(it['id'])]={'score':it.get('score'),'sport':it.get('sportId'),'champ':it.get('champName'),'t0':it.get('dateStart')}
                continue
            if k!='game': continue
            d=r['d']; S=d.get('S'); t=r['t']
            if not S or t/1000>=S: continue
            e=ents(d)
            if not e: continue
            g=G.get(r['id'])
            if g is None: g=G[r['id']]={'sp':d.get('_sp'),'le':d.get('LE') or d.get('L') or '','S':S,'first':(t,e,pn(d)),'last':(t,e)}
            else: g['last']=(t,e)
pickle.dump((G,R),open(sys.argv[1],'wb')); print(len(G),len(R))

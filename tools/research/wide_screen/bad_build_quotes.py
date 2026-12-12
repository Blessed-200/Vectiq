import pickle,json,collections,sys,math
sys.path.insert(0,'.'); import wlib
recs,res=pickle.load(open('BAD.pkl','rb'))
HI={x['id']:x for x in json.load(open('bad_history.json'))['items'] if x['champId']==2953738}
# outcome sample: full set-score sequences
OUT=[]
for i,x in sorted(HI.items(),key=lambda kv:kv[1]['dateStart']):
    ps=wlib.parse_score(x['score'])
    if ps and ps[2] and len(ps[2])>=2: OUT.append((i,x['opp1'],x['opp2'],ps[0],ps[1],ps[2]))
print('history outcomes',len(OUT))
def feats(o):
    _,p1,p2,sa,sb,per=o
    a=sum(p for p,q in per); b=sum(q for p,q in per)
    return dict(sa=sa,sb=sb,a=a,b=b,tot=a+b,mar=a-b,per=per,nsets=len(per))
F=[feats(o) for o in OUT]
# quotes from first prematch detail snapshot (main + sets)
first={}
for r in recs:
    if r['k']!='game': continue
    d=r['d']
    if not d.get('S') or r['t']/1000>=d['S'] or d.get('LE')!='CB 26. Champions League': continue
    first.setdefault(r['id'],(r['t'],d))
def quotes(d):
    q=[]
    for si,blk in enumerate([d]+(d.get('SG') or [])):
        setn=0
        if si>0:
            import re; m=re.search(r'\d+',blk.get('PN') or ''); setn=int(m[0]) if m else si
        for ge in blk.get('GE') or []:
            for row in ge['E']:
                for e in row:
                    if e.get('B') or e.get('C') is None: continue
                    q.append((setn,ge['G'],e['T'],e.get('P'),float(e['C'])))
    return q
Q={i:quotes(d) for i,(t,d) in first.items()}
pickle.dump((F,OUT,Q,first),open('BADQ.pkl','wb'))
c=collections.Counter()
for i,qs in Q.items():
    for s,g,t,p,cc in qs: c[(s,g,t)]+=1
print(len(c),'(set,G,T) combos'); 
for k,v in sorted(c.items())[:80]: print(k,v)

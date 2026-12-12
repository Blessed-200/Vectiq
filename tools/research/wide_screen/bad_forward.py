"""Forward test of the frozen badminton rule (CB 26 men):
   RULE (frozen 2026-12-12): in 'CB 26. Champions League' (men), bet group 22 / T183 ("total points of the set is EVEN")
   for set 1 and set 2 at the first unblocked pre-start quote, price >= 2.0, flat 1 unit. Settled against the house results.
usage: python bad_forward.py bad_history.json FREEZE_EPOCH tapedir [tapedir...]"""
import sys, glob, json, re, math, collections
sys.path.insert(0, 'src'); sys.path.insert(0, 'tools/research/wide_screen')
from vectiq.store.tape import read_tape
import wlib
hist = {x['id']: x for x in json.load(open(sys.argv[1]))['items']}
freeze = float(sys.argv[2]); seen = {}
for dd in sys.argv[3:]:
    for p in sorted(glob.glob(dd + '/**/*.zst', recursive=True)):
        for r in read_tape(p):
            d = r['d']
            if r['k'] != 'game' or d.get('LE') != 'CB 26. Champions League' or not d.get('S'): continue
            if r['t'] / 1000 >= d['S'] or r['t'] / 1000 < freeze or r['id'] in seen: continue
            q = {}
            for sg in d.get('SG') or []:
                m = re.search(r'\d+', sg.get('PN') or ''); k = int(m[0]) if m else None
                for ge in sg['GE']:
                    if ge['G'] == 22:
                        for row in ge['E']:
                            for e in row:
                                if e['T'] == 183 and not e.get('B') and k in (1, 2): q[k] = e['C']
            if q: seen[r['id']] = (r['t'], q)
pl = []; day = collections.defaultdict(list); nres = 0
for gid, (t, q) in seen.items():
    x = hist.get(gid)
    if not x: continue
    ps = wlib.parse_score(x['score'])
    if not ps or not ps[2]: continue
    nres += 1
    for k, c in q.items():
        if c < 2.0 or k > len(ps[2]): continue
        a, b = ps[2][k - 1]; o = (c - 1) if (a + b) % 2 == 0 else -1
        pl.append(o); day[int(t / 86400000)].append(o)
n = len(pl)
if n < 2: print('bets', n, '(sin datos suficientes)'); sys.exit()
m = sum(pl) / n; sd = math.sqrt(sum((v - m) ** 2 for v in pl) / (n - 1))
print(f'games {len(seen)} settled {nres} bets {n} win {sum(1 for v in pl if v>0)/n*100:.1f}% ROI {m*100:+.1f}% z={m/(sd/math.sqrt(n)):.1f}')
for d in sorted(day): v = day[d]; print(d, len(v), f'ROI {sum(v)/len(v)*100:+.0f}%')

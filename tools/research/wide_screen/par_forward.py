"""Forward test of the PAR rule on the `par` captures: bet "total of the set is EVEN" (group 22 / T183) on sets 1 and 2 at the first
pre-start quote with price >= MIN_PRICE (flat 1 unit), settled against the house results found in the same tapes.
usage: python par_forward.py FREEZE_EPOCH tapedir [tapedir...]   (run from the repo root)"""
import sys, glob, re, math, collections, datetime
sys.path.insert(0, 'src'); sys.path.insert(0, 'tools/research/wide_screen')
from vectiq.store.tape import read_tape
from vectiq.wide import par_ok
import wlib
MIN_PRICE = 2.0
freeze = float(sys.argv[1]); first = {}; res = {}
for dd in sys.argv[2:]:
    for p in sorted(glob.glob(dd + '/**/*.zst', recursive=True)):
        for r in read_tape(p):
            if r['k'] == 'result':
                for it in (r['d']['payload'].get('items') or []): res[int(it['id'])] = it
                continue
            d = r['d']
            if r['k'] != 'game' or not d.get('S') or r['id'] in first: continue
            if not (freeze <= r['t'] / 1000 < d['S']) or not par_ok(d.get('_sp'), d.get('LE') or ''): continue
            q = {}
            for sg in d.get('SG') or []:
                m = re.search(r'\d+', sg.get('PN') or ''); k = int(m[0]) if m else None
                for ge in sg['GE']:
                    if ge['G'] == 22:
                        for row in ge['E']:
                            for e in row:
                                if e['T'] == 183 and not e.get('B') and k in (1, 2): q[k] = e['C']
            if q: first[r['id']] = (r['t'], d['_sp'], d.get('LE'), q)
bets = collections.defaultdict(list); n_games = n_settled = 0
for gid, (t, sp, le, q) in first.items():
    n_games += 1; x = res.get(gid)
    ps = wlib.parse_score(x['score']) if x else None
    if not ps or not ps[2]: continue
    n_settled += 1
    for k, c in q.items():
        if c < MIN_PRICE or k > len(ps[2]): continue
        a, b = ps[2][k - 1]; o = (c - 1) if (a + b) % 2 == 0 else -1
        day = datetime.datetime.fromtimestamp(t / 1000, datetime.UTC).strftime('%m-%d')
        bets[('ALL', 'ALL')].append(o); bets[('sport', sp)].append(o); bets[('day', day)].append(o)
print(f'games with quote {n_games}, settled {n_settled}')
for k, v in sorted(bets.items()):
    n = len(v); m = sum(v) / n
    sd = math.sqrt(sum((x - m) ** 2 for x in v) / (n - 1)) if n > 1 else 0
    print(k, f'bets {n} win {sum(1 for x in v if x>0)/n*100:.1f}% ROI {m*100:+.1f}% z={(m/(sd/math.sqrt(n)) if sd else 0):.1f}')

"""Owner's idea: is the player-total Under better on the non-favourite? Blind, pre-match, main line, all weeks."""
import pickle, numpy as np, pandas as pd
F, L = pickle.load(open('/home/claude/data/otros.pkl', 'rb')); rows = []
for g, v in F.items():
    if g not in L or 'China' in (v[2] or '') or 'Super' in (v[2] or ''): continue
    sets = [((p.get('Value') or {}).get('S1', 0), (p.get('Value') or {}).get('S2', 0)) for p in L[g][1]]
    if sum(max(a, b) >= 11 and abs(a-b) >= 2 for a, b in sets) != len(sets) or max(sum(a > b for a, b in sets), sum(b > a for a, b in sets)) < 4: continue
    q = v[1]; w = {t: C for G, t, P, C, B in q if G == 1 and C and C > 1 and not B}
    if 1 not in w or 3 not in w: continue
    ph = (1/w[1])/(1/w[1] + 1/w[3])
    for pl, (G, o, u) in enumerate(((15, 11, 12), (62, 13, 14))):
        lad = {}
        for gg, t, P, C, B in q:
            if gg == G and P is not None and not B and C and C > 1: lad.setdefault(P, {})[t] = C
        lad = sorted((P, x[o], x[u]) for P, x in lad.items() if o in x and u in x)
        if not lad: continue
        line, ov, un = lad[0]; pts = sum(s[pl] for s in sets); pr = ph if pl == 0 else 1-ph
        rows.append((pr, int(pts < line), un-1 if pts < line else -1, int(pts > line), ov-1 if pts > line else -1))
d = pd.DataFrame(rows, columns=['p', 'gu', 'u', 'go', 'o'])
d['quien'] = pd.cut(d.p, [0, .3, .4, .5, .6, .7, 1], labels=['muy no favorito', 'no favorito', 'algo menos', 'algo favorito', 'favorito', 'muy favorito'])
print(d.groupby('quien', observed=False).agg(n=('u', 'size'), under_gana=('gu', 'mean'), under_rend=('u', 'mean'), over_rend=('o', 'mean')).round(3).to_string())

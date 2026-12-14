"""Blind reading test: 40 unmarked bets (27/11-06/12) without result; also shared-match comparison."""
import pickle, sys, numpy as np, pandas as pd
D = '/home/claude/data/'
B, BL = pickle.load(open(D + 'bets.pkl', 'rb'))
if sys.argv[1] == 'ver':
    p = pd.read_pickle(D + 'c1_picks.pkl'); q = p[p.wk < '2026-W50'].sample(40, random_state=7).sort_values('t'); q.to_pickle(D + 'ciega.pkl')
    for i, r in enumerate(q.itertuples()):
        print(f"{i:2d} {r.league.replace('Masters. ','')[:5]} {r.home.split()[-1][:10]}-{r.away.split()[-1][:10]} k{r.k} [{r.sets}] {r.side[0].upper()}{r.line} @{r.price:.2f} fuerza_jug={r.pl:+.1f}")
    a = B[B.curve == 'azul'].drop_duplicates('gid').set_index('gid'); v = B[B.curve == 'verde'].drop_duplicates('gid').set_index('gid'); g = a.index.intersection(v.index)
    a, v = a.loc[g], v.loc[g]; diff = (a.line != v.line) | (a.side != v.side)
    print(f'\ncompartidos con entrada distinta: {diff.sum()} · azul rend {a[diff].u.mean()*100:+.1f} (set medio {a[diff].k.mean():.1f}) · verde rend {v[diff].u.mean()*100:+.1f} (set medio {v[diff].k.mean():.1f}) · verde entra despues en {100*(v[diff].t > a[diff].t).mean():.0f}%')
    print(f'compartidos identicos: {(~diff).sum()} · rend {a[~diff].u.mean()*100:+.1f}')
    for n, x in (('azul', B[B.curve == 'azul']), ('verde', B[B.curve == 'verde'])):
        print(n, 'por momento de entrada:', x.groupby(x.k.clip(upper=3)).u.agg(['size', 'mean']).round(3).T.to_dict())
else:
    q = pd.read_pickle(D + 'ciega.pkl').reset_index(drop=True); mine = [int(x) for x in sys.argv[2].split(',')]
    top = q.index.isin(mine)
    for lab, m in (('mis 20 elegidas', top), ('las 20 que descarte', ~top), ('20 de mayor valor segun el modelo', q.index.isin(q.ev.sort_values(ascending=False).index[:20]))):
        print(f'{lab:36s} gana {q[m].y.sum()}/{m.sum()} u={q[m].u.sum():+.1f}')

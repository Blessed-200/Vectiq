"""Construye los CSV para laboratorios externos (LLM sin acceso al repo).
Uso: python build_datasets.py <carpeta_con_ledgers> <carpeta_salida>
Ledgers necesarios: st3 st5 st0 sombra calibra st2 (.sqlite). Nunca lee users.json."""
import sys, os, json, sqlite3, datetime as dt
import pandas as pd, numpy as np
src, out = sys.argv[1], sys.argv[2]; os.makedirs(out, exist_ok=True)
C = lambda n: sqlite3.connect(os.path.join(src, n + '.sqlite'))
R_START = 1796000000000  # 27/11
CONJ_START_MS = None
def dia(ts_ms): return (dt.datetime.fromtimestamp(ts_ms/1000-10*3600, dt.UTC)).strftime('%Y-%m-%d')
def hora(ts_ms): return (dt.datetime.fromtimestamp(ts_ms/1000-4*3600, dt.UTC)).strftime('%H:%M')
def utc(ts_ms): return dt.datetime.fromtimestamp(ts_ms/1000, dt.UTC).strftime('%Y-%m-%d %H:%M:%S')
def split(p):
    a = (p or '').split(' vs ');  return (a[0], a[1]) if len(a) == 2 else (p or '', '')
def lad(s):
    try: return '|'.join(f'{l:g}/{o:g}/{u:g}' for l, o, u in json.loads(s))
    except Exception: return ''
# ---------------- mercado (calibra.mkt) y datos de partido (st2.obs)
mk = pd.read_sql("select game_id,k,ts_ms,league,centre,ladder,final from mkt", C('calibra'))
M = {}
for r in mk.itertuples():
    M.setdefault(r.game_id, {'liga': r.league})[r.k] = (r.ts_ms, r.centre, lad(r.ladder), r.final)
obs = {}
for gid, k, d in C('st2').execute("select game_id,k,data from obs"):
    try: j = json.loads(d)
    except Exception: continue
    o = obs.setdefault(gid, {})
    o['players'] = j.get('players') or o.get('players'); o['start'] = j.get('start_ts') or o.get('start')
    o['league'] = j.get('league') or o.get('league')
    if j.get('sets'): o['sets%d' % k] = ';'.join(f'{a}-{b}' for a, b in j['sets'])
# finales recuperados desde ledgers de apuestas
fin = {}
BET_DBS = {n: C(n) for n in ('st3', 'st5', 'st0', 'sombra')}
for n, db in BET_DBS.items():
    for g, f in db.execute("select game_id,final_total from bets where final_total is not null"): fin[g] = f
# ---------------- boletos
rows = []
alerts = {}
for g, kind, ts, line, price in BET_DBS['st3'].execute("select game_id,kind,ts_ms,line,price from alerts"):
    alerts[(g, {'bet': 'ST3', 'st5': 'ST5', 'st0': 'ST0'}.get(kind, kind))] = (ts, line, price)
for leg, n in enumerate(('st3', 'st5', 'st0')):
    name = n.upper()
    for (id_, ts, g, pl, lg, sets, side, line, price, p, ev, stake, close, final, res, pnl, start) in BET_DBS[n].execute(
            "select id,ts_ms,game_id,players,league,sets,side,line,price,p_model,ev,stake,closing_price,final_total,result,pnl,start_ts from bets"):
        k = (sets or '').count('-') if sets else 0
        if leg == 0 and price < 2.10 - 1e-9: continue
        if leg == 1 and not (0.15 < (ev or 0) <= 0.30 + 1e-9 and k <= 2): continue
        a = alerts.get((g, name))
        rows.append(dict(ticket=f'{name}-{id_}', estrategia=name, tipo='real', ts_ms=ts, game_id=g, liga=lg, players=pl, sets_previos=sets or '',
                         lado=side, linea=line, cuota=price, ev_modelo=ev, p_modelo=p, cuota_cierre=close, total_final=final or fin.get(g), res=res,
                         inicio_ms=(start or 0) * 1000, alerta_enviada=int(a is not None), alerta_linea=a[1] if a else None, alerta_cuota=a[2] if a else None,
                         conj_estado='', conj_c=None, conj_peso=None))
sdb = BET_DBS['sombra']
cj = {r[0]: r[1:] for r in sdb.execute("select bet_id,status,c,w,pct from conj")}
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..', 'src'))
from vectiq.signals import conjunta as cjmod
real = {'st3': BET_DBS['st3'], 'st5': BET_DBS['st5'], 'st0': BET_DBS['st0']}
for (id_, rule, ts, g, pl, lg, k, sets, side, line, price, final, res, pnl, start) in sdb.execute(
        "select id,rule,ts_ms,game_id,players,league,k,sets,side,line,price,final_total,result,pnl,start_ts from bets"):
    st, c, w, pct = cj.get(id_, ('', None, None, None))
    csys = cjmod.confluence(sdb, dict(rule=rule, game_id=g, side=side, ts_ms=ts), real, BET_DBS['st3'])[0]
    rows.append(dict(ticket=f'{rule}-{id_}', estrategia=rule, tipo='sombra', ts_ms=ts, game_id=g, liga=lg, players=pl, sets_previos=sets or '',
                     lado=side, linea=line, cuota=round(price, 3), ev_modelo=None, p_modelo=None, cuota_cierre=None, total_final=final or fin.get(g), res=res,
                     inicio_ms=(start or 0) * 1000, alerta_enviada=int(st == 'sent'), alerta_linea=None, alerta_cuota=None,
                     conj_estado=st, conj_c=csys, conj_peso=w))
T = pd.DataFrame(rows)
T['res'] = T.res.fillna('abierta').replace({'V': 'anulada'})
T['u'] = np.where(T.res == 'W', T.cuota - 1, np.where(T.res == 'L', -1.0, np.nan)).round(4)
T[['jugador_a', 'jugador_b']] = [split(p) for p in T.players]
T['dia_cuba'] = [dia(t) for t in T.ts_ms]; T['hora_cuba'] = [hora(t) for t in T.ts_ms]; T['ts_utc'] = [utc(t) for t in T.ts_ms]
T['n_sets_previos'] = T.sets_previos.str.count('-')
T['min_desde_inicio'] = np.where(T.inicio_ms > 0, ((T.ts_ms - T.inicio_ms) / 60000).round(1), np.nan)
# otras estrategias en el mismo partido y lado (cualquier momento)
grp = T.groupby(['game_id', 'lado']).estrategia.apply(lambda s: sorted(set(s)))
T['otras_estrategias'] = [';'.join(x for x in grp[(g, l)] if x != e) for g, l, e in zip(T.game_id, T.lado, T.estrategia)]
T['n_estrategias_mismo_lado'] = 1 + T.otras_estrategias.map(lambda s: len(s.split(';')) if s else 0)
# contexto de mercado
for k in (0, 1, 2):
    T[f'centro_k{k}'] = [round(M.get(g, {}).get(k, (0, np.nan))[1], 2) if M.get(g, {}).get(k) else np.nan for g in T.game_id]
    T[f'escalera_k{k}'] = [M.get(g, {}).get(k, (0, 0, ''))[2] if M.get(g, {}).get(k) else '' for g in T.game_id]
T['fase'] = np.where(T.dia_cuba < '2026-11-27', 'antes_de_sombra', np.where(T.dia_cuba < '2026-12-04', 'sombra_sin_conjunta', 'con_conjunta'))
T = T.sort_values('ts_ms').reset_index(drop=True)
cols = ['ticket', 'estrategia', 'tipo', 'fase', 'dia_cuba', 'hora_cuba', 'ts_utc', 'game_id', 'liga', 'jugador_a', 'jugador_b', 'sets_previos', 'n_sets_previos',
        'min_desde_inicio', 'lado', 'linea', 'cuota', 'res', 'u', 'total_final', 'cuota_cierre', 'ev_modelo', 'p_modelo', 'alerta_enviada', 'alerta_linea', 'alerta_cuota',
        'conj_estado', 'conj_c', 'conj_peso', 'otras_estrategias', 'n_estrategias_mismo_lado', 'centro_k0', 'centro_k1', 'centro_k2', 'escalera_k0', 'escalera_k1', 'escalera_k2']
T = T[cols]
T.to_csv(os.path.join(out, 'vectiq_boletos_COMPLETO.csv'), index=False, float_format='%.4g')
cc = [c for c in cols if not c.startswith('escalera') and c not in ('ts_utc', 'cuota_cierre', 'p_modelo', 'alerta_linea', 'alerta_cuota', 'fase', 'tipo', 'n_sets_previos', 'n_estrategias_mismo_lado', 'conj_peso')]
Tc = T[T.dia_cuba >= '2026-11-27'][cc]
Tc.to_csv(os.path.join(out, 'vectiq_boletos_COMPACTO.csv'), index=False, float_format='%.4g')
# ---------------- partidos
box = T.groupby('game_id').apply(lambda x: '|'.join(sorted(set(f'{e}:{l}' for e, l in zip(x.estrategia, x.lado)))))
P = []
for g, m in M.items():
    o = obs.get(g, {}); t0 = m.get(0) or m.get(1) or m.get(2); ts = t0[0]
    pa, pb = split(o.get('players'))
    f = next((m[k][3] for k in (0, 1, 2) if k in m and m[k][3] == m[k][3] and m[k][3] is not None), None)
    f = f if f is not None else fin.get(g)
    row = dict(game_id=g, inicio_utc=utc((o.get('start') or ts/1000) * 1000) if o.get('start') else utc(ts), dia_cuba=dia(ts), hora_cuba=hora(ts), liga=m['liga'] or o.get('league'), jugador_a=pa, jugador_b=pb,
               set1=o.get('sets1', ''), sets_k2=o.get('sets2', ''), total_final=f)
    for k in (0, 1, 2):
        mm = m.get(k); row[f'centro_k{k}'] = round(mm[1], 2) if mm else None; row[f'escalera_k{k}'] = mm[2] if mm else ''
    row['residuo_k0'] = round(f - m[0][1], 1) if (f is not None and 0 in m) else None
    row['residuo_k1'] = round(f - m[1][1], 1) if (f is not None and 1 in m) else None
    row['boletos'] = box.get(g, ''); P.append(row)
P = pd.DataFrame(P).sort_values('inicio_utc')
P.to_csv(os.path.join(out, 'vectiq_partidos_COMPLETO.csv'), index=False, float_format='%.4g')
Pc = P[P.dia_cuba >= '2026-11-27'].drop(columns=['escalera_k0', 'escalera_k2', 'sets_k2', 'inicio_utc', 'residuo_k0', 'residuo_k1'])
Pc = Pc.sample(frac=0.5, random_state=7).sort_values(['dia_cuba', 'hora_cuba'])
Pc.to_csv(os.path.join(out, 'vectiq_partidos_COMPACTO.csv'), index=False, float_format='%.4g')
for f in sorted(os.listdir(out)):
    if f.endswith('.csv'):
        p = os.path.join(out, f); print(f, os.path.getsize(p) // 1024, 'KB', sum(1 for _ in open(p)) - 1, 'filas')

# ---------------- referencia de validación: estrategia x día (cuba) -> n, aciertos, unidades
V = T[T.res.isin(['W', 'L'])].groupby(['estrategia', 'dia_cuba']).agg(n=('u', 'size'), aciertos=('res', lambda x: int((x == 'W').sum())), unidades=('u', 'sum')).round(3).reset_index()
V.to_csv(os.path.join(out, 'vectiq_referencia_por_dia.csv'), index=False)
W = T[T.res.isin(['W', 'L'])]
def resumen(x):
    return pd.Series({'n': len(x), 'acierto_%': round(100 * (x.res == 'W').mean(), 1), 'ROI_%': round(100 * x.u.mean(), 1), 'unidades': round(x.u.sum(), 1)})
print('\nGENERADO', dt.datetime.now(dt.UTC).strftime('%Y-%m-%d %H:%M UTC'), '| ultimo boleto', T.ts_utc.iloc[-1])
print('\n== desde 27/11 (dia cuba) por estrategia'); print(W[W.dia_cuba >= '2026-11-27'].groupby('estrategia').apply(resumen).to_string())
print('\n== ST historial completo'); print(W[W.tipo == 'real'].groupby('estrategia').apply(resumen).to_string())
Rr = W[W.tipo == 'sombra']; print('\n== R todas', resumen(Rr).to_dict()); print('== R ciego (>= 03/12 10:00 UTC)', resumen(Rr[Rr.ts_utc >= '2026-12-03 10:00:00']).to_dict())
print('== ST3+ST5+ST0 desde 27/11', resumen(W[(W.tipo == 'real') & (W.dia_cuba >= '2026-11-27')]).to_dict())
print('== conjunta enviadas (R con alerta_enviada=1)', resumen(Rr[Rr.alerta_enviada == 1]).to_dict())

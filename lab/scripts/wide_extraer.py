"""WIDE etapa A: de cada pieza cruda saca (1) resultados oficiales y (2) primera/última cuota prepartido
por partido (grupos G1,2,3,4,5,6,15,17,62,19,22). Guarda un pickle por pieza y borra el crudo.
Reanudable: si ya existe el pickle de la pieza, la salta. Sin modelos, sin filtros por beneficio."""
import io, json, os, pickle, shutil, subprocess, sys, tarfile, glob, urllib.request
import zstandard as z
OUT = '/home/claude/data/wide_x'; TMP = OUT + '/tmp'
G_OK = {1, 2, 3, 4, 5, 6, 15, 17, 62, 19, 22}
def flat_item(d):
    return [(e['G'], e['T'], e.get('P'), e['C']) for e in (d.get('E') or []) if e.get('G') in G_OK and 'C' in e]
def flat_game(d):
    o = []
    for g in d.get('GE') or []:
        if g.get('G') not in G_OK: continue
        for col in g.get('E') or []:
            for e in col:
                if 'C' in e: o.append((e['G'], e['T'], e.get('P'), e['C']))
    return o
def process(path):
    res = {}; m = {}
    for f in sorted(glob.glob(path + '/**/*.zst', recursive=True)):
        try:
            r = z.ZstdDecompressor().stream_reader(open(f, 'rb'))
            for line in io.TextIOWrapper(r, encoding='utf8'):
                if '"k":"result"' in line:
                    o = json.loads(line)
                    for it in o['d']['payload'].get('items', []):
                        res[it['id']] = (it['sportId'], it['champName'], it['opp1'], it['opp2'], it['score'], it['dateStart'])
                elif '"k":"item"' in line or '"k":"game"' in line:
                    o = json.loads(line); d = o['d']; k = o['k']
                    S = d.get('S'); 
                    if not S or o['t'] / 1000 >= S: continue
                    lad = flat_item(d) if k == 'item' else flat_game(d)
                    if not lad: continue
                    r0 = m.get(o['id'])
                    if r0 is None:
                        m[o['id']] = r0 = {'sp': d.get('SI', d.get('_sp')), 'le': d.get('LE') or d.get('L'), 'o1': d.get('O1'), 'o2': d.get('O2'),
                                           'S': S, 'tn': d.get('TN'), 'first': {}, 'last': {}, 't0': o['t'], 't1': o['t']}
                    for g, t, p, c in lad:
                        r0['first'].setdefault((g, t, p), c); r0['last'][(g, t, p)] = c
                    r0['t1'] = o['t']
        except Exception as e:
            print('err', f, e, file=sys.stderr)
    return res, m
def main(names):
    os.makedirs(TMP, exist_ok=True)
    for n in names:
        pk = f'{OUT}/{n}.pkl'
        if os.path.exists(pk): continue
        tar = f'{TMP}/{n}'; d = f'{TMP}/x_{n}'
        ok = False
        for _ in range(4):
            subprocess.run(['curl', '-sL', '-o', tar, f'https://github.com/Blessed-200/Vectiq/releases/download/wide/{n}'])
            try:
                shutil.rmtree(d, ignore_errors=True); tarfile.open(tar).extractall(d); ok = True; break
            except Exception: pass
        if not ok: print('FALLO', n, flush=True); continue
        res, m = process(d)
        pickle.dump((res, m), open(pk, 'wb'))
        shutil.rmtree(d, ignore_errors=True); os.remove(tar)
        print('ok', n, len(res), len(m), flush=True)
if __name__ == '__main__':
    a = json.load(urllib.request.urlopen('https://api.github.com/repos/Blessed-200/Vectiq/releases/tags/wide'))['assets']
    names = sorted(x['name'] for x in a if x['name'].startswith('wide-') and x['name'].count('_') == 1)
    k, n = int(sys.argv[1]), int(sys.argv[2])
    main(names[k::n])

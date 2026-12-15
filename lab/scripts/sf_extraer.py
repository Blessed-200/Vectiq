"""FÚTBOL CORTO a fondo: serie temporal completa (marcador, reloj, periodo, cuotas abiertas/bloqueadas) de las ligas cortas/virtuales del wide
+ resultados oficiales. Un pickle por pieza; reanudable; sin filtros por beneficio."""
import io, json, os, pickle, shutil, subprocess, sys, tarfile, glob, urllib.request
import zstandard as z
OUT = '/home/claude/data/sf2'; TMP = OUT + '/tmp'
KW = ('Short Football', '5x5', '4х4', '4x4', 'LFL', 'MLS+', 'Student League', 'Subsoccer', '3x3', '2x2')
def lad(d):
    o = []
    for e in d.get('E') or []:
        if 'C' in e: o.append((e['G'], e['T'], e.get('P'), e['C'], 1 if e.get('B') else 0))
    for a in d.get('AE') or []:
        for e in a.get('ME') or []:
            if 'C' in e: o.append((e['G'], e['T'], e.get('P'), e['C'], 1 if e.get('B') else 0))
    return tuple(o)
def process(path):
    res = {}; m = {}
    for f in sorted(glob.glob(path + '/**/*.zst', recursive=True)):
        try:
            r = z.ZstdDecompressor().stream_reader(open(f, 'rb'))
            for line in io.TextIOWrapper(r, encoding='utf8'):
                if '"k":"result"' in line:
                    o = json.loads(line)
                    for it in o['d']['payload'].get('items', []):
                        if it['sportId'] == 1 and any(k in it['champName'] for k in KW):
                            res[it['id']] = (it['champName'], it['opp1'], it['opp2'], it['score'], it['dateStart'])
                elif '"k":"item"' in line:
                    if '"SI":1,' not in line and '"SI": 1,' not in line: pass
                    o = json.loads(line); d = o['d']
                    if d.get('SI') != 1: continue
                    l = d.get('LE') or d.get('L') or ''
                    if not any(k in l for k in KW): continue
                    sc = d.get('SC') or {}; fs = sc.get('FS') or {}
                    snap = (o['t'], sc.get('TS'), sc.get('CP'), fs.get('S1', 0), fs.get('S2', 0), lad(d))
                    r0 = m.get(o['id'])
                    if r0 is None: m[o['id']] = r0 = {'le': l, 'o1': d.get('O1'), 'o2': d.get('O2'), 'S': d.get('S'), 'snaps': []}
                    sn = r0['snaps']
                    if not sn or sn[-1][1:] != snap[1:]: sn.append(snap)
        except Exception as e:
            print('err', f, e, file=sys.stderr)
    return res, m
def main(names):
    os.makedirs(TMP, exist_ok=True)
    for n in names:
        pk = f'{OUT}/{n}.pkl'
        if os.path.exists(pk): continue
        tar = f'{TMP}/{n}'; d = f'{TMP}/x_{n}'; ok = False
        for _ in range(4):
            subprocess.run(['curl', '-sL', '-o', tar, f'https://github.com/Blessed-200/Vectiq/releases/download/wide/{n}'])
            try:
                shutil.rmtree(d, ignore_errors=True); tarfile.open(tar).extractall(d); ok = True; break
            except Exception: pass
        if not ok: print('FALLO', n, flush=True); continue
        res, m = process(d); pickle.dump((res, m), open(pk, 'wb'))
        shutil.rmtree(d, ignore_errors=True); os.remove(tar); print('ok', n, len(res), len(m), flush=True)
if __name__ == '__main__':
    a = json.load(urllib.request.urlopen('https://api.github.com/repos/Blessed-200/Vectiq/releases/tags/wide'))['assets']
    names = sorted(x['name'] for x in a if x['name'].startswith('wide-') and x['name'].count('_') == 1)
    k, n = int(sys.argv[1]), int(sys.argv[2]); main(names[k::n])

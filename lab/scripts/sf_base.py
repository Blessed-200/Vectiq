import glob, pickle, collections
def load():
    res = {}; M = {}
    for f in sorted(glob.glob('/home/claude/data/sf2/wide-*.pkl')):
        r, m = pickle.load(open(f, 'rb')); res.update(r)
        for i, v in m.items():
            if i not in M: M[i] = v
            else:
                M[i]['snaps'] += v['snaps']
    for v in M.values():
        v['snaps'].sort(key=lambda s: s[0])
        d = []
        for s in v['snaps']:
            if not d or d[-1][1:] != s[1:]: d.append(s)
        v['snaps'] = d
    return res, M

"""One-off: find the feed route/params that list the human-gamer Esoccer leagues (Battle, GG League, Volta)."""
import json, os, re, collections
from vectiq.feed.client import BetwinnerClient
bases = [b for b in (os.environ.get("BW_BASE_URLS") or "https://betwinner2.com").split(",") if b]
c = BetwinnerClient(bases, max_rps=3, proxy=os.environ.get("BW_PROXY_URL") or None)
PAT = re.compile(r"esoccer|volta|gg league|battle", re.I)
out = []
def leagues(items):
    cnt = collections.Counter()
    for it in items:
        cnt[(it.get("LI"), str(it.get("LE") or it.get("L") or ""))] += 1
    return cnt
def try_(label, path, params):
    r = c._get(path, params)
    p = r.payload if r.ok else None
    val = (p or {}).get("Value") if isinstance(p, dict) else None
    n = len(val) if isinstance(val, list) else None
    hit = []
    txt = json.dumps(p, ensure_ascii=False) if p is not None else ""
    for m in PAT.finditer(txt):
        hit.append(txt[max(0, m.start() - 60): m.end() + 60])
        if len(hit) >= 3: break
    print(label, "ok", r.ok, "status", getattr(r, "status", None), "n", n, "size", r.size, "hits", len(PAT.findall(txt)), hit[:2], flush=True)
    out.append({"label": label, "path": path, "params": params, "ok": r.ok, "n": n, "hits": len(PAT.findall(txt)), "sample": hit,
                "leagues": [[li, le, k] for (li, le), k in leagues(val).most_common(200)] if isinstance(val, list) else None})
LIVE = "/service-api/LiveFeed/Get1x2_VZip"
LINE = "/service-api/LineFeed/Get1x2_VZip"
base = {"count": 1000, "lng": "es", "mode": 4}
for cf in (1, 2, 3, 4, 5):
    try_(f"live s1 cyberFlag={cf}", LIVE, {**base, "sports": 1, "cyberFlag": cf})
try_("live cyberFlag=4 nosport", LIVE, {**base, "cyberFlag": 4})
try_("live virtualSports", LIVE, {**base, "sports": 1, "virtualSports": "true"})
try_("live s40 esports", LIVE, {**base, "sports": 40})
try_("live s1 gr=...", LIVE, {**base, "sports": 1, "gr": 4})
for p in ("GetSportsShortZip", "GetChampsZip", "GetTopGamesStatZip", "GetSportsZip", "Get1x2_VZip"):
    for feed in ("LiveFeed", "LineFeed"):
        try_(f"{feed}/{p}", f"/service-api/{feed}/{p}", {"lng": "es", "sports": 1, "count": 1000, "mode": 4, "withCountries": "true", "gr": 4})
try_("live sports=1 champs?", LIVE, {**base, "sports": 1, "champs": ""})
json.dump(out, open("esoccer_probe2.json", "w"), ensure_ascii=False)

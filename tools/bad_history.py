"""One-off: pull the house's finished badminton results (all known leagues) for the last N days through the results service."""
import json, os, sys, time
from vectiq.feed.client import BetwinnerClient
from vectiq.feed.results import day_window

CHAMPS = [1844727, 1844731, 2953738, 2954130, 2638189, 1844733, 2638187, 2638190, 2638186, 1844737, 1844730, 2638191, 1927478]
DAYS = int(sys.argv[1]) if len(sys.argv) > 1 else 60
if os.environ.get("BH_CHAMPS"):
    CHAMPS = [int(x) for x in os.environ["BH_CHAMPS"].split(",") if x.strip()]
OUTFILE = os.environ.get("BH_OUT", "bad_history.json")
bases = [b for b in (os.environ.get("BW_BASE_URLS") or "https://betwinner2.com").split(",") if b]
c = BetwinnerClient(bases, max_rps=3, proxy=os.environ.get("BW_PROXY_URL") or None)
out, stats = {}, []
now = int(time.time())
for champ in CHAMPS:
    empty = 0
    for k in range(DAYS):
        d0, d1 = day_window(now - k * 86400)
        r = c.results(champ, d0, d1)
        items = (r.payload or {}).get("items") or [] if r.ok and r.payload else []
        for it in items:
            out[int(it["id"])] = it
        stats.append((champ, k, r.ok, len(items)))
        empty = 0 if items else empty + 1
        if empty >= 12:
            break
    print(champ, "days asked", sum(1 for s in stats if s[0] == champ), "items", sum(s[3] for s in stats if s[0] == champ), flush=True)
json.dump({"items": list(out.values()), "stats": stats}, open(OUTFILE, "w"))
print("total", len(out))

"""One-off: where do the human-gamer Esoccer leagues (Esoccer Battle, GG League, Volta...) live in the Betwinner feed?
Asks live+line lists with several counts for sports 1 and 85 (and a few others), counts leagues, saves one full GetGameZip sample."""
import json, os, re, sys, collections
from vectiq.feed.client import BetwinnerClient
bases = [b for b in (os.environ.get("BW_BASE_URLS") or "https://betwinner2.com").split(",") if b]
c = BetwinnerClient(bases, max_rps=3, proxy=os.environ.get("BW_PROXY_URL") or None)
PAT = re.compile(r"esoccer|volta|gg league|battle|8 min|h2h|cyber|2x4|virtual", re.I)
rep = {"lists": [], "leagues": {}, "sample": None}
first = None
for sport in (1, 85):
    for kind in ("live", "line"):
        for count in (250, 1000, 5000):
            r = c.live_list(sport, count) if kind == "live" else c.line_list(sport, count)
            items = (r.payload or {}).get("Value") or [] if r.ok and r.payload else []
            rep["lists"].append({"sport": sport, "kind": kind, "count": count, "ok": r.ok, "n": len(items), "bytes": r.size})
            cnt = collections.Counter()
            for it in items:
                le = str(it.get("LE") or it.get("L") or "")
                cnt[(it.get("LI"), le)] += 1
                if PAT.search(le) and first is None and kind == "line":
                    first = it
            key = f"{sport}/{kind}/{count}"
            rep["leagues"][key] = [[li, le, n] for (li, le), n in cnt.most_common(400)]
            print(key, len(items), "leagues", len(cnt), "pattern-matching", sum(n for (li, le), n in cnt.items() if PAT.search(le)), flush=True)
if first:
    r = c.game(int(first["I"]))
    rep["sample"] = {"item": first, "game": r.payload if r.ok else None}
json.dump(rep, open("esoccer_probe.json", "w"))
for k, v in rep["leagues"].items():
    m = [x for x in v if PAT.search(x[1])]
    print(k, m[:25])

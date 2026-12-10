"""Screen 1 of the all-sports capture: is the TOTAL (group 17) priced with a bias, per sport and league?

Method (raw tape only): for each finished match take the first ladder seen (pre-match `line` or first live record),
pick the central line (over/under prices closest), and settle Under and Over at that price against the final total.
Totals = goals/points: FS sum, or the sum of period points for set sports. Unit ROI (W=price-1, L=-1, push 0).
Output: per sport and per league N, mean(final - line), ROI Under / Over with z, so only large-N rows are believed.
A match counts as FINISHED only if the capture wrote a `gone` record for it (it left the live list for several polls);
the tape stores records only on change, so "no recent record" does NOT mean finished (first screen, 8 Dec, got this wrong).
Usage: python screen.py <dir with *.jsonl.zst (any depth)> [--min-n 30] [--end-guard-min 8]
"""
from __future__ import annotations

import argparse
import math
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "src"))
from vectiq.store.tape import read_tape  # noqa: E402


def entries(d: dict):
    for e in d.get("E") or []:
        yield e
    for b in d.get("AE") or []:
        for e in b.get("ME") or []:
            yield e
    for ge in d.get("GE") or []:
        rows = ge.get("E") or []
        for row in rows:
            for e in (row if isinstance(row, list) else [row]):
                yield e


def central_total(d: dict):
    over, under = {}, {}
    for e in entries(d):
        if e.get("G") != 17 or e.get("P") is None or e.get("B"):
            continue
        (over if e.get("T") == 9 else under if e.get("T") == 10 else {})[e["P"]] = float(e["C"])
    both = [(abs(over[p] - under[p]), p) for p in over if p in under]
    if not both:
        return None
    _, p = min(both)
    return p, over[p], under[p]


def total_points(d: dict):
    sc = d.get("SC") or {}
    fs = sc.get("FS") or {}
    if fs and not (d.get("SI") in SET_SPORTS):          # the feed omits the key of a side with 0
        return int(fs.get("S1", 0)) + int(fs.get("S2", 0))
    tot, seen = 0, False
    for p in sc.get("PS") or []:
        v = p.get("Value") or {}
        if "S1" in v or "S2" in v:
            tot += int(v.get("S1", 0)) + int(v.get("S2", 0)); seen = True
    return tot if seen else None


SET_SPORTS = {10, 6, 4, 16, 29, 94, 200, 282}


def main() -> None:
    ap = argparse.ArgumentParser(); ap.add_argument("root"); ap.add_argument("--min-n", type=int, default=30)
    ap.add_argument("--end-guard-min", type=float, default=8.0); a = ap.parse_args()
    opened, last, meta, gone, lastts = {}, {}, {}, set(), {}
    t_end = 0
    for p in sorted(Path(a.root).rglob("*.jsonl.zst")):
        for r in read_tape(p):
            gid, d, t = r["id"], r["d"], r["t"]
            t_end = max(t_end, t)
            if gid not in opened:
                ct = central_total(d)
                if ct and r["k"] in ("line", "item", "game"):
                    opened[gid] = (t, *ct, (d.get("SC") or {}).get("TS") or 0)
            if r["k"] == "gone":
                gone.add(gid)
                lastts[gid] = (d.get("SC") or {}).get("TS")
                tp = total_points({"SC": d.get("SC"), "SI": d.get("SI") or d.get("_sp")})
                if tp is not None:
                    last[gid] = (t, tp)
                meta.setdefault(gid, (d.get("SI") or d.get("_sp"), "", d.get("LE") or d.get("L") or ""))
                continue
            if r["k"] in ("item", "game"):
                tp = total_points(d)
                if tp is not None:
                    last[gid] = (t, tp)
                meta[gid] = (d.get("SI") or d.get("_sp"), d.get("SE") or "", d.get("LE") or d.get("L") or "")
    # A match that leaves the list is not necessarily over: some are withdrawn early or never start (their last
    # state is a partial score, which fakes an Under edge). Completeness is judged per league from the match
    # clock: the league's full length D = 80th percentile of the last clock of its matches; a match counts only
    # if its last clock >= 0.97 D and the ladder was read in the first 20 % of the clock.
    byleague = defaultdict(list)
    for gid in gone:
        if isinstance(lastts.get(gid), (int, float)) and gid in meta:
            byleague[(meta[gid][0], meta[gid][2])].append(lastts[gid])
    D = {k: sorted(v)[int(0.8 * (len(v) - 1))] for k, v in byleague.items() if len(v) >= 10}
    rows = defaultdict(list)
    for gid, (t0, line, po, pu, ts0) in opened.items():
        if gid not in last or gid not in gone:
            continue                       # not known to be finished
        key = (meta[gid][0], meta[gid][2])
        if key not in D or D[key] <= 0 or not isinstance(lastts.get(gid), (int, float)):
            continue                       # no match clock: cannot tell complete from truncated
        if lastts[gid] < 0.97 * D[key] or ts0 > 0.2 * D[key]:
            continue
        fin = last[gid][1]
        sp, nm, lg = meta[gid]
        ru = 0.0 if fin == line else (pu - 1 if fin < line else -1.0)
        ro = 0.0 if fin == line else (po - 1 if fin > line else -1.0)
        rows[("sport", sp, nm)].append((fin - line, ru, ro)); rows[("league", sp, f"{nm} | {lg}")].append((fin - line, ru, ro))
    def stat(v):
        n = len(v); out = [n]
        for i in range(3):
            xs = [x[i] for x in v]; m = sum(xs) / n
            sd = math.sqrt(sum((x - m) ** 2 for x in xs) / max(1, n - 1)) or 1e-9
            out += [m, m / (sd / math.sqrt(n))]
        return out
    for kind in ("sport", "league"):
        print(f"\n== {kind} ==  N | bias(final-line) z | Under ROI z | Over ROI z")
        for k, v in sorted(((k, v) for k, v in rows.items() if k[0] == kind and len(v) >= a.min_n), key=lambda kv: -abs(stat(kv[1])[4])):
            n, b, bz, ru, uz, ro, oz = stat(v)
            print(f"{k[2][:60]:60s} {n:5d} | {b:+7.2f} {bz:+5.1f} | {ru*100:+6.1f}% {uz:+5.1f} | {ro*100:+6.1f}% {oz:+5.1f}")


if __name__ == "__main__":
    main()

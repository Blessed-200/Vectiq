#!/usr/bin/env python3
"""Forensic, point-in-time classification of ST0 misses on the Masters B07 tape.

Run from the repository root:
  PYTHONPATH=src python lab/phase1_misses_st0.py \
    --calibra-db /path/to/calibra.sqlite --st0-db /path/to/st0.sqlite \
    --st2-db /path/to/st2.sqlite --tape-dir /path/to/tape \
    --json lab/phase1_misses_st0.json --markdown lab/phase1_misses_st0.md

Only the public market/rating ledgers and raw tape are read. The script does not
open user, session, or token files. It evaluates every missed candidate, not
only winners; conditioning a bucket on winning would make its measured hit
rate 100% by construction and its EV meaningless.
"""
from __future__ import annotations

import argparse
import io
import json
import math
import random
import sqlite3
import statistics

from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterable

import numpy as np

from vectiq.feed.schema import MatchState, parse_item
from vectiq.signals import players, st0, st3

try:
    import orjson
except ImportError:
    orjson = None

BUCKETS = (
    "B1_precio_bajo",
    "B2_rating_filtro",
    "B3_sin_linea",
    "B4_timing",
    "B5_otro",
)
DAY_SHIFT_SECONDS = 11 * 60 * 60  # Cuban betting day: 06:00 to 06:00, UTC-5.
BOOTSTRAP_REPLICATES = 2000
BOOTSTRAP_SEED = 41023


@dataclass(frozen=True)
class MarketEvent:
    game_id: int
    ts_ms: int
    day: str
    league: str
    centre: float
    final: float
    ladder: tuple[tuple[float, float, float], ...]


@dataclass(frozen=True)
class Snapshot:
    ts_ms: int
    start_ts_ms: int | None
    league: str
    best_of: int | None
    home: str
    away: str
    line: float
    over: float
    under: float
    rung_count: int
    valid_prematch: bool


def cuba_day(ts_ms: int) -> str:
    return datetime.fromtimestamp(
        ts_ms / 1000 - DAY_SHIFT_SECONDS, timezone.utc
    ).date().isoformat()


def first_full_day_after_warmup(tape_start_ms: int) -> str:
    warmup_ms = tape_start_ms + 15 * 86_400_000
    warmup_day = datetime.strptime(cuba_day(warmup_ms), "%Y-%m-%d").date()
    day_start = datetime.combine(
        warmup_day, datetime.min.time(), timezone.utc
    ).timestamp() * 1000 + DAY_SHIFT_SECONDS * 1000
    if day_start < warmup_ms:
        warmup_day += timedelta(days=1)
    return warmup_day.isoformat()


def _read_shard(path: Path) -> Iterable[dict[str, Any]]:
    try:
        import zstandard
    except ImportError as exc:
        raise RuntimeError("Instala la dependencia declarada zstandard para leer la cinta") from exc
    with path.open("rb") as fh:
        reader = zstandard.ZstdDecompressor().stream_reader(fh, read_across_frames=True)
        with io.BufferedReader(reader) as buffered:
            for line in buffered:
                if line.strip():
                    yield orjson.loads(line) if orjson else json.loads(line)


def _market_ladder(raw: str) -> tuple[tuple[float, float, float], ...]:
    try:
        rows = json.loads(raw)
        ladder = tuple(
            (float(row[0]), float(row[1]), float(row[2]))
            for row in rows
            if len(row) >= 3 and float(row[1]) > 1 and float(row[2]) > 1
        )
    except (TypeError, ValueError, json.JSONDecodeError):
        return ()
    return tuple(sorted(ladder))


def load_market_events(db_path: Path) -> list[MarketEvent]:
    with sqlite3.connect(db_path) as db:
        rows = db.execute(
            "SELECT game_id, ts_ms, league, centre, final, ladder "
            "FROM mkt WHERE k=0 AND final IS NOT NULL ORDER BY ts_ms"
        ).fetchall()
    events: list[MarketEvent] = []
    for game_id, ts_ms, league, centre, final, raw_ladder in rows:
        ladder = _market_ladder(raw_ladder)
        if not ladder or centre is None or final is None:
            continue
        events.append(
            MarketEvent(
                int(game_id),
                int(ts_ms),
                cuba_day(int(ts_ms)),
                str(league or ""),
                float(centre),
                float(final),
                ladder,
            )
        )
    return events


def load_st0_bets(db_path: Path) -> dict[int, dict[str, Any]]:
    with sqlite3.connect(db_path) as db:
        rows = db.execute(
            "SELECT game_id, ts_ms, line, price, result, final_total "
            "FROM bets ORDER BY ts_ms"
        ).fetchall()
    return {
        int(game_id): {
            "ts_ms": int(ts_ms),
            "line": float(line),
            "price": float(price),
            "result": result,
            "final_total": None if final_total is None else float(final_total),
        }
        for game_id, ts_ms, line, price, result, final_total in rows
    }


def _finished_b07(state: MatchState) -> bool:
    completed = state.completed_sets
    return (
        state.best_of == 7
        and max(state.sets_won) >= 3
        and len(completed) == sum(state.sets_won)
    )


def read_tape(
    tape_dir: Path, wanted_ids: set[int], history_ids: set[int] | None = None
) -> tuple[
    dict[int, list[Snapshot]],
    dict[int, int],
    dict[int, tuple[str, str]],
    int | None,
]:
    """Return snapshots, final times, player names, and earliest tape timestamp."""
    history_ids = history_ids or set()
    snapshots: dict[int, list[Snapshot]] = defaultdict(list)
    finish_ms: dict[int, int] = {}
    names: dict[int, tuple[str, str]] = {}
    tape_start_ms: int | None = None
    files = sorted(tape_dir.rglob("*.jsonl.zst"))
    if not files:
        raise FileNotFoundError(f"No hay archivos .jsonl.zst en {tape_dir}")

    for path in files:
        for record in _read_shard(path):
            ts_ms = int(record["t"])
            if tape_start_ms is None or ts_ms < tape_start_ms:
                tape_start_ms = ts_ms
            game_id = int(record.get("id", -1))
            is_target = game_id in wanted_ids
            if (
                not (is_target or game_id in history_ids)
                or record.get("k") not in ("item", "game")
            ):
                continue
            state = parse_item(record["d"], ts_ms)
            if is_target:
                names[game_id] = (state.home.strip(), state.away.strip())
            if _finished_b07(state):
                finish_ms.setdefault(game_id, ts_ms)
            if not is_target or record["k"] != "item":
                continue
            if state.completed_sets or state.points_played > 0:
                continue
            ladder = st3.ladder(state)
            if not ladder:
                continue
            line, over, under = min(ladder, key=lambda row: row[0])
            start_ts_ms = int(state.start_ts * 1000) if state.start_ts else None
            valid = (
                st3._league_ok(state)
                and state.best_of == 7
                and len(ladder) >= st0.RUNGS
                and (start_ts_ms is None or ts_ms < start_ts_ms)
            )
            snapshots[game_id].append(
                Snapshot(
                    ts_ms,
                    start_ts_ms,
                    state.league,
                    state.best_of,
                    state.home,
                    state.away,
                    float(line),
                    float(over),
                    float(under),
                    len(ladder),
                    valid,
                )
            )

    for rows in snapshots.values():
        rows.sort(key=lambda row: row.ts_ms)
    return snapshots, finish_ms, names, tape_start_ms


def load_rating_game_ids(st2_db: Path) -> set[int]:
    with sqlite3.connect(st2_db) as db:
        rows = db.execute("SELECT DISTINCT game_id FROM obs WHERE k=1").fetchall()
    return {int(row[0]) for row in rows}


def load_rating_history(
    st2_db: Path,
    market_db: Path,
    finish_ms: dict[int, int],
) -> list[tuple[str, str, float, float, int]]:
    """(player A, player B, residual, observation day, match completion ms)."""
    with sqlite3.connect(market_db) as market:
        finals = dict(
            market.execute(
                "SELECT game_id, MAX(final) FROM mkt "
                "WHERE final IS NOT NULL GROUP BY game_id"
            ).fetchall()
        )
    with sqlite3.connect(st2_db) as st2db:
        observations = st2db.execute(
            "SELECT game_id, ts_ms, data FROM obs WHERE k=1"
        ).fetchall()

    history = []
    for game_id, ts_ms, raw in observations:
        game_id = int(game_id)
        if game_id not in finals or game_id not in finish_ms:
            continue
        try:
            data = json.loads(raw)
            pair = str(data["players"]).split(" vs ", maxsplit=1)
            if len(pair) != 2:
                continue
            a, b = pair[0].strip(), pair[1].strip()
            residual = float(finals[game_id]) - float(data["centre"])
        except (ValueError, KeyError, TypeError, json.JSONDecodeError):
            continue
        history.append(
            (a, b, residual, int(ts_ms) / 86_400_000.0, finish_ms[game_id])
        )
    return history


class CausalRatings:
    """Recreate players.Ratings with only results known by each hourly refit."""

    def __init__(self, history: list[tuple[str, str, float, float, int]]) -> None:
        self.history = history
        self.cache: dict[int, players.Ratings] = {}

    def z(self, names: tuple[str, str], ts_ms: int) -> float | None:
        hour = ts_ms // 3_600_000
        rating = self.cache.get(hour)
        if rating is None:
            rating = players.Ratings()
            cutoff_days = ts_ms / 86_400_000.0
            rows = [
                (a, b, residual, observed_days)
                for a, b, residual, observed_days, completed_ms in self.history
                if completed_ms < ts_ms and observed_days < cutoff_days
            ]
            rating = fit_causal_rating(rows, cutoff_days)
            self.cache[hour] = rating
        if rating.n < players.MIN_MATCHES or not rating.theta:
            return 0.0
        return rating.z(f"{names[0]} vs {names[1]}")


def fit_causal_rating(
    rows: list[tuple[str, str, float, float]], now_days: float
) -> players.Ratings:
    """Fit the production ridge exactly, solving disconnected player groups separately."""
    rating = players.Ratings()
    rating.n = len(rows)
    if len(rows) < players.MIN_MATCHES:
        return rating

    parent: dict[str, str] = {}

    def find(player: str) -> str:
        parent.setdefault(player, player)
        root = player
        while parent[root] != root:
            root = parent[root]
        while parent[player] != player:
            next_player = parent[player]
            parent[player] = root
            player = next_player
        return root

    def union(a: str, b: str) -> None:
        root_a, root_b = find(a), find(b)
        if root_a != root_b:
            parent[root_b] = root_a

    for a, b, _, _ in rows:
        union(a, b)

    by_component: dict[str, list[int]] = defaultdict(list)
    for row_i, (a, _, _, _) in enumerate(rows):
        by_component[find(a)].append(row_i)

    y = np.array([row[2] for row in rows])
    age = np.maximum(now_days - np.array([row[3] for row in rows]), 0.0)
    weights = 0.5 ** (age / players.HALF_DAYS)
    centred_y = y - np.average(y, weights=weights)
    theta: dict[str, float] = {}

    for root, row_indices in by_component.items():
        component_names = sorted(
            {rows[i][0] for i in row_indices} | {rows[i][1] for i in row_indices}
        )
        index = {name: i for i, name in enumerate(component_names)}
        ia = np.array([index[rows[i][0]] for i in row_indices])
        ib = np.array([index[rows[i][1]] for i in row_indices])
        component_weights = weights[row_indices]
        component_y = centred_y[row_indices]
        gram = np.zeros((len(component_names), len(component_names)))
        np.add.at(gram, (ia, ia), component_weights)
        np.add.at(gram, (ib, ib), component_weights)
        np.add.at(gram, (ia, ib), component_weights)
        np.add.at(gram, (ib, ia), component_weights)
        gram[np.diag_indices_from(gram)] += players.LAM
        rhs = np.zeros(len(component_names))
        np.add.at(rhs, ia, component_weights * component_y)
        np.add.at(rhs, ib, component_weights * component_y)
        values = np.linalg.solve(gram, rhs)
        theta.update(
            (name, float(values[index[name]])) for name in component_names
        )

    fitted = np.array([theta[a] + theta[b] for a, b, _, _ in rows])
    rating.sd = float(np.std(fitted)) or 1.0
    rating.theta = theta
    return rating


def classify_miss(
    snapshots: list[Snapshot],
    target_line: float,
    start_ts_ms: int | None,
    z_by_ts: dict[int, float | None],
) -> tuple[str, str, float | None, float | None, float | None]:
    """Return bucket, detail, odds-at-virtual-signal, CLV and under-label.

    The virtual signal is the first usable pre-match snapshot containing the
    target line. CLV is virtual entry odds / closing odds - 1; positive values
    mean the closing price shortened in favor of Under.
    """
    before_start = [
        row for row in snapshots
        if start_ts_ms is not None and row.ts_ms < start_ts_ms
    ]
    valid = [row for row in before_start if row.valid_prematch]
    target_rows = [row for row in valid if math.isclose(row.line, target_line, abs_tol=0.01)]
    if not valid:
        after_start_exists = bool(
            start_ts_ms is not None
            and any(row.ts_ms >= start_ts_ms for row in snapshots)
        )
        return (
            ("B4_timing", "solo hay cotizaciones después del inicio", None, None, None)
            if after_start_exists
            else ("B3_sin_linea", "no hubo escalera B07 elegible antes del inicio", None, None, None)
        )
    if not target_rows:
        return "B3_sin_linea", "la línea objetivo no estuvo disponible antes del inicio", None, None, None

    virtual_signal = target_rows[0]
    closing = target_rows[-1]
    clv = virtual_signal.under / closing.under - 1.0
    signal_odds = virtual_signal.under
    under_label = None

    eligible = [row for row in valid if row.rung_count >= st0.RUNGS]
    if not eligible:
        return "B3_sin_linea", "nunca hubo tres peldaños utilizables", signal_odds, clv, under_label

    # A missing alert despite any qualifying snapshot is not a price/rating miss.
    qualifies = []
    unknown_rating_gate = []
    for row in eligible:
        z = z_by_ts.get(row.ts_ms)
        if row.under >= st0.MIN_PRICE:
            qualifies.append(row)
        elif row.under >= st0.MIN_PRICE_LOW_SCORERS:
            if z is None:
                unknown_rating_gate.append(row)
                continue
            if z <= st0.Z_LOW:
                qualifies.append(row)
    if qualifies:
        return "B5_otro", "había señal elegible pero falta el registro ST0", signal_odds, clv, under_label
    if unknown_rating_gate:
        return "B5_otro", "rating faltante para evaluar umbral de cuota baja", signal_odds, clv, under_label
    first = eligible[0]
    if first.under >= st0.MIN_PRICE_LOW_SCORERS:
        return "B2_rating_filtro", "precio 2.10–2.20, rating por encima de -0.4", signal_odds, clv, under_label
    return "B1_precio_bajo", "primera cuota Under por debajo del umbral mínimo aplicable", signal_odds, clv, under_label


def _metric(rows: list[dict[str, Any]]) -> dict[str, float | int | None]:
    paired = [row for row in rows if row["odds"] is not None and row["win"] is not None]
    if not paired:
        return {
            "n": len(rows),
            "n_priced": 0,
            "missed_winners": sum(row["win"] == 1 for row in rows),
            "odds_mean": None,
            "under_rate": None,
            "ev": None,
            "realized_roi": None,
            "clv_mean": None,
        }
    odds_mean = statistics.fmean(row["odds"] for row in paired)
    under_rate = statistics.fmean(row["win"] for row in paired)
    ev = under_rate * odds_mean - 1.0
    realized = statistics.fmean(
        row["odds"] - 1.0 if row["win"] else -1.0 for row in paired
    )
    clvs = [row["clv"] for row in rows if row["clv"] is not None]
    return {
        "n": len(rows),
        "n_priced": len(paired),
        "missed_winners": sum(row["win"] == 1 for row in rows),
        "odds_mean": odds_mean,
        "under_rate": under_rate,
        "ev": ev,
        "realized_roi": realized,
        "clv_mean": statistics.fmean(clvs) if clvs else None,
    }


def bootstrap_ev_ci(
    rows: list[dict[str, Any]],
    replicates: int = BOOTSTRAP_REPLICATES,
    seed: int = BOOTSTRAP_SEED,
) -> tuple[float | None, float | None]:
    """Percentile 95% CI, resampling whole Cuba betting days."""
    by_day: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        if row["odds"] is not None and row["win"] is not None:
            by_day[row["day"]].append(row)
    days = sorted(by_day)
    if len(days) < 2:
        return None, None
    rng = random.Random(seed)
    values = []
    for _ in range(replicates):
        sample = [rng.choice(days) for _ in days]
        picked = [row for day in sample for row in by_day[day]]
        if picked:
            rate = statistics.fmean(row["win"] for row in picked)
            price = statistics.fmean(row["odds"] for row in picked)
            values.append(rate * price - 1.0)
    if not values:
        return None, None
    values.sort()
    return values[int(0.025 * (len(values) - 1))], values[int(0.975 * (len(values) - 1))]


def analyze(
    calibra_db: Path,
    st0_db: Path,
    st2_db: Path,
    tape_dir: Path,
    replicates: int = BOOTSTRAP_REPLICATES,
) -> dict[str, Any]:
    events = load_market_events(calibra_db)
    if not events:
        raise ValueError("calibra.sqlite no contiene partidos k=0 liquidados")
    bets = load_st0_bets(st0_db)
    # Select complete 06:00 Cuba days with at least 300 recorded B07 events.
    counts: dict[str, int] = defaultdict(int)
    for event in events:
        counts[event.day] += 1
    snapshots, finish_ms, tape_names, tape_start_ms = read_tape(
        tape_dir,
        {event.game_id for event in events},
        load_rating_game_ids(st2_db),
    )
    if tape_start_ms is None:
        raise ValueError("La cinta no contiene registros con timestamp")
    # Require 15 full days of tape history before a complete evaluation day.
    min_analysis_day = first_full_day_after_warmup(tape_start_ms)
    complete_days = sorted(
        day
        for day, count in counts.items()
        if count > 300 and day >= min_analysis_day
    )
    if not complete_days:
        raise ValueError(
            "No hay días completos con al menos 15 días de cinta de calentamiento"
        )
    start_day, end_day = complete_days[0], complete_days[-1]
    events = [
        event
        for event in events
        if start_day <= event.day <= end_day and counts[event.day] > 300
    ]
    rating_history = load_rating_history(st2_db, calibra_db, finish_ms)
    ratings = CausalRatings(rating_history)

    buckets: dict[str, list[dict[str, Any]]] = {name: [] for name in BUCKETS}
    audit = {
        "universe_events": len(events),
        "universe_days": len(complete_days),
        "day_range_cuba": [start_day, end_day],
        "matched_tape": 0,
        "matched_st0": 0,
        "eligible_b07": 0,
        "target_winners": 0,
        "target_winners_selected": 0,
        "target_winners_missed": 0,
        "st0_replay_matched": 0,
        "st0_replay_total": 0,
        "rating_training_rows_with_completion_time": len(rating_history),
    }
    replay: dict[int, tuple[float, float, int]] = {}

    for event in events:
        rows = snapshots.get(event.game_id, [])
        if rows:
            audit["matched_tape"] += 1
        bet = bets.get(event.game_id)
        if bet:
            audit["matched_st0"] += 1
        if bet:
            target_line = bet["line"]
        else:
            target_line = event.ladder[0][0]
        start_ts_ms = next(
            (row.start_ts_ms for row in reversed(rows) if row.start_ts_ms is not None),
            None,
        )
        eligible_rows = [row for row in rows if row.valid_prematch]
        if not eligible_rows:
            win = int(event.final < target_line)
            if win:
                audit["target_winners"] += 1
                if bet:
                    audit["target_winners_selected"] += 1
                else:
                    audit["target_winners_missed"] += 1
            if not bet:
                excluded = next(
                    (
                        row for row in rows
                        if not row.league.lower().startswith("masters")
                        or "china" in row.league.lower()
                        or "super league" in row.league.lower()
                        or row.best_of != 7
                    ),
                    None,
                )
                if excluded:
                    bucket, detail = (
                        "B5_otro",
                        "partido excluido por liga/formato de ST0",
                    )
                else:
                    bucket, detail, _, _, _ = classify_miss(
                        rows, target_line, start_ts_ms, {}
                    )
                buckets[bucket].append(
                    {
                        "game_id": event.game_id,
                        "day": event.day,
                        "win": win,
                        "odds": None,
                        "clv": None,
                        "detail": detail,
                    }
                )
            continue
        audit["eligible_b07"] += 1
        # A selected event is evaluated at the actual ST0 line; otherwise use
        # the first usable pre-match lowest rung as the counterfactual target.
        if not bet:
            target_line = eligible_rows[0].line
        win = int(event.final < target_line)
        if win:
            audit["target_winners"] += 1
            if bet:
                audit["target_winners_selected"] += 1
            else:
                audit["target_winners_missed"] += 1

        # Reproduce the first ST0 opportunity from each event's point-in-time
        # player rating. The tape's observed finish time gates every training row.
        names = tape_names.get(event.game_id)
        if names:
            for row in eligible_rows:
                z = ratings.z(names, row.ts_ms)
                # The pure rule is evaluated by the same condition as st0.evaluate.
                if row.under >= st0.MIN_PRICE or (
                    row.under >= st0.MIN_PRICE_LOW_SCORERS
                    and z is not None
                    and z <= st0.Z_LOW
                ):
                    replay.setdefault(event.game_id, (row.line, row.under, row.ts_ms))
                    break

        if bet:
            continue

        # Include every nonselected event in the bucket EV. Winners are counted
        # separately in missed_winners, avoiding the 100%-hit-rate conditioning trap.
        z_by_ts = {}
        if names:
            z_by_ts = {row.ts_ms: ratings.z(names, row.ts_ms) for row in eligible_rows}
        bucket, detail, odds, clv, _ = classify_miss(
            rows, target_line, start_ts_ms, z_by_ts
        )
        buckets[bucket].append(
            {
                "game_id": event.game_id,
                "day": event.day,
                "win": win,
                "odds": odds,
                "clv": clv,
                "detail": detail,
            }
        )

    # Replay concordance is measured only against recorded bets; qualifying
    # misses have already been assigned B5 by classify_miss.
    for event in events:
        bet = bets.get(event.game_id)
        if bet is None or event.game_id not in replay:
            continue
        audit["st0_replay_total"] += 1
        line, price, _ = replay[event.game_id]
        if (
            math.isclose(line, bet["line"], abs_tol=0.01)
            and abs(price - bet["price"]) <= 0.03
        ):
            audit["st0_replay_matched"] += 1

    results: dict[str, Any] = {}
    for name in BUCKETS:
        rows = buckets[name]
        metrics = _metric(rows)
        ci_low, ci_high = bootstrap_ev_ci(
            rows, replicates=replicates, seed=BOOTSTRAP_SEED
        )
        metrics.update({"ci_low": ci_low, "ci_high": ci_high})
        details = defaultdict(int)
        for row in rows:
            details[row["detail"]] += 1
        metrics["detail_counts"] = dict(sorted(details.items()))
        if name == "B5_otro":
            metrics["cases"] = [
                {"game_id": row["game_id"], "day": row["day"], "detail": row["detail"]}
                for row in rows
            ]
        results[name] = metrics

    opportunity = [
        name
        for name, result in results.items()
        if result["ev"] is not None
        and result["ci_low"] is not None
        and result["ci_low"] > 0
    ]
    if opportunity:
        verdict = "PASS_OPPORTUNITY"
        stop_reason = None
    elif (
        any(
            result["n"] > 0 and result["ev"] is not None
            for result in results.values()
        )
        and all(
            result["ev"] is not None
            and result["ci_high"] is not None
            and result["ci_high"] <= 0
            for result in results.values()
            if result["n"] > 0
        )
    ):
        verdict = "STOP_NO_POSITIVE_BUCKET"
        stop_reason = "Ningún bucket con datos tiene EV positivo con IC95%."
    else:
        verdict = "BLOCKED_INCONCLUSIVE"
        stop_reason = (
            "La fase 1 no puede decidir: falta precisión de muestra o hay buckets "
            "sin cotización/CLV reconstruible. No se autoriza modelar aún."
        )

    return {
        "phase": 1,
        "verdict": verdict,
        "stop_reason": stop_reason,
        "definition": {
            "event": "un partido B07 único",
            "target": "Under de la línea mínima de la escalera prepartido",
            "daily_cluster": "Cuba 06:00 a 06:00",
            "miss_population": "todos los partidos no seleccionados por ST0; incluye W y L",
            "ev_formula": "under_rate * odds_mean - 1",
            "clv_formula": "odds_under(signal) / odds_under(close) - 1, same line",
            "clv_positive": "cuota de cierre más baja que la cotización virtual de entrada",
        },
        "audit": audit,
        "buckets": results,
        "positive_buckets": opportunity,
        "limitations": [
            "B3 solo puede incluirse si el partido sí tiene una línea objetivo en calibra.sqlite; partidos sin ladder y sin etiqueta de línea no son clasificables como ganadores.",
            "CLV de misses es contrafactual: primera cotización prepartido disponible frente a la última prepartido, no una apuesta real aceptada.",
            "La clasificación exacta del rating requiere que la cinta muestre el final de cada partido usado para rating; filas sin timestamp de final quedan fuera del rating para evitar mirar el futuro.",
            "B07 se exige explícitamente; partidos sin metadato best_of se excluyen y quedan documentados en B5.",
        ],
    }


def render_markdown(report: dict[str, Any]) -> str:
    audit = report["audit"]
    lines = [
        "# Fase 1 — Causas de misses ST0",
        "",
        f"**Veredicto: {report['verdict']}**",
        "",
        report["stop_reason"] or "Hay al menos un bucket con EV positivo e IC95% por encima de cero.",
        "",
        f"Ventana Cuba: {audit['day_range_cuba'][0]} a {audit['day_range_cuba'][1]} "
        f"({audit['universe_days']} días completos). Universo observado: "
        f"{audit['universe_events']:,} partidos; cinta emparejada: "
        f"{audit['matched_tape']:,}; ST0 emparejadas: {audit['matched_st0']:,}.",
        "",
        f"Ganadoras de la línea objetivo: {audit['target_winners']:,}; "
        f"capturadas por ST0: {audit['target_winners_selected']:,}; "
        f"omitidas: {audit['target_winners_missed']:,}.",
        "",
        "El EV se calcula sobre **todas** las omitidas de cada causa (ganadoras y perdedoras). "
        "Calcularlo solo en las ganadoras daría 100% de acierto por construcción.",
        "",
        "| Bucket | N omitidas | Ganadoras omitidas | Cuota media | Under real | EV | IC95% EV (bootstrap por día) | CLV medio |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for name in BUCKETS:
        row = report["buckets"][name]
        if row["n"] == 0:
            lines.append(f"| {name} | 0 | 0 | — | — | — | — | — |")
            continue
        fmt = lambda value, scale=1: "—" if value is None else f"{value * scale:+.3f}"
        pct = lambda value: "—" if value is None else f"{value * 100:+.3f}%"
        lines.append(
            f"| {name} | {row['n']} ({row['n_priced']} con precio) | {row['missed_winners']} | "
            f"{fmt(row['odds_mean'], 1)} | {pct(row['under_rate'])} | "
            f"{pct(row['ev'])} | [{pct(row['ci_low'])}, {pct(row['ci_high'])}] | "
            f"{fmt(row['clv_mean'], 100)} pp |"
        )
    lines += [
        "",
        "## Diagnóstico",
        "",
        f"Replay ST0: {audit['st0_replay_matched']}/{audit['st0_replay_total']} señales "
        "reconstruidas coincidieron con el ledger por línea y cuota (tolerancia $0.03). "
        "Las diferencias entre el replay y el ledger se reportan como diagnóstico; no se reclasifican silenciosamente.",
        "",
        "El CLV de los misses es contrafactual, no precio ejecutado: primera cotización "
        "prepartido disponible frente a la última del mismo peldaño.",
        "",
        "## Veredicto sobre el rediseño",
        "",
        (
            f"Buckets con evidencia de oportunidad (EV > 0 y límite inferior IC95% > 0): "
            f"{', '.join(report['positive_buckets']) or 'ninguno'}."
        ),
        (
            "Continuar a Fase 2 solo para esos buckets."
            if report["verdict"] == "PASS_OPPORTUNITY"
            else "No iniciar Fase 2: el criterio preregistrado no se ha cumplido."
        ),
        "",
        "## Clasificaciones B5",
        "",
    ]
    b5 = report["buckets"]["B5_otro"]["detail_counts"]
    if b5:
        lines.extend(f"- {reason}: {count}" for reason, count in b5.items())
    else:
        lines.append("- Sin casos.")
    lines += ["", "## Siguiente comando ejecutable", "", "```bash"]
    if report["verdict"] == "PASS_OPPORTUNITY":
        lines.append("PYTHONPATH=src python lab/phase2_model.py --help")
    else:
        lines.append("PYTHONPATH=src python -m pytest -q")
    lines += ["```", ""]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--calibra-db", type=Path, required=True)
    parser.add_argument("--st0-db", type=Path, required=True)
    parser.add_argument("--st2-db", type=Path, required=True)
    parser.add_argument("--tape-dir", type=Path, required=True)
    parser.add_argument("--json", type=Path, default=Path("lab/phase1_misses_st0.json"))
    parser.add_argument("--markdown", type=Path, default=Path("lab/phase1_misses_st0.md"))
    parser.add_argument("--bootstrap", type=int, default=BOOTSTRAP_REPLICATES)
    args = parser.parse_args(argv)
    for path in (args.calibra_db, args.st0_db, args.st2_db):
        if not path.is_file():
            parser.error(f"No existe la base de datos: {path}")
    if not args.tape_dir.is_dir():
        parser.error(f"No existe el directorio de cinta: {args.tape_dir}")

    report = analyze(
        args.calibra_db,
        args.st0_db,
        args.st2_db,
        args.tape_dir,
        replicates=args.bootstrap,
    )
    args.json.parent.mkdir(parents=True, exist_ok=True)
    args.markdown.parent.mkdir(parents=True, exist_ok=True)
    args.json.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    args.markdown.write_text(render_markdown(report), encoding="utf-8")
    print(render_markdown(report))
    return 0 if report["verdict"] == "PASS_OPPORTUNITY" else 2


if __name__ == "__main__":
    raise SystemExit(main())

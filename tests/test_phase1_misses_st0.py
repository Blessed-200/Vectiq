from datetime import datetime, timezone

from lab.phase1_misses_st0 import (
    Snapshot,
    _metric,
    bootstrap_ev_ci,
    classify_miss,
    fit_causal_rating,
    first_full_day_after_warmup,
)
from vectiq.signals.players import Ratings
import pytest


def snapshot(ts, line=105.5, under=2.15, over=1.65, *, start=10_000_000, rungs=3, valid=True):
    return Snapshot(
        ts_ms=ts,
        start_ts_ms=start,
        league="Masters. Rusia",
        best_of=7,
        home="Player A",
        away="Player B",
        line=line,
        over=over,
        under=under,
        rung_count=rungs,
        valid_prematch=valid,
    )


def test_price_bucket_uses_all_missed_events_and_realized_under_rate():
    rows = [snapshot(1_000, under=2.08), snapshot(2_000, under=2.08)]
    bucket, _, odds, clv, _ = classify_miss(
        rows, 105.5, 10_000_000, {1_000: 0.0, 2_000: 0.0}
    )

    assert bucket == "B1_precio_bajo"
    assert odds == 2.08
    assert clv == 0.0
    metrics = _metric(
        [
            {"day": "2026-01-01", "win": 1, "odds": 2.15, "clv": 0.0},
            {"day": "2026-01-01", "win": 0, "odds": 2.08, "clv": 0.0},
        ]
    )
    assert metrics["under_rate"] == 0.5
    assert metrics["ev"] == pytest.approx(0.0575)


def test_rating_bucket_requires_price_exception_and_nonqualifying_rating():
    bucket, *_ = classify_miss(
        [snapshot(1_000, under=2.15)],
        105.5,
        10_000_000,
        {1_000: -0.2},
    )

    assert bucket == "B2_rating_filtro"


def test_bucket_uses_first_nonqualifying_opportunity_when_prices_move():
    bucket, *_ = classify_miss(
        [snapshot(1_000, under=2.08), snapshot(2_000, under=2.15)],
        105.5,
        10_000_000,
        {1_000: 0.0, 2_000: 0.0},
    )

    assert bucket == "B1_precio_bajo"


def test_unpriced_bucket_keeps_winners_without_inventing_ev():
    metrics = _metric(
        [
            {"day": "d1", "win": 1, "odds": None, "clv": None},
            {"day": "d2", "win": 0, "odds": None, "clv": None},
        ]
    )

    assert metrics["n"] == 2
    assert metrics["n_priced"] == 0
    assert metrics["missed_winners"] == 1
    assert metrics["ev"] is None


def test_qualifying_missing_record_is_other_not_price_or_rating():
    bucket, detail, *_ = classify_miss(
        [snapshot(1_000, under=2.21)],
        105.5,
        10_000_000,
        {1_000: 0.0},
    )

    assert bucket == "B5_otro"
    assert "falta el registro" in detail


def test_missing_line_and_late_only_quote_have_separate_buckets():
    no_line = snapshot(1_000, rungs=2, valid=False)
    assert classify_miss([no_line], 105.5, 10_000_000, {})[0] == "B3_sin_linea"

    late = snapshot(10_000_001, valid=False)
    assert classify_miss([late], 105.5, 10_000_000, {})[0] == "B4_timing"


def test_bootstrap_resamples_days_deterministically():
    rows = [
        {"day": "d1", "win": 1, "odds": 2.2, "clv": 0.01},
        {"day": "d1", "win": 0, "odds": 2.1, "clv": 0.00},
        {"day": "d2", "win": 1, "odds": 2.3, "clv": 0.02},
        {"day": "d2", "win": 1, "odds": 2.0, "clv": 0.00},
    ]

    assert bootstrap_ev_ci(rows, replicates=100, seed=7) == bootstrap_ev_ci(
        rows, replicates=100, seed=7
    )


def test_rating_warmup_starts_on_first_complete_cuba_day_after_15_days():
    tape_start = int(
        datetime(2026, 11, 8, 0, tzinfo=timezone.utc).timestamp() * 1000
    )

    assert first_full_day_after_warmup(tape_start) == "2026-11-23"


def test_component_rating_fit_matches_production_ridge():
    rows = []
    for i in range(500):
        prefix = "A" if i < 250 else "B"
        local_i = i % 250
        rows.append(
            (
                f"{prefix}{local_i % 20}",
                f"{prefix}{(local_i * 7 + 3) % 20}",
                float((i % 13) - 6),
                float(i % 30),
            )
        )

    expected = Ratings()
    expected.fit(rows, now_days=40.0)
    actual = fit_causal_rating(rows, now_days=40.0)

    assert actual.n == expected.n
    assert actual.sd == pytest.approx(expected.sd, rel=1e-10)
    assert actual.theta == pytest.approx(expected.theta, rel=1e-9, abs=1e-9)

"""tools/research/pattern_scan.py: ladder centre and the near-centre Under outcome."""
import importlib.util
import json
from pathlib import Path

_spec = importlib.util.spec_from_file_location("pattern_scan", Path(__file__).parents[1] / "tools" / "research" / "pattern_scan.py")
ps = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(ps)


def test_centre_is_where_the_no_vig_under_probability_is_one_half():
    # the Under gets cheaper as the line rises; prices are symmetric around 110, so P(under) = 0.5 exactly there
    ladder = json.dumps([[108.0, 1.7, 2.2], [110.0, 1.95, 1.95], [112.0, 2.2, 1.7]])
    assert abs(ps.centre_of(ladder) - 110.0) < 1e-6


def test_centre_of_a_broken_ladder_is_nan():
    assert ps.centre_of("not json") != ps.centre_of("not json")      # NaN
    assert ps.centre_of(json.dumps([[110.0, 1.9, 1.9]])) != ps.centre_of(json.dumps([[110.0, 1.9, 1.9]]))

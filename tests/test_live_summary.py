"""The live record summary written for the portfolio site (no database needed)."""
import json
import sys
import types
from datetime import datetime, timezone

import pandas as pd

# src.db connects on import; these tests only need the pure functions, so a stand-in is used
# while importing. Afterwards every module this replaced or loaded is put back, so later
# tests in the same run (the database tests) still get the real src.db.
_names = ("src.db", "src.evaluate", "src.live_score")
_before = {n: sys.modules.get(n) for n in _names}
if _before["src.db"] is None:
    sys.modules["src.db"] = types.SimpleNamespace(read_sql=None)
from src.live_score import summary, write_summary  # noqa: E402
for _n, _m in _before.items():
    if _m is None:
        sys.modules.pop(_n, None)
    else:
        sys.modules[_n] = _m

NOW = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)


def record():
    matches = pd.DataFrame({"match_date": ["2026-11-21", "2026-11-25", "2026-11-22"]})
    scores = pd.DataFrame({
        "model": ["market closing", "market pre-match", "average"],
        "log_loss": [1.03891, 1.03912, 1.06957],
        "brier": [0.6, 0.6, 0.62],
    })
    return {"matches": matches, "scores": scores, "unscored": 2, "superseded": 0}


def test_summary_has_the_app_numbers():
    s = summary(record(), now=NOW)
    assert s == {
        "updated_utc": "2026-11-29T12:00:00Z",
        "matches_scored": 3,
        "first_match": "2026-11-21",
        "last_match": "2026-11-25",
        "log_loss": {"model": 1.0696, "market_prematch": 1.0391, "market_closing": 1.0389},
        "unscored": 2,
    }


def test_summary_before_anything_is_scored():
    assert summary(None, now=NOW) == {"updated_utc": "2026-11-29T12:00:00Z", "matches_scored": 0}


def test_written_only_when_numbers_change(tmp_path):
    path = tmp_path / "results" / "live_record.json"
    assert write_summary(record(), path) is True
    first = path.read_text(encoding="utf-8")
    assert json.loads(first)["matches_scored"] == 3
    assert write_summary(record(), path) is False          # same numbers: file untouched
    assert path.read_text(encoding="utf-8") == first
    changed = record()
    changed["unscored"] = 0
    assert write_summary(changed, path) is True
    assert json.loads(path.read_text(encoding="utf-8"))["unscored"] == 0

"""Tests for src/season_backtest.py: the backtest stops before the live record, keeps only
the main model, and refuses to write when it does not reproduce the final test. No database needed."""
import math

import pandas as pd

from src.season_backtest import backtest_rows, matches_final_test

INFO = pd.DataFrame({
    "match_id": [1, 2, 3],
    "match_date": pd.to_datetime(["2026-08-15", "2026-11-08", "2026-11-21"]).date,
    "league": ["E0", "E1", "E0"],
    "home_team": ["Arsenal", "Leeds", "Chelsea"],
    "away_team": ["Fulham", "Hull", "Everton"],
    "home_goals": [2, 0, 1], "away_goals": [0, 1, 1], "result": ["H", "A", "D"],
    "avg_home": [1.5, 2.1, 1.9], "avg_draw": [4.2, 3.4, 3.5], "avg_away": [6.0, 3.4, 4.1],
    "close_home": [1.45, 2.2, 1.8], "close_draw": [4.4, 3.3, 3.6], "close_away": [6.5, 3.3, 4.4],
})


def preds(model, probs):
    """walk_forward-style rows: columns prob_away, prob_draw, prob_home."""
    return pd.DataFrame([{"match_id": i, "model": model, "prob_away": a, "prob_draw": d, "prob_home": h}
                         for i, (h, d, a) in zip([1, 2, 3], probs)])


PREDS = pd.concat([
    preds("average", [(0.6, 0.25, 0.15), (0.3, 0.3, 0.4), (0.45, 0.3, 0.25)]),
    preds("baseline", [(0.45, 0.26, 0.29)] * 3),
])


def test_stops_before_the_live_record():
    rows = backtest_rows(PREDS, INFO, "2026-11-21")
    assert len(rows) == 2 and str(rows["match_date"].max()) == "2026-11-08"


def test_keeps_only_the_main_model():
    rows = backtest_rows(PREDS, INFO, "2026-11-21")
    assert rows.loc[0, "prob_home"] == 0.6   # the average, not the baseline's 0.45


def test_pick_is_the_most_likely_outcome():
    rows = backtest_rows(PREDS, INFO, "2026-11-21")
    assert rows["pick"].tolist() == ["H", "A"]


def test_reproduces_the_final_test():
    rows = backtest_rows(PREDS, INFO, "2026-11-21")
    official = round(-(math.log(0.6) + math.log(0.4)) / 2, 4)
    metrics = {"run_date": "2026-11-08", "log_loss_by_season": {"2627": {"average": official}}}
    assert matches_final_test(rows, metrics)[2]


def test_refuses_a_different_result():
    rows = backtest_rows(PREDS, INFO, "2026-11-21")
    metrics = {"run_date": "2026-11-08", "log_loss_by_season": {"2627": {"average": 1.0594}}}
    assert not matches_final_test(rows, metrics)[2]


def test_only_matches_up_to_the_final_tests_run_date_are_compared():
    # Matches after the final test ran were never in it, so they must not move the check
    rows = backtest_rows(PREDS, INFO, "2026-12-31")
    official = round(-(math.log(0.6) + math.log(0.4)) / 2, 4)
    metrics = {"run_date": "2026-11-08", "log_loss_by_season": {"2627": {"average": official}}}
    assert len(rows) == 3 and matches_final_test(rows, metrics)[2]

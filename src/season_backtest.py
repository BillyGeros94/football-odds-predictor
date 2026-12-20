"""The 2026/27 matches played before the live record began, predicted the way the final test did.

The live record starts with the first match predicted live (21 November 2026). The
matches before it were already predicted once, in the final test: by models trained only
on earlier seasons, so they never saw a 2026/27 result. This rebuilds those same
predictions, one row per match, and saves them next to the results and the market's
odds, so the site can show the whole season.

The two parts stay separate. Live predictions are committed to git before kick-off; these
are a backtest, rebuilt afterwards, and are never added into the live record's numbers.

Before writing anything, the script checks that it reproduces the final test's official
2026/27 log loss (results/metrics.json). If it does not, it stops and writes nothing.
It does not change metrics.json.

Run (needs the database):
    python -m src.season_backtest
"""
import json
from pathlib import Path

import pandas as pd
from sklearn.metrics import log_loss

from src.backtest import PROB_COLS, walk_forward
from src.db import read_sql
from src.features import load_features

SEASON = "2627"
OUT = Path(f"results/backtest_{SEASON}.csv")
METRICS = Path("results/metrics.json")
TOLERANCE = 0.0005   # rounding in metrics.json is 4 decimals

ODDS_COLS = ["avg_home", "avg_draw", "avg_away", "close_home", "close_draw", "close_away"]
COLUMNS = ["match_date", "league", "home_team", "away_team", "home_goals", "away_goals", "result",
           "prob_home", "prob_draw", "prob_away", "pick"] + ODDS_COLS


def backtest_rows(preds, info, live_start):
    """One row per match played before `live_start`, with the main model's probabilities and its pick.

    preds: walk_forward output (every model); only the main model, "average", is kept.
    info: one row per match with its date, teams, score, result and odds.
    """
    main = preds[preds["model"] == "average"][["match_id"] + PROB_COLS]
    rows = info.merge(main, on="match_id", how="inner")
    rows = rows[pd.to_datetime(rows["match_date"]) < pd.Timestamp(live_start)].copy()
    probs = rows[["prob_home", "prob_draw", "prob_away"]].astype(float)
    rows["pick"] = probs.to_numpy().argmax(axis=1)
    rows["pick"] = rows["pick"].map({0: "H", 1: "D", 2: "A"})
    rows[PROB_COLS] = rows[PROB_COLS].astype(float).round(4)
    return rows.sort_values(["match_date", "league", "home_team"])[COLUMNS].reset_index(drop=True)


def model_log_loss(rows):
    """The main model's log loss on these rows (columns in the order A, D, H, as everywhere else)."""
    return log_loss(rows["result"], rows[["prob_away", "prob_draw", "prob_home"]].to_numpy(), labels=["A", "D", "H"])


def matches_final_test(rows, metrics, season=SEASON):
    """Compare with the final test on the matches it scored (those played up to its run date).

    Returns (ours, official, same) where same means within TOLERANCE.
    """
    official = metrics["log_loss_by_season"][season]["average"]
    scored = rows[pd.to_datetime(rows["match_date"]) <= pd.Timestamp(metrics["run_date"])]
    ours = round(model_log_loss(scored), 4)
    return ours, official, abs(ours - official) <= TOLERANCE


def load_info():
    """Every finished match of the season, with team names, the score and both sets of odds."""
    return read_sql(f"""
        SELECT m.match_id, m.match_date, m.league, h.name AS home_team, a.name AS away_team,
               m.home_goals, m.away_goals, m.result,
               {", ".join("o." + c for c in ODDS_COLS)}
        FROM matches m
        JOIN teams h ON h.team_id = m.home_team_id
        JOIN teams a ON a.team_id = m.away_team_id
        LEFT JOIN odds o ON o.match_id = m.match_id
        WHERE m.season = '{SEASON}'
    """)


def main():
    # Everything from this date on belongs to the live record, so the backtest stops the day before
    live_start = read_sql("SELECT MIN(match_date) AS first FROM live_record")["first"][0]
    if live_start is None:
        raise SystemExit("No live match scored yet, so there is no start date to stop the backtest at.")

    rows = backtest_rows(walk_forward(load_features(), [SEASON]), load_info(), live_start)

    ours, official, same = matches_final_test(rows, json.loads(METRICS.read_text()))
    print(f"Final test check, {SEASON} up to its run date: {ours:.4f} here, {official:.4f} official")
    if not same:
        raise SystemExit("These predictions do not reproduce the final test, so nothing was written. "
                         "A source correction or a code change since the final test would explain it.")

    OUT.parent.mkdir(exist_ok=True)
    rows.to_csv(OUT, index=False, lineterminator="\n")
    right = (rows["pick"] == rows["result"]).mean()
    print(f"Wrote {OUT}: {len(rows)} matches from {rows['match_date'].min()} to {rows['match_date'].max()}, "
          f"before the live record's first match on {live_start}. Picks right: {right:.1%}. "
          f"Log loss: {model_log_loss(rows):.4f}.")


if __name__ == "__main__":
    main()

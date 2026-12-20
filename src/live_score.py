"""Score the live predictions against the actual results and the market.

Only predictions whose match has been played appear in the live_record view.

Run:
    python -m src.live_score
"""
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from src.db import read_sql
from src.evaluate import remove_margin, score

SUMMARY_PATH = Path("results/live_record.json")


PROB_COLS = ["prob_away", "prob_draw", "prob_home"]


def market_rows(live, prefix, name):
    """Turn one set of odds in live_record (prefix "avg" or "close") into rows that score() understands."""
    odds = live[[f"{prefix}_away", f"{prefix}_draw", f"{prefix}_home"]].astype(float)
    rows = live[["match_id", "result"]].copy()
    rows["model"] = name
    rows[PROB_COLS] = remove_margin(odds).values
    return rows


ODDS_COLS = ["avg_away", "avg_draw", "avg_home", "close_away", "close_draw", "close_home"]


def live_scores():
    """Return the live record, or None if no predicted match has been played yet.

    The dict holds the scored matches, the scores of the model and both markets on
    those matches, and how many predictions are left out of them and why: no result yet
    (unscored), not played on its date (postponed), no bookmakers' odds to compare with
    (no_odds), or replaced by a later prediction for the new date (superseded).
    """
    live = read_sql("SELECT * FROM live_record")
    if live.empty:
        return None

    # Count replaced predictions before keeping only the one that counts per match
    superseded = (live["prediction_rank"] > 1).sum()
    live = live[live["prediction_rank"] == 1].copy()
    live[PROB_COLS + ODDS_COLS] = live[PROB_COLS + ODDS_COLS].astype(float)

    # Score everyone on the same matches: those with both pre-match and closing odds
    with_odds = live.dropna(subset=["avg_home", "close_home"])

    preds = with_odds[["match_id", "model", "result"] + PROB_COLS]
    prematch = market_rows(with_odds, "avg", "market pre-match")
    closing = market_rows(with_odds, "close", "market closing")
    scores = score(pd.concat([preds, prematch, closing])).round(4)

    unscored, postponed = waiting(read_sql("""
        SELECT p.prediction_id, p.created_at, p.match_date, p.home_team_id, p.away_team_id, p.model,
               to_char(p.match_date - INTERVAL '6 months', 'YY') ||
               to_char(p.match_date + INTERVAL '6 months', 'YY') AS season,
               (SELECT MAX(m.match_date) FROM matches m WHERE m.league =
                   (SELECT l.league FROM matches l WHERE p.home_team_id IN (l.home_team_id, l.away_team_id)
                    ORDER BY l.match_date DESC LIMIT 1)) AS results_to
        FROM predictions p
        WHERE p.prediction_id NOT IN (SELECT prediction_id FROM live_record)
    """))

    return {"matches": with_odds, "scores": scores, "unscored": unscored, "postponed": postponed,
            "no_odds": len(live) - len(with_odds), "superseded": int(superseded)}


def waiting(left, today=None):
    """Split past predictions without a result into (played, result not in yet; postponed).

    left: predictions with no result, with results_to, the date of their league's latest result.
    A match with later results already in from its own league was not played on its date. One
    predicted again for a new date counts once, by that latest prediction.
    """
    if left.empty:
        return 0, 0
    today = pd.Timestamp(today or datetime.now(timezone.utc).date())
    last = (left.sort_values("created_at")
                .drop_duplicates(["season", "home_team_id", "away_team_id", "model"], keep="last"))
    day = pd.to_datetime(last["match_date"])
    past = day < today
    moved = past & (pd.to_datetime(last["results_to"]) > day)
    return int((past & ~moved).sum()), int(moved.sum())


def summary(record, now=None):
    """The headline numbers of the live record as a small dict, the same ones the site shows.

    The portfolio site reads them from results/live_record.json; None means nothing scored yet.
    """
    now = now or datetime.now(timezone.utc)
    out = {"updated_utc": now.strftime("%Y-%m-%dT%H:%M:%SZ"), "matches_scored": 0}
    if record is None:
        return out
    scores = record["scores"].set_index("model")["log_loss"]
    dates = pd.to_datetime(record["matches"]["match_date"])
    out.update({
        "matches_scored": int(len(record["matches"])),
        "first_match": dates.min().strftime("%Y-%m-%d"),
        "last_match": dates.max().strftime("%Y-%m-%d"),
        "log_loss": {
            "model": round(float(scores["average"]), 4),
            "market_prematch": round(float(scores["market pre-match"]), 4),
            "market_closing": round(float(scores["market closing"]), 4),
        },
        "unscored": int(record["unscored"]),
    })
    return out


def write_summary(record, path=SUMMARY_PATH):
    """Save summary(record) as JSON, but only if the numbers changed (so no empty commits)."""
    new = summary(record)
    if path.exists():
        old = json.loads(path.read_text(encoding="utf-8"))
        if {k: v for k, v in old.items() if k != "updated_utc"} == {k: v for k, v in new.items() if k != "updated_utc"}:
            return False
    path.parent.mkdir(exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(new, f, indent=2)
        f.write("\n")
    return True


if __name__ == "__main__":
    record = live_scores()
    changed = write_summary(record)
    print(f"{SUMMARY_PATH}: {'updated' if changed else 'unchanged'}")
    if record is None:
        print("No scored predictions yet")
        raise SystemExit(0)

    print(f"Scored {len(record['matches'])} predictions")
    print(record["scores"].to_string(index=False))
    print(f"Past predictions with no result yet: {record['unscored']}")
    print(f"Postponed, waiting for a new date: {record['postponed']}")
    print(f"Played but without bookmakers' odds, so not scored: {record['no_odds']}")
    print(f"Earlier predictions replaced by a later one: {record['superseded']}")

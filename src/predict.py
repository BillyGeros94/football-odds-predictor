"""Predict upcoming fixtures, save the predictions and export them for the public record.

Steps:
1. Read data/fixtures/fixtures.csv and keep Premier League and Championship games
2. Look up each team's current form in the team_current view
3. Train logistic and boosting on every finished match and average their probabilities
4. Save predictions for every match that has not kicked off yet, stamped with the
   time (never overwritten)
5. Export this run's new predictions to predictions/, which the workflow commits
6. Refresh each match's kick-off time and bookmakers' average odds in fixture_info,
   for the site to show (never a model input; the predictions themselves are untouched)

Run any time before the matches:
    python -m src.predict
"""
from datetime import date, timezone
from pathlib import Path

import pandas as pd

from src.db import get_connection, read_sql
from src.features import FEATURES, load_features
from src.models import make_models


def load_fixtures(path):
    """Read the fixtures file and keep only E0 and E1 matches."""
    # utf-8-sig removes the invisible BOM character at the start of this file
    df = pd.read_csv(path, encoding="utf-8-sig")
    df = df[df["Div"].isin(["E0", "E1"])].copy()
    df["Date"] = pd.to_datetime(df["Date"], dayfirst=True, format="mixed").dt.date
    # The bookmakers' average odds are kept for the site only, when the file has them
    odds = [c for c in ("AvgH", "AvgD", "AvgA") if c in df]
    return df[["Div", "Date", "Time", "HomeTeam", "AwayTeam", *odds]]


UK = "Europe/London"          # football-data gives kick-off times in UK time (GMT or BST)


def kickoff_utc(df):
    """Each match's kick-off in UTC, or NaT if the time is missing or unclear.

    UK clocks change twice a year, so 15:00 is 15:00 UTC in winter but 14:00 UTC in
    summer. At the autumn change one hour happens twice; those times give NaT, and
    such a match falls back to the safe date-only rule in can_still_predict.
    """
    if "Time" not in df:
        return pd.Series(pd.NaT, index=df.index, dtype="datetime64[ns, UTC]")
    local = pd.to_datetime(df["Date"].astype(str) + " " + df["Time"].astype(str),
                           format="%Y-%m-%d %H:%M", errors="coerce")
    return (local.dt.tz_localize(UK, ambiguous="NaT", nonexistent="NaT")
                 .dt.tz_convert("UTC"))


def can_still_predict(df, now=None):
    """True for matches that have not kicked off yet, even if kick-off is minutes away.

    The model only uses finished matches, so predicting late gives it nothing extra;
    created_at, set by the database before this check passes, proves the prediction
    came first. Without a usable kick-off time, only matches on a later day count,
    the strict rule used before kick-off times were read.
    """
    now = now or pd.Timestamp.now(tz="UTC")
    kickoff = kickoff_utc(df)
    timed = kickoff.notna() & (kickoff > now)
    untimed = kickoff.isna() & (pd.to_datetime(df["Date"]).dt.date > now.date())
    return timed | untimed


def build_features(fixtures):
    """Attach each team's current Elo and last-5 averages, with the same names the models use."""
    team_ids = dict(read_sql("SELECT name, team_id FROM teams").values.tolist())
    current = read_sql("SELECT * FROM team_current")

    fixtures["home_team_id"] = fixtures["HomeTeam"].map(team_ids)
    fixtures["away_team_id"] = fixtures["AwayTeam"].map(team_ids)

    # A team name the database has never seen (for example a newly promoted club
    # before its first match is loaded) would silently drop the fixture, so say so
    unknown = set(fixtures.loc[fixtures["home_team_id"].isna(), "HomeTeam"]) | \
              set(fixtures.loc[fixtures["away_team_id"].isna(), "AwayTeam"])
    if unknown:
        print("Skipping fixtures with unknown teams:", ", ".join(sorted(unknown)))

    # add_prefix renames team_id → home_team_id and sot5 → home_sot5, so the merge
    # joins on the right column and the columns match the FEATURES names
    df = (fixtures
          .merge(current.add_prefix("home_"), on="home_team_id")
          .merge(current.add_prefix("away_"), on="away_team_id"))

    df["home_elo_after"] = df["home_elo_after"].astype(float)
    df["away_elo_after"] = df["away_elo_after"].astype(float)
    df[FEATURES[1:]] = df[FEATURES[1:]].astype(float)
    df["elo_diff"] = df["home_elo_after"] - df["away_elo_after"]
    return df


def save_predictions(conn, df, now=None):
    """Save predictions for matches that have not kicked off yet, including later today.

    A prediction already saved is never overwritten. `now` can be set in tests.
    """
    df = df[can_still_predict(df, now)]

    if df.empty:
        print("No upcoming matches to save")
        return

    df = df.copy()
    df["model"] = "average"

    clean = df.astype(object).where(df.notna(), None)
    columns = ["Date", "home_team_id", "away_team_id", "model",
               "prob_home", "prob_draw", "prob_away"]
    rows = clean[columns].values.tolist()

    # created_at is filled in by the database (DEFAULT now())
    sql = """
        INSERT INTO predictions (
            match_date, home_team_id, away_team_id, model, prob_home,
            prob_draw, prob_away)
        VALUES (%s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (match_date, home_team_id, away_team_id, model) DO NOTHING
    """

    with conn.cursor() as cur:
        cur.executemany(sql, rows)


FIXTURE_INFO_SQL = Path(__file__).resolve().parents[1] / "sql" / "fixture_info.sql"


def save_fixture_info(conn, df):
    """Store or refresh each match's kick-off (UTC) and the bookmakers' average odds.

    Every run overwrites the time, since fixtures can move; odds missing from this
    run's file keep the last ones seen. Creates the table on first use.
    """
    conn.execute(FIXTURE_INFO_SQL.read_text())
    if df.empty:
        return
    kickoff = kickoff_utc(df)
    odds = [df[col] if col in df else pd.Series(None, index=df.index) for col in ("AvgH", "AvgD", "AvgA")]
    rows = [[day, int(home), int(away), None if pd.isna(k) else k.to_pydatetime(),
             *(None if pd.isna(o) else float(o) for o in prices)]
            for day, home, away, k, *prices in zip(df["Date"], df["home_team_id"], df["away_team_id"], kickoff, *odds)]
    with conn.cursor() as cur:
        cur.executemany("""
            INSERT INTO fixture_info (match_date, home_team_id, away_team_id, kickoff,
                                      avg_home, avg_draw, avg_away)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (match_date, home_team_id, away_team_id) DO UPDATE SET
                kickoff = EXCLUDED.kickoff,
                avg_home = COALESCE(EXCLUDED.avg_home, fixture_info.avg_home),
                avg_draw = COALESCE(EXCLUDED.avg_draw, fixture_info.avg_draw),
                avg_away = COALESCE(EXCLUDED.avg_away, fixture_info.avg_away),
                updated_at = now()
        """, rows)


def latest_results(conn):
    """The date of the most recent result loaded for each league, e.g. {"E0": date, "E1": date}."""
    rows = conn.execute("SELECT league, MAX(match_date) FROM matches GROUP BY league").fetchall()
    return dict(rows)


def warn_if_stale(conn, fixtures):
    """Warn when matches already played have no result loaded yet.

    The fixtures file often still lists the last few days' games. If any of them are
    missing from `matches`, the site has not added those results yet, so ratings and
    form are behind. Predictions are still made; the warning makes it visible.
    Returns the number of missing results.
    """
    played = fixtures[fixtures["Date"] < date.today()]
    missing = 0
    for match in played.itertuples():
        found = conn.execute(
            "SELECT 1 FROM matches WHERE match_date = %s AND home_team_id = %s AND away_team_id = %s",
            (match.Date, int(match.home_team_id), int(match.away_team_id))).fetchone()
        missing += found is None
    if missing:
        # "::warning::" makes GitHub Actions show it as a yellow annotation on the run
        print(f"::warning::{missing} match(es) already played have no result loaded yet, "
              "so ratings and form are behind for these predictions.")
    return missing


def export_new_predictions(conn, folder="predictions", leagues=None, results_up_to=None):
    """Write the predictions saved in this run to a CSV that the workflow commits.

    The public git history then proves when each prediction was made. Inside one
    transaction now() never changes, so created_at = now() picks exactly the rows
    inserted by this run (not ones kept from earlier runs).

    leagues maps each home team to its league; results_up_to maps each league to its
    latest loaded result. Together they record what the ratings knew, so a prediction
    made with a round of results missing is visible in the public file.
    """
    query = """
        SELECT p.match_date, h.name AS home_team, a.name AS away_team, p.model,
               p.prob_home, p.prob_draw, p.prob_away, p.created_at
        FROM predictions p
        JOIN teams h ON h.team_id = p.home_team_id
        JOIN teams a ON a.team_id = p.away_team_id
        WHERE p.created_at = now()
        ORDER BY p.match_date, h.name
    """
    result = conn.execute(query)
    new = pd.DataFrame(result.fetchall(), columns=[c.name for c in result.description])
    if new.empty:
        print("No new predictions to export")
        return

    # Fair odds = 1 / probability (no bookmaker margin)
    for outcome in ["home", "draw", "away"]:
        new[f"prob_{outcome}"] = new[f"prob_{outcome}"].astype(float)
        new[f"odds_{outcome}"] = (1 / new[f"prob_{outcome}"]).round(2)

    made = new["created_at"].iloc[0].astimezone(timezone.utc)
    new["created_at"] = made.strftime("%Y-%m-%d %H:%M:%S UTC")
    if leagues and results_up_to:
        # Each match gets its league and the latest result date of that league
        new.insert(1, "league", new["home_team"].map(leagues))
        new["results_up_to"] = new["league"].map(results_up_to)

    Path(folder).mkdir(exist_ok=True)
    path = Path(folder) / f"{made:%Y-%m-%d_%H%M}.csv"
    new.to_csv(path, index=False)
    print(f"Exported {len(new)} predictions to {path}")


if __name__ == "__main__":
    # The main model: average of logistic and boosting, trained on every finished match.
    # Retrained on every run (a few seconds), so no model file needs storing and the
    # newest results always count
    train = load_features()
    fixtures = build_features(load_fixtures("data/fixtures/fixtures.csv"))
    if fixtures.empty:
        print("No Premier League or Championship fixtures in the file")
        raise SystemExit(0)

    all_probs = []
    for name in ["logistic", "boosting"]:
        model, cols = make_models()[name]
        model.fit(train[cols], train["result"])
        all_probs.append(model.predict_proba(fixtures[cols]))
    probs = sum(all_probs) / len(all_probs)

    # Columns come in class order: A, D, H
    fixtures["prob_away"] = probs[:, 0]
    fixtures["prob_draw"] = probs[:, 1]
    fixtures["prob_home"] = probs[:, 2]

    fixtures["odds_home"] = 1 / fixtures["prob_home"]
    fixtures["odds_draw"] = 1 / fixtures["prob_draw"]
    fixtures["odds_away"] = 1 / fixtures["prob_away"]

    print(fixtures[["Date", "HomeTeam", "AwayTeam", "prob_home", "prob_draw", "prob_away",
                    "odds_home", "odds_draw", "odds_away"]].round(2).to_string())

    # Saving and exporting share one transaction, which export_new_predictions relies on
    with get_connection() as conn:
        results_up_to = latest_results(conn)
        print("Results loaded up to:", ", ".join(f"{k} {v}" for k, v in sorted(results_up_to.items())))
        warn_if_stale(conn, fixtures)

        save_predictions(conn, fixtures)
        export_new_predictions(conn, leagues=dict(zip(fixtures["HomeTeam"], fixtures["Div"])),
                               results_up_to=results_up_to)
        # Times and odds for the site, in a savepoint: a failure here is rolled back on
        # its own and never stops or undoes the predictions saved above
        try:
            with conn.transaction():
                save_fixture_info(conn, fixtures)
        except Exception as error:
            print("Could not save kick-off times and odds:", error)
        print(conn.execute("SELECT COUNT(*) FROM predictions").fetchone()[0])

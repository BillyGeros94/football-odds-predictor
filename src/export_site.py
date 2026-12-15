"""Write the website's data files (web/data/*.json) from the database.

The site in web/ is plain HTML and JavaScript on Cloudflare Pages, with no database access of
its own: every number it shows comes from the JSON files written here. The hourly workflow
runs this after the season simulation and commits web/data, which redeploys the site.

A file is rewritten only when its content changes, so a run with nothing new commits nothing.
Match and team files for matches or teams that are gone are deleted.

Files written (shapes are what web/assets/js expects):
    meta.json         when the results and the season simulation were last updated (the footer)
    matches.json      upcoming predictions, kick-off, the bookmakers' average odds, and the biggest
                      upset by rating on every calendar day (the "on this day" line)
    match/<id>.json   for each upcoming match: why the model leans its way, earlier meetings, both ratings
    record.json       the live record match by match, and this season's backtest
    table.json        the latest season simulation as a table
    how.json          the final test, its calibration, and the home-win share by season
    teams.json        every club this season
    team/<slug>.json  one club: its rating since 2015/16, its last ten, how its season chances moved

Run:
    python -m src.export_site
"""
import csv
import json
import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "web" / "data"
LOGOS = ROOT / "app" / "logos.csv"
METRICS = ROOT / "results" / "metrics.json"
BACKTEST = ROOT / "results" / "backtest_2627.csv"
CALIBRATION = ROOT / "results" / "calibration_final.json"

LEAGUE_NAMES = {"E0": "Premier League", "E1": "Championship"}
RATING_SINCE = "2016-08-01"   # the match page's rating lines start here

FEATURE_LABELS = {
    "elo_diff": "Rating gap (Elo)",
    "home_sot5": "Home side's shots on target",
    "home_sota5": "Home side's shots on target conceded",
    "away_sot5": "Away side's shots on target",
    "away_sota5": "Away side's shots on target conceded",
}

# The season chances each league's team page draws, by the name its chart shows
CHANCES = {"E0": {"Title": "p_title", "Top 4": "p_top4", "Down": "p_relegation"},
           "E1": {"Title": "p_title", "Top 2": "p_promotion", "Play-offs": "p_playoffs", "Down": "p_relegation"}}
TABLE_CHANCES = ["p_title", "p_top4", "p_promotion", "p_playoffs", "p_relegation"]


# ---------- Small helpers (no database) ----------

def slug(name):
    """The name as it appears in a link: lower case, words joined by hyphens."""
    return re.sub(r"[^a-z0-9]+", "-", str(name).lower()).strip("-")


def match_id(date, home, away):
    """The match page's id, the same one the site builds: date-home-away."""
    return f"{date}-{slug(home)}-{slug(away)}"


def num(x, digits=4):
    """A rounded float, or None for a missing value (JSON has no NaN)."""
    if x is None or pd.isna(x):
        return None
    return round(float(x), digits)


def day(x):
    """A date as YYYY-MM-DD."""
    return pd.Timestamp(x).strftime("%Y-%m-%d")


def utc(x):
    """A timestamp as ISO 8601 in UTC with a Z, or None."""
    if x is None or pd.isna(x):
        return None
    t = pd.Timestamp(x)
    t = t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def demargin(odds):
    """Decimal odds to probabilities that sum to 1 (as src.evaluate.remove_margin), or None."""
    if any(o is None or pd.isna(o) or float(o) <= 0 for o in odds):
        return None
    inv = [1 / float(o) for o in odds]
    return [round(x / sum(inv), 4) for x in inv]


def load_logos(path=LOGOS):
    """Crest and league logo links from app/logos.csv (built by src/logos.py)."""
    teams, leagues = {}, {}
    if path.exists():
        with path.open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                (leagues if row["kind"] == "league" else teams)[row["name"]] = row["url"]
    return teams, leagues


def leagues_block(league_logos):
    return {code: {"name": name, "logo": league_logos.get(code)} for code, name in LEAGUE_NAMES.items()}


def write_json(path, data):
    """Write compact JSON with LF endings, only if the content changed. Returns True if written."""
    text = json.dumps(data, separators=(",", ":"), ensure_ascii=False, allow_nan=False) + "\n"
    if path.exists() and path.read_text(encoding="utf-8") == text:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    return True


def prune(folder, keep):
    """Delete the .json files in a folder whose name (without .json) is not in keep."""
    gone = []
    if folder.exists():
        for f in folder.glob("*.json"):
            if f.stem not in keep:
                f.unlink()
                gone.append(f.name)
    return gone


# ---------- Shaping (pure: DataFrames in, dicts out) ----------

def result_code(result):
    """H, D, A as 0, 1, 2: the order of every [home, draw, away] list on the site."""
    return "HDA".index(result)


def record_row(r):
    """One scored match for the record page. r has match_date, league, home, away, home_goals,
    away_goals, result, prob_home/draw/away and avg_* and close_* odds."""
    return {"d": day(r["match_date"]), "lg": r["league"], "h": r["home"], "a": r["away"],
            "hg": int(r["home_goals"]), "ag": int(r["away_goals"]), "r": result_code(r["result"]),
            "m": [num(r["prob_home"]), num(r["prob_draw"]), num(r["prob_away"])],
            "pre": demargin([r["avg_home"], r["avg_draw"], r["avg_away"]]),
            "cl": demargin([r["close_home"], r["close_draw"], r["close_away"]])}


def backtest_rows(path=BACKTEST):
    """This season's walk-forward backtest (src/season_backtest.py), matches with a score and both sets of odds."""
    if not path.exists():
        return []
    df = pd.read_csv(path).rename(columns={"home_team": "home", "away_team": "away"})
    df = df.dropna(subset=["avg_home", "close_home", "home_goals"])
    rows = [record_row(r) for _, r in df.iterrows()]
    return sorted(rows, key=lambda g: (g["d"], g["h"]))


def upsets_by_day(df, home_chance):
    """For every calendar day, the win its winner was least expected to get by rating.

    df: won matches (result H or A) with match_date, league, home, away, home_goals, away_goals, result;
    home_chance: the home side's expected score from both Elo ratings before the match.
    Returns {"MM-DD": {date, league, home, away, home_goals, away_goals, result}}.
    """
    if df.empty:
        return {}
    df = df.copy()
    df["winner_chance"] = np.where(df["result"] == "H", home_chance, 1 - home_chance)
    df["md"] = pd.to_datetime(df["match_date"]).dt.strftime("%m-%d")
    best = df.loc[df.groupby("md")["winner_chance"].idxmin()]
    return {r["md"]: {"date": day(r["match_date"]), "league": r["league"], "home": r["home"], "away": r["away"],
                      "home_goals": int(r["home_goals"]), "away_goals": int(r["away_goals"]), "result": r["result"]}
            for _, r in best.sort_values("md").iterrows()}


def table_rows(latest, gd):
    """One league's latest simulation as table rows, by points, then goal difference, then name."""
    rows = [{"team": r["team"], "played": int(r["played"]), "points": int(r["points"]), "gd": int(gd.get(r["team"], 0)),
             "xpts": num(r["expected_points"], 1), **{c: num(r[c]) or 0.0 for c in TABLE_CHANCES}}
            for _, r in latest.iterrows()]
    return sorted(rows, key=lambda r: (-r["points"], -r["gd"], r["team"]))


def team_detail(team, games, history):
    """One club's page.

    games: that club's matches, oldest first, with match_date, season, league, venue (H/A), opponent,
    scored, conceded, elo_before, elo_after.
    history: the season simulation runs of this season for that club (run_at and the chance columns).
    """
    games = games.sort_values(["match_date", "match_id"])
    league = games["league"].iloc[-1]
    pts = [[day(g.match_date), num(g.elo_after, 1), g.league,
            f"{'v' if g.venue == 'H' else 'at'} {g.opponent} {int(g.scored)}–{int(g.conceded)}"]
           for g in games.itertuples()]
    peak = games.loc[games["elo_after"].idxmax()]
    top = games[games["league"] == "E0"]["season"].nunique()

    last10 = []
    for g in games.tail(10).itertuples():
        res = "W" if g.scored > g.conceded else "L" if g.scored < g.conceded else "D"
        last10.append({"date": day(g.match_date), "venue": g.venue, "opp": g.opponent, "gf": int(g.scored),
                       "ga": int(g.conceded), "res": res, "delta": num(g.elo_after - g.elo_before, 1)})

    history = history.sort_values("run_at")
    series = {name: [num(v) or 0.0 for v in history[col]] for name, col in CHANCES.get(league, {}).items()}
    return {"team": team, "league": league, "elo": int(round(float(games["elo_after"].iloc[-1]))),
            "peak": {"elo": int(round(float(peak["elo_after"]))), "date": day(peak["match_date"])},
            "top_flight": int(top), "pts": pts, "last10": last10[::-1],
            "chances": {"runs": [utc(t) for t in history["run_at"]], "series": series}}


def head_to_head(games, home, away):
    """Every meeting of two clubs, oldest first, from the home side's match list."""
    met = games[games["opponent"] == away].sort_values(["match_date", "match_id"])
    out = []
    for g in met.itertuples():
        at_home = g.venue == "H"
        out.append({"date": day(g.match_date), "season": g.season,
                    "home": home if at_home else away, "away": away if at_home else home,
                    "hg": int(g.scored if at_home else g.conceded), "ag": int(g.conceded if at_home else g.scored)})
    return out


def reliability_bins(preds, model, outcome):
    """[[average predicted, actual rate, matches]] per 10% bin, as src.calibration.reliability (bins under 20 dropped)."""
    from_letter = {"home": "H", "draw": "D", "away": "A"}[outcome]
    p = preds[preds["model"] == model]
    col = f"prob_{outcome}"
    df = pd.DataFrame({"p": p[col].astype(float), "hit": (p["result"] == from_letter).astype(float)})
    df["bin"] = pd.cut(df["p"], np.arange(0, 1.05, 0.1), include_lowest=True)
    t = df.groupby("bin", observed=True).agg(predicted=("p", "mean"), actual=("hit", "mean"), n=("p", "size"))
    t = t[t["n"] >= 20]
    return [[round(float(r.predicted), 4), round(float(r.actual), 4), int(r.n)] for r in t.itertuples()]


def calibration_block(preds):
    """The How page's calibration panels: the live model ("average") against the closing market."""
    return {o: {"model": reliability_bins(preds, "average", o), "market": reliability_bins(preds, "market", o)}
            for o in ("home", "draw", "away")}


# ---------- Database reads ----------

def query(sql, params=None):
    from src.db import get_connection
    with get_connection() as conn:
        result = conn.execute(sql, params)
        return pd.DataFrame(result.fetchall(), columns=[c.name for c in result.description])


def floats(df, columns):
    df[columns] = df[columns].astype(float)
    return df


# One row per club per match, with the club's goals and ratings
ALL_TEAM_MATCHES = """
    SELECT m.match_id, m.match_date, m.season, m.league, h.name AS team, 'H' AS venue,
           a.name AS opponent, m.home_goals AS scored, m.away_goals AS conceded,
           e.home_before AS elo_before, e.home_after AS elo_after
    FROM matches m JOIN elo_ratings e USING (match_id)
    JOIN teams h ON h.team_id = m.home_team_id JOIN teams a ON a.team_id = m.away_team_id
    UNION ALL
    SELECT m.match_id, m.match_date, m.season, m.league, a.name, 'A',
           h.name, m.away_goals, m.home_goals, e.away_before, e.away_after
    FROM matches m JOIN elo_ratings e USING (match_id)
    JOIN teams h ON h.team_id = m.home_team_id JOIN teams a ON a.team_id = m.away_team_id
"""


def read_team_matches():
    df = query(ALL_TEAM_MATCHES)
    df["match_date"] = pd.to_datetime(df["match_date"])
    return floats(df, ["elo_before", "elo_after"]).sort_values(["match_date", "match_id"]).reset_index(drop=True)


def read_upcoming():
    """Predictions from today on, with kick-off (UTC) and the bookmakers' average odds from fixture_info."""
    df = query("""
        SELECT p.match_date, h.name AS home, a.name AS away, p.prob_home, p.prob_draw, p.prob_away,
               f.kickoff, f.avg_home, f.avg_draw, f.avg_away
        FROM predictions p
        JOIN teams h ON h.team_id = p.home_team_id
        JOIN teams a ON a.team_id = p.away_team_id
        LEFT JOIN fixture_info f USING (match_date, home_team_id, away_team_id)
        WHERE p.match_date >= CURRENT_DATE AND p.model = 'average'
        ORDER BY p.match_date, h.name
    """)
    return floats(df, ["prob_home", "prob_draw", "prob_away", "avg_home", "avg_draw", "avg_away"])


def read_upsets():
    from src.elo import expected_home
    df = query("""
        SELECT m.match_date, m.league, h.name AS home, a.name AS away, m.home_goals, m.away_goals,
               m.result, e.home_before, e.away_before
        FROM matches m
        JOIN elo_ratings e USING (match_id)
        JOIN teams h ON h.team_id = m.home_team_id
        JOIN teams a ON a.team_id = m.away_team_id
        WHERE m.result <> 'D'
    """)
    if df.empty:
        return {}
    return upsets_by_day(df, expected_home(df["home_before"].astype(float), df["away_before"].astype(float)))


def why_rows(fixtures):
    """For each upcoming (home, away): how much each input pushes the live model's logistic half towards
    a home or an away win (the same sums as the old app's explain()). Positive favours the home side."""
    from src.features import load_features
    from src.models import LOGISTIC_FEATURES, make_logistic
    from src.predict import build_features

    if not fixtures:
        return {}
    train = load_features()
    model = make_logistic()
    model.fit(train[LOGISTIC_FEATURES], train["result"])

    features = build_features(pd.DataFrame(fixtures, columns=["HomeTeam", "AwayTeam"]))
    if features.empty:
        return {}
    scaled = model[:-1].transform(features[LOGISTIC_FEATURES])   # imputer + scaler
    logistic = model[-1]
    classes = list(logistic.classes_)
    h, a = classes.index("H"), classes.index("A")
    weights = logistic.coef_[h] - logistic.coef_[a]
    intercept = float(logistic.intercept_[h] - logistic.intercept_[a])

    out = {}
    for i, (_, f) in enumerate(features.iterrows()):
        rows = [{"input": "Home advantage", "push": round(intercept, 3), "value": ""}]
        for name, x, w in zip(LOGISTIC_FEATURES, scaled[i], weights):
            raw = f[name]
            value = "" if pd.isna(raw) else f"{raw:+.0f} points" if name == "elo_diff" else f"{raw:.1f} per game"
            rows.append({"input": FEATURE_LABELS[name], "push": round(float(x * w), 3), "value": value})
        out[(f["HomeTeam"], f["AwayTeam"])] = rows
    return out


def read_live():
    """The live record (src/live_score.py) with names, league and score; None while nothing is scored."""
    from src.live_score import live_scores
    record = live_scores()
    if record is None:
        return None, 0, 0
    m = record["matches"].copy()
    names = dict(query("SELECT team_id, name FROM teams").values.tolist())
    m["home"], m["away"] = m["home_team_id"].map(names), m["away_team_id"].map(names)
    played = query("SELECT match_id, league, home_goals, away_goals FROM matches WHERE match_id = ANY(%(ids)s)",
                   {"ids": [int(i) for i in m["match_id"]]})
    m = m.drop(columns=[c for c in ("league", "home_goals", "away_goals") if c in m]).merge(played, on="match_id")
    rows = sorted((record_row(r) for _, r in m.iterrows()), key=lambda g: (g["d"], g["h"]))
    return rows, record["unscored"], record["superseded"]


def read_simulations():
    """Every simulation run of the latest season, or an empty frame before the first one."""
    try:
        df = query("""
            SELECT s.run_at, s.season, s.league, t.name AS team, s.played, s.points, s.expected_points,
                   s.p_title, s.p_top4, s.p_promotion, s.p_playoffs, s.p_relegation
            FROM season_simulations s JOIN teams t USING (team_id)
            WHERE s.season = (SELECT MAX(season) FROM season_simulations)
            ORDER BY s.run_at
        """)
    except Exception:   # the table does not exist before the first simulation
        return pd.DataFrame()
    return floats(df, TABLE_CHANCES + ["expected_points"])


def goal_difference(team_matches):
    season = team_matches["season"].max()
    now = team_matches[team_matches["season"] == season]
    return (now["scored"] - now["conceded"]).groupby(now["team"]).sum().astype(int).to_dict()


def home_shares():
    df = query("""
        SELECT season, league, AVG((result = 'H')::int) AS rate
        FROM matches GROUP BY season, league ORDER BY season
    """)
    out = {}
    for r in df.itertuples():
        out.setdefault(r.season, {"season": r.season})[r.league] = num(r.rate, 3)
    return list(out.values())


def final_calibration(metrics):
    """Calibration on the final test, worked out once and kept in results/calibration_final.json.

    It replays src/final_test.py's walk-forward on the same matches the test scored: the first
    metrics["matches"] of the final seasons in date order (the test scored every match loaded when it ran,
    which ended a few days before its run_date, as football-data publishes results with a delay).
    Later matches never change it.
    """
    if CALIBRATION.exists():
        return json.loads(CALIBRATION.read_text(encoding="utf-8"))
    from src.backtest import FINAL_SEASONS, walk_forward
    from src.evaluate import market_probs
    from src.features import load_features

    features = load_features()
    tested = features[features["season"].isin(FINAL_SEASONS)].sort_values(["match_date", "match_id"])
    keep = set(tested["match_id"].head(metrics["matches"]))
    features = features[~features["season"].isin(FINAL_SEASONS) | features["match_id"].isin(keep)]
    preds = walk_forward(features, FINAL_SEASONS)
    market = market_probs()
    preds = pd.concat([preds, market[market["match_id"].isin(preds["match_id"])]], ignore_index=True)
    n = int((preds["model"] == "average").sum())
    if n != metrics.get("matches"):
        print(f"Calibration: {n} matches, metrics.json has {metrics.get('matches')}")
    out = {"matches": n, **calibration_block(preds)}
    write_json(CALIBRATION, out)
    return out


# ---------- The export ----------

def export():
    team_logos, league_logos = load_logos()
    leagues = leagues_block(league_logos)
    changed = []

    def save(name, data):
        if write_json(OUT / f"{name}.json", data):
            changed.append(name)

    games = read_team_matches()
    sims = read_simulations()
    by_team = {t: g for t, g in games.groupby("team")}
    season = games["season"].max()
    this_season = sorted(games.loc[games["season"] == season, "team"].unique())
    league_of = {t: by_team[t]["league"].iloc[-1] for t in this_season}

    # Footer: the latest result and the latest simulation
    save("meta", {"results_to": day(games["match_date"].max()),
                  "simulated_at": utc(sims["run_at"].max()) if not sims.empty else None})

    # Matches and each match's page
    up = read_upcoming()
    # a club new to the data has no matches yet: its league is the other side's, its rating line empty
    known = lambda t: t in by_team
    up = up[up["home"].map(known) | up["away"].map(known)]
    for t in set(up["home"]) | set(up["away"]):
        if t not in by_team:
            print("No matches yet for", t)
    lg = lambda r: league_of.get(r.home) or league_of.get(r.away) or (
        by_team[r.home] if known(r.home) else by_team[r.away])["league"].iloc[-1]
    matches = [{"date": day(r.match_date), "league": lg(r),
                "home": r.home, "away": r.away, "kickoff": utc(r.kickoff),
                "p": [num(r.prob_home), num(r.prob_draw), num(r.prob_away)],
                "odds": None if pd.isna(r.avg_home) else [num(r.avg_home, 2), num(r.avg_draw, 2), num(r.avg_away, 2)]}
               for r in up.itertuples()]
    save("matches", {"leagues": leagues, "crests": team_logos, "matches": matches, "on_this_day": read_upsets()})

    why = why_rows([(m["home"], m["away"]) for m in matches])
    ids = set()
    for m in matches:
        mid = match_id(m["date"], m["home"], m["away"])
        ids.add(mid)
        ratings = {}
        for side in ("home", "away"):
            g = by_team.get(m[side])
            ratings[side] = {"elo": None, "history": []} if g is None else {
                "elo": int(round(float(g["elo_after"].iloc[-1]))),
                "history": [int(round(v)) for v in g.loc[g["match_date"] >= RATING_SINCE, "elo_after"]]}
        h2h = head_to_head(by_team[m["home"]], m["home"], m["away"]) if m["home"] in by_team else []
        save(f"match/{mid}", {"why": why.get((m["home"], m["away"])), "h2h": h2h, "ratings": ratings})
    removed = prune(OUT / "match", ids)

    # Record
    live, unscored, superseded = read_live()
    back = backtest_rows()
    named = {t for g in (live or []) + back for t in (g["h"], g["a"])}
    save("record", {"unscored": unscored, "superseded": superseded,
                    "crests": {t: team_logos[t] for t in sorted(named) if t in team_logos},
                    "live": live or [], "backtest": back})

    # Table
    if not sims.empty:
        from src.simulate import N_SIMS
        latest = sims[sims["run_at"] == sims["run_at"].max()]
        gd = goal_difference(games)
        save("table", {"run_at": utc(latest["run_at"].iloc[0]), "season": str(latest["season"].iloc[0]),
                       "n_sims": N_SIMS, "leagues": leagues,
                       "crests": {t: team_logos[t] for t in sorted(latest["team"]) if t in team_logos},
                       "tables": {lg: table_rows(latest[latest["league"] == lg], gd) for lg in LEAGUE_NAMES}})

    # How it works
    metrics = json.loads(METRICS.read_text(encoding="utf-8"))
    cal = final_calibration(metrics)
    save("how", {"metrics": metrics, "calibration": {o: cal[o] for o in ("home", "draw", "away")},
                 "home": home_shares()})

    # Teams
    save("teams", {"leagues": leagues, "crests": {t: team_logos[t] for t in this_season if t in team_logos},
                   "teams": [{"team": t, "slug": slug(t), "league": league_of[t]} for t in this_season]})
    slugs = set()
    for t in this_season:
        slugs.add(slug(t))
        history = sims[sims["team"] == t] if not sims.empty else pd.DataFrame(columns=["run_at", *TABLE_CHANCES])
        save(f"team/{slug(t)}", team_detail(t, by_team[t], history))
    removed += prune(OUT / "team", slugs)

    print(f"Site data: {len(changed)} files written, {len(removed)} removed "
          f"({len(matches)} matches, {len(this_season)} teams)")
    return changed, removed


if __name__ == "__main__":
    export()

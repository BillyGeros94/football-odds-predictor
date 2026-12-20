"""Results before 2015/16, for display only: every Premier League and second-tier match since 1993/94.

They feed the site's "on this day" line, the clubs' long rating lines and records, and the earlier
meetings on a match's page. They never reach the model: it trains on the `matches` table, which
starts in 2015/16, and these results are kept in a file of their own and never loaded there.
(Loading them would change the training data and every rating the model reads.)

The long-run rating uses the same Elo formula as src/elo.py, run from 1993/94 to the latest result.
It is worked out on every export and is not the rating the model uses.

archive/results_1993_2015.csv is built once from football-data's season files (E0_9394.csv to
E1_1415.csv in one folder) and never changes afterwards:
    python -m src.history FOLDER
"""
import sys
from pathlib import Path

import pandas as pd

from src.elo import expected_home, run_elo

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / "archive" / "results_1993_2015.csv"
COLUMNS = ["match_date", "season", "league", "home", "away", "home_goals", "away_goals"]
SEASONS = [f"{y % 100:02d}{(y + 1) % 100:02d}" for y in range(1993, 2015)]   # 9394 to 1415

# Every club starts 1993/94 level, so for two seasons the ratings are still finding their places:
# upsets and peaks count from here
SETTLED = "1995-08-01"


def clubs_in(season, league):
    """How many clubs played: the Premier League had 22 until 1994/95, the second tier always 24."""
    return 24 if league == "E1" else 22 if season in ("9394", "9495") else 20


def season_start(season):
    """9394 → 1993, 1415 → 2014."""
    year = int(season[:2])
    return year + (1900 if year >= 90 else 2000)


def read_old_season(path):
    """One season file as clean rows. Raises if the season is not complete: every club home and away to every other."""
    league, season = path.stem.split("_")
    # Some old files have rows longer than their header (empty cells at the end), so read only the columns needed
    names = ["Date", "HomeTeam", "AwayTeam", "FTHG", "FTAG"]
    df = pd.read_csv(path, encoding="latin-1", usecols=names, on_bad_lines="error")[names]
    df = df.dropna(subset=["HomeTeam"])
    df["match_date"] = pd.to_datetime(df["Date"], dayfirst=True, format="mixed")
    df["home"], df["away"] = df["HomeTeam"].str.strip(), df["AwayTeam"].str.strip()
    df["season"], df["league"] = season, league
    df["home_goals"], df["away_goals"] = df["FTHG"].astype(int), df["FTAG"].astype(int)

    n = clubs_in(season, league)
    clubs = set(df["home"]) | set(df["away"])
    start = season_start(season)
    problems = []
    if len(clubs) != n:
        problems.append(f"{len(clubs)} clubs, expected {n}")
    if len(df) != n * (n - 1) or df.duplicated(["home", "away"]).any():
        problems.append(f"{len(df)} matches, expected {n * (n - 1)} different pairings")
    if not df["match_date"].between(f"{start}-07-15", f"{start + 1}-06-30").all():
        problems.append("dates outside the season")
    if problems:
        raise ValueError(f"{path.name}: {'; '.join(problems)}")
    return df[COLUMNS]


def build(folder, out=ARCHIVE):
    """Write the archive from a folder of season files."""
    df = pd.concat([read_old_season(Path(folder) / f"{lg}_{s}.csv") for s in SEASONS for lg in ("E0", "E1")])
    df = df.sort_values(["match_date", "league", "home"]).reset_index(drop=True)
    df["match_date"] = df["match_date"].dt.strftime("%Y-%m-%d")
    out.parent.mkdir(exist_ok=True)
    df.to_csv(out, index=False, lineterminator="\n")
    return df


def load_archive(path=ARCHIVE):
    """The old results, oldest first. Season codes stay text: 0001 is 2000/01, not 1."""
    df = pd.read_csv(path, dtype={"season": str})
    df["match_date"] = pd.to_datetime(df["match_date"])
    return df


def long_run(old, recent):
    """Every match since 1993/94, oldest first, with both clubs' long-run ratings around it.

    old: load_archive(); recent: the stored matches with match_id and the same columns. Clubs are told
    apart by name, as football-data spells them the same way in every season.
    """
    old = old.assign(match_id=range(-len(old), 0))   # below every stored match's id
    df = pd.concat([old, recent[["match_id", *COLUMNS]]], ignore_index=True)
    df = df.sort_values(["match_date", "match_id"]).reset_index(drop=True)
    df["result"] = ["H" if h > a else "A" if h < a else "D" for h, a in zip(df["home_goals"], df["away_goals"])]
    elo = run_elo(df.rename(columns={"home": "home_team_id", "away": "away_team_id"}))
    return df.merge(elo, on="match_id")


def by_club(matches):
    """One row per club per match, in the shape src.export_site uses for the stored matches."""
    shared = ["match_id", "match_date", "season", "league"]
    sides = []
    for venue, us, them in (("H", "home", "away"), ("A", "away", "home")):
        side = matches[shared].copy()
        side["team"], side["venue"], side["opponent"] = matches[us], venue, matches[them]
        side["scored"], side["conceded"] = matches[f"{us}_goals"], matches[f"{them}_goals"]
        side["elo_before"], side["elo_after"] = matches[f"{us}_before"], matches[f"{us}_after"]
        sides.append(side)
    return pd.concat(sides).sort_values(["match_date", "match_id"]).reset_index(drop=True)


def level(long_now, model_now):
    """Whole points to add to the long-run ratings so that they sit at the model's level.

    Only gaps between ratings mean anything in Elo. Two runs that start in different years settle a
    constant apart (about 38 points), so the typical gap between this season's clubs is added to every
    long-run rating. A club new to both, which has not settled yet, can still end a few points apart.
    long_now, model_now: each club's latest rating, as Series indexed by club.
    """
    return int(round((model_now - long_now).median()))


def home_chance(matches):
    """The home side's expected score in each match, by the long-run ratings before it."""
    return expected_home(matches["home_before"], matches["away_before"])


if __name__ == "__main__":
    built = build(sys.argv[1])
    print(f"{ARCHIVE}: {len(built):,} matches, {built['home'].nunique()} clubs, "
          f"{built['match_date'].min()} to {built['match_date'].max()}")

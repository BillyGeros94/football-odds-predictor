"""The results before 2015/16: complete, and kept away from the model (no database needed)."""
from pathlib import Path

import pandas as pd
import pytest

from src import history
from src.elo import run_elo

ROOT = Path(__file__).resolve().parents[1]
old = history.load_archive()


def test_every_season_is_complete():
    assert sorted(old["season"].unique(), key=history.season_start) == history.SEASONS
    for (season, league), m in old.groupby(["season", "league"]):
        n = history.clubs_in(season, league)
        assert m["home"].nunique() == m["away"].nunique() == n
        assert len(m) == n * (n - 1) and not m.duplicated(["home", "away"]).any()
    assert old["match_date"].max() < pd.Timestamp("2015-08-01")   # the model's data starts here


@pytest.mark.parametrize("season, league, champions, points", [
    ("9394", "E0", "Man United", 92), ("9596", "E0", "Man United", 82), ("0304", "E0", "Arsenal", 90),
    ("0405", "E0", "Chelsea", 95), ("1112", "E0", "Man City", 89),
    ("9899", "E1", "Sunderland", 105), ("0506", "E1", "Reading", 106)])
def test_known_champions(season, league, champions, points):
    m = old[(old["season"] == season) & (old["league"] == league)]
    home = (3 * (m["home_goals"] > m["away_goals"]) + (m["home_goals"] == m["away_goals"])).groupby(m["home"]).sum()
    away = (3 * (m["home_goals"] < m["away_goals"]) + (m["home_goals"] == m["away_goals"])).groupby(m["away"]).sum()
    table = home + away
    assert table.max() == points and table[champions] == points


def test_the_old_results_never_reach_the_model():
    """Only the site's export and the crest finder may read the archive, and ingest loads data/raw/ alone."""
    users = {p.name for p in (ROOT / "src").glob("*.py") if "history" in p.read_text(encoding="utf-8")
             and ("from src import history" in p.read_text(encoding="utf-8") or "src.history import" in p.read_text(encoding="utf-8"))}
    assert users == {"export_site.py", "logos.py"}
    assert not any("archive" in p.read_text(encoding="utf-8") for p in (ROOT / "sql").glob("*.sql"))
    assert 'Path("data/raw")' in (ROOT / "src" / "ingest.py").read_text(encoding="utf-8")


def recent():
    return pd.DataFrame({"match_id": [1, 2], "match_date": pd.to_datetime(["2015-08-08", "2015-08-15"]),
                         "season": "1516", "league": "E0", "home": ["Arsenal", "Chelsea"], "away": ["Chelsea", "Arsenal"],
                         "home_goals": [2, 1], "away_goals": [0, 1]})


def test_long_run_carries_on_from_the_old_results():
    m = history.long_run(old, recent())
    assert len(m) == len(old) + 2 and m["match_date"].is_monotonic_increasing
    assert m["match_id"].is_unique and m["match_id"].tail(2).tolist() == [1, 2]
    assert m["result"].tail(2).tolist() == ["H", "D"]
    assert m["home_before"].iloc[-2] != 1500   # Arsenal bring their history; a run from 2015 starts them at 1500

    alone = run_elo(recent().rename(columns={"home": "home_team_id", "away": "away_team_id"}).assign(result=["H", "D"]))
    assert alone["home_before"].iloc[0] == 1500   # and the model's own run knows nothing of it

    clubs = history.by_club(m)
    assert len(clubs) == 2 * len(m)
    last = clubs[(clubs["team"] == "Arsenal")].iloc[-1]
    assert (last["venue"], last["opponent"], last["scored"], last["conceded"]) == ("A", "Chelsea", 1, 1)


def test_level_is_the_typical_gap():
    long_now = pd.Series({"A": 1550.2, "B": 1450.1, "New": 1400.0})
    model_now = pd.Series({"A": 1588.0, "B": 1488.3, "New": 1405.0})
    assert history.level(long_now, model_now) == 38


def test_an_incomplete_season_is_refused(tmp_path):
    rows = old[(old["season"] == "9394") & (old["league"] == "E0")].rename(
        columns={"match_date": "Date", "home": "HomeTeam", "away": "AwayTeam", "home_goals": "FTHG", "away_goals": "FTAG"})
    rows["Date"] = rows["Date"].dt.strftime("%d/%m/%y")   # as football-data writes them
    path = tmp_path / "E0_9394.csv"
    rows.to_csv(path, index=False)
    assert len(history.read_old_season(path)) == 462
    rows.iloc[:-1].to_csv(path, index=False)
    with pytest.raises(ValueError, match="461 matches, expected 462"):
        history.read_old_season(path)

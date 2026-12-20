"""The website's data export: the shaping code, with no database (src.export_site reads the
database only inside its read_* functions, so importing it needs no connection)."""
import json

import pandas as pd
import pytest

from src.export_site import (club_record, demargin, drop_old_playoffs, head_to_head, long_line, match_id, prune, record_row, reliability_bins,
                             slug, table_rows, team_detail, upsets_by_day, write_json)


def test_slug_and_match_id_match_the_site():
    # the same rule as slug() in web/assets/js/core.js
    assert slug("Nott'm Forest") == "nott-m-forest"
    assert slug("Sheffield United") == "sheffield-united"
    assert match_id("2026-12-19", "Man City", "QPR") == "2026-12-19-man-city-qpr"


def test_demargin_sums_to_one_and_keeps_the_order():
    p = demargin([2.0, 3.5, 4.0])
    assert sum(p) == pytest.approx(1, abs=1e-3)
    assert p[0] > p[1] > p[2]
    assert demargin([2.0, None, 4.0]) is None
    assert demargin([2.0, float("nan"), 4.0]) is None


def test_record_row_is_home_draw_away():
    r = {"match_date": "2026-11-29", "league": "E0", "home": "Arsenal", "away": "Chelsea",
         "home_goals": 2, "away_goals": 1, "result": "H",
         "prob_home": 0.5, "prob_draw": 0.3, "prob_away": 0.2,
         "avg_home": 2.0, "avg_draw": 3.4, "avg_away": 4.0,
         "close_home": 1.9, "close_draw": 3.5, "close_away": 4.2}
    row = record_row(r)
    assert row["r"] == 0 and row["m"] == [0.5, 0.3, 0.2]
    assert row["pre"][0] > row["pre"][2] and row["cl"][0] > row["cl"][2]
    assert record_row({**r, "result": "A"})["r"] == 2


def test_upset_is_the_least_expected_win_per_calendar_day():
    df = pd.DataFrame({
        "match_date": ["2018-12-22", "2019-12-22", "2020-01-01"],
        "league": ["E0", "E0", "E1"], "home": ["Crystal Palace", "Arsenal", "Leeds"],
        "away": ["Man City", "Burnley", "Hull"], "home_goals": [3, 1, 0], "away_goals": [2, 0, 1],
        "result": ["H", "H", "A"]})
    home_chance = pd.Series([0.2, 0.8, 0.6])
    out = upsets_by_day(df, home_chance)
    assert set(out) == {"12-22", "01-01"}
    assert out["12-22"]["home"] == "Crystal Palace"   # won with a 20% chance, not Arsenal's 80%
    assert out["01-01"]["result"] == "A"


def test_table_is_sorted_by_points_then_goal_difference():
    latest = pd.DataFrame({
        "team": ["B", "A", "C"], "played": [10, 10, 10], "points": [20, 20, 25], "expected_points": [60.0, 61.0, 70.0],
        "p_title": [0.1, 0.2, 0.6], "p_top4": [0.5, 0.6, 0.9], "p_promotion": [None] * 3, "p_playoffs": [None] * 3,
        "p_relegation": [0.0, 0.0, 0.0]})
    rows = table_rows(latest, {"A": 5, "B": 9, "C": 0})
    assert [r["team"] for r in rows] == ["C", "B", "A"]
    assert rows[0]["p_promotion"] == 0.0   # a Premier League table has no promotion chance: 0, not null


def games():
    return pd.DataFrame({
        "match_id": [1, 2, 3, 4], "match_date": pd.to_datetime(["2024-08-10", "2025-08-16", "2026-11-01", "2026-11-08"]),
        "season": ["2425", "2526", "2627", "2627"], "league": ["E1", "E0", "E0", "E0"], "venue": ["H", "A", "H", "A"],
        "opponent": ["Hull", "Chelsea", "Chelsea", "Hull"], "scored": [2, 0, 1, 3], "conceded": [0, 2, 1, 1],
        "elo_before": [1500.0, 1540.0, 1520.0, 1525.0], "elo_after": [1510.0, 1530.0, 1525.0, 1535.5]})


def test_team_detail():
    history = pd.DataFrame({"run_at": pd.to_datetime(["2026-11-09T06:00Z", "2026-11-02T06:00Z"]),
                            "p_title": [0.1, 0.05], "p_top4": [0.4, 0.3], "p_relegation": [0.01, 0.02],
                            "p_promotion": [None, None], "p_playoffs": [None, None]})
    d = team_detail("Leeds", games(), history)
    assert d["league"] == "E0" and d["elo"] == 1536 and d["top_flight"] == 2
    assert d["peak"] == {"elo": 1536, "date": "2026-11-08"}
    assert d["pts"][0] == ["2024-08-10", 1510.0, "E1", "v Hull 2–0"]
    assert d["last10"][0]["date"] == "2026-11-08" and d["last10"][0]["res"] == "W"   # newest first
    assert d["last10"][0]["delta"] == 10.5
    assert d["chances"]["runs"] == ["2026-11-02T06:00:00Z", "2026-11-09T06:00:00Z"]   # oldest first
    assert d["chances"]["series"]["Title"] == [0.05, 0.1]
    assert set(d["chances"]["series"]) == {"Title", "Top 4", "Down"}


def test_head_to_head_from_the_home_side():
    meets = head_to_head(games(), "Leeds", "Chelsea")
    assert meets == [
        {"date": "2025-08-16", "season": "2526", "home": "Chelsea", "away": "Leeds", "hg": 2, "ag": 0},
        {"date": "2026-11-01", "season": "2627", "home": "Leeds", "away": "Chelsea", "hg": 1, "ag": 1}]


def test_play_off_line_starts_at_the_first_run_that_counted_the_right_places():
    def run(at, total):
        # six clubs share the league's play-off chances, so each run adds up to its number of places
        return pd.DataFrame({"run_at": pd.Timestamp(at), "season": "2627", "league": "E1", "team": list("ABCDEF"),
                             "p_playoffs": [total / 6] * 6})
    premier = pd.DataFrame({"run_at": pd.Timestamp("2026-12-01T06:00Z"), "season": "2627", "league": "E0",
                            "team": ["Z"], "p_playoffs": [None]})
    sims = pd.concat([run("2026-12-01T06:00Z", 4), premier, run("2026-12-21T06:00Z", 6)], ignore_index=True)
    sims["p_playoffs"] = sims["p_playoffs"].astype(float)
    out = drop_old_playoffs(sims)
    a = out[out["team"] == "A"].sort_values("run_at")["p_playoffs"].tolist()
    assert pd.isna(a[0]) and a[1] == 1.0

    history = out[out["team"] == "A"].assign(p_title=0.1, p_promotion=0.2, p_relegation=0.0)
    d = team_detail("Leeds", games().assign(league="E1"), history)
    assert d["chances"]["series"]["Play-offs"] == [None, 1.0]   # missing, never drawn as 0
    assert d["chances"]["series"]["Down"] == [0.0, 0.0]


def test_long_line_meets_the_models_matches():
    line = long_line(games(), pd.Timestamp("2025-08-01"), shift=38)
    assert line["old"] == [["2024-08-10", 1548, "E1", "v Hull 2–0"]]
    assert line["now"] == [1568, 1563, 1574]   # one per match from the model's first season on


def test_club_record():
    r = club_record(games())
    assert (r["played"], r["won"], r["drawn"], r["lost"]) == (4, 2, 1, 1)
    assert (r["top_flight"], r["second_tier"]) == (2, 1)
    assert r["best"]["date"] == "2026-11-08" and (r["best"]["gf"], r["best"]["ga"]) == (3, 1)   # more goals than the 2–0
    assert r["worst"] == {"date": "2025-08-16", "league": "E0", "venue": "A", "opp": "Chelsea", "gf": 0, "ga": 2}
    assert club_record(games().head(1))["worst"] is None


def test_reliability_bins_drop_small_bins():
    preds = pd.DataFrame({"model": ["average"] * 30, "result": ["H"] * 15 + ["A"] * 15,
                          "prob_home": [0.55] * 25 + [0.95] * 5})
    bins = reliability_bins(preds, "average", "home")
    assert len(bins) == 1   # the 90–100% bin has only 5 matches
    assert bins[0][0] == 0.55 and bins[0][2] == 25


def test_write_json_only_when_changed_and_prune(tmp_path):
    f = tmp_path / "match" / "a.json"
    assert write_json(f, {"x": 1}) is True
    assert write_json(f, {"x": 1}) is False
    assert json.loads(f.read_text(encoding="utf-8")) == {"x": 1}
    assert b"\r\n" not in f.read_bytes()
    write_json(tmp_path / "match" / "b.json", {})
    assert prune(tmp_path / "match", {"a"}) == ["b.json"]
    assert [p.name for p in (tmp_path / "match").iterdir()] == ["a.json"]

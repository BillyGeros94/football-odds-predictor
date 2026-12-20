"""Tests for saving predictions in src/predict.py: a saved prediction must never be
overwritten, and nothing may be saved once a match has kicked off.

The kick-off tests use fixed clock times, so they never depend on when they run.
The saving tests need the database and run inside a transaction that is rolled
back, so nothing is ever kept.
"""
from datetime import date, timedelta

import pandas as pd
import pytest

from src.db import get_connection
from src.predict import can_still_predict, kickoff_utc, save_fixture_info, save_predictions


def at(utc):
    return pd.Timestamp(utc, tz="UTC")


def one_match(day, time):
    return pd.DataFrame([{"Date": date.fromisoformat(day), "Time": time}])


# ---- Kick-off rule (no database) ----

def test_winter_same_day_far_enough_ahead():
    # November: UK time = UTC. 15:00 kick-off, run at 10:00 → 5 hours ahead
    assert can_still_predict(one_match("2030-11-16", "15:00"), at("2030-11-16 10:00")).all()


def test_last_minute_is_allowed():
    # 19:45 kick-off, run at 19:44 → still before kick-off, so it is saved
    assert can_still_predict(one_match("2030-11-19", "19:45"), at("2030-11-19 19:44")).all()


def test_at_kick_off_is_refused():
    # Run exactly at kick-off → the match has started
    assert not can_still_predict(one_match("2030-11-16", "15:00"), at("2030-11-16 15:00")).any()


def test_summer_time_is_converted():
    # August: UK is UTC+1, so a 15:00 kick-off is 14:00 UTC. At 14:30 UTC it has
    # started (refused); at 13:59 UTC it has not (saved)
    match = one_match("2030-08-17", "15:00")
    assert not can_still_predict(match, at("2030-08-17 14:30")).any()
    assert can_still_predict(match, at("2030-08-17 13:59")).all()


def test_past_kick_off_is_never_saved():
    assert not can_still_predict(one_match("2030-11-16", "15:00"), at("2030-11-16 16:00")).any()


def test_missing_time_falls_back_to_later_days_only():
    no_time = pd.DataFrame([{"Date": date(2030, 11, 16)}])
    assert not can_still_predict(no_time, at("2030-11-16 06:00")).any()   # same day: not saved
    assert can_still_predict(no_time, at("2030-11-15 06:00")).all()       # day before: saved


def test_unclear_time_at_clock_change_falls_back():
    # 27 Oct 2030: UK clocks go back, so 01:30 happens twice. Treat it like no time
    match = one_match("2030-10-27", "01:30")
    assert can_still_predict(match, at("2030-10-26 06:00")).all()        # an earlier day: saved
    assert not can_still_predict(match, at("2030-10-27 00:00")).any()     # same day: not saved


# ---- Saving (database, rolled back) ----


@pytest.fixture
def conn():
    """A connection whose changes are always thrown away at the end of the test."""
    connection = get_connection()
    yield connection
    connection.rollback()
    connection.close()


def two_teams(conn):
    return [row[0] for row in conn.execute("SELECT team_id FROM teams ORDER BY team_id LIMIT 2")]


def fixture(home, away, day, probs):
    """One upcoming match in the format save_predictions expects."""
    return pd.DataFrame([{"Date": day, "home_team_id": home, "away_team_id": away,
                          "prob_home": probs[0], "prob_draw": probs[1], "prob_away": probs[2]}])


def stored(conn, home, away, day):
    return conn.execute("""
        SELECT prob_home, prob_draw, prob_away FROM predictions
        WHERE home_team_id = %s AND away_team_id = %s AND match_date = %s AND model = 'average'
    """, (home, away, day)).fetchall()


def test_first_prediction_survives(conn):
    home, away = two_teams(conn)
    day = date.today() + timedelta(days=400)   # far ahead, so it never clashes with a real one

    save_predictions(conn, fixture(home, away, day, (0.5, 0.3, 0.2)))
    save_predictions(conn, fixture(home, away, day, (0.1, 0.1, 0.8)))   # a later, different one

    rows = stored(conn, home, away, day)
    assert len(rows) == 1
    assert [float(x) for x in rows[0]] == pytest.approx([0.5, 0.3, 0.2])


def test_same_day_match_saved_until_kick_off(conn):
    home, away = two_teams(conn)
    day = date(2031, 1, 18)   # a fixed future Saturday; winter, so UK time = UTC
    match = fixture(home, away, day, (0.5, 0.3, 0.2)).assign(Time="15:00")

    save_predictions(conn, match, now=at("2031-01-18 15:10"))   # after kick-off: refused
    assert stored(conn, home, away, day) == []
    save_predictions(conn, match, now=at("2031-01-18 14:59"))   # a minute before: saved
    assert len(stored(conn, home, away, day)) == 1


def test_today_and_past_are_not_saved(conn):
    home, away = two_teams(conn)
    for day in (date.today(), date.today() - timedelta(days=3)):
        save_predictions(conn, fixture(home, away, day, (0.5, 0.3, 0.2)))
        assert stored(conn, home, away, day) == []


# ---- Kick-off times and bookmakers' odds for the site (database, rolled back) ----


def info(conn, home, away, day):
    return conn.execute("""
        SELECT kickoff, avg_home, avg_draw, avg_away FROM fixture_info
        WHERE home_team_id = %s AND away_team_id = %s AND match_date = %s
    """, (home, away, day)).fetchall()


def test_fixture_info_is_saved_then_refreshed(conn):
    home, away = two_teams(conn)
    day = date.today() + timedelta(days=30)
    match = pd.DataFrame([{"Date": day, "Time": "15:00", "home_team_id": home, "away_team_id": away,
                           "AvgH": 2.10, "AvgD": 3.40, "AvgA": 3.50}])
    save_fixture_info(conn, match)
    # The match moves to 17:30 and the home price shortens; this file has no draw price
    match.loc[0, "Time"], match.loc[0, "AvgH"], match.loc[0, "AvgD"] = "17:30", 1.95, None
    save_fixture_info(conn, match)
    rows = info(conn, home, away, day)
    assert len(rows) == 1
    kickoff, avg_home, avg_draw, avg_away = rows[0]
    assert pd.Timestamp(kickoff) == kickoff_utc(match)[0]
    assert (float(avg_home), float(avg_draw), float(avg_away)) == (1.95, 3.40, 3.50)


def test_missing_time_and_odds_are_stored_empty(conn):
    home, away = two_teams(conn)
    day = date.today() + timedelta(days=31)
    save_fixture_info(conn, pd.DataFrame([{"Date": day, "Time": None, "home_team_id": home,
                                           "away_team_id": away}]))
    assert info(conn, home, away, day) == [(None, None, None, None)]

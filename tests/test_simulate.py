"""The season simulation's play-off places (no database needed)."""
from src.simulate import counts_playoffs, last_playoff_place


def test_play_off_places_by_season():
    assert last_playoff_place("2526") == 6
    assert last_playoff_place("2627") == 8   # 3rd to 8th from 2026/27
    assert last_playoff_place("2728") == 8


def test_a_run_is_told_by_what_its_chances_add_up_to():
    assert counts_playoffs(6.0002, "2627")        # rounding in the saved chances
    assert not counts_playoffs(3.9998, "2627")    # counted 3rd to 6th
    assert counts_playoffs(4, "2526")
    assert counts_playoffs(None, "2627")          # no Championship in the run
    assert counts_playoffs(float("nan"), "2627")

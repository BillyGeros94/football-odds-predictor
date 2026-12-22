"""The job reports: what is said, and that they can never stop the workflow."""
import io
import json

from src import report

SUMMARY = {"matches_scored": 144, "log_loss": {"model": 1.0713, "market_prematch": 1.0595, "market_closing": 1.0556}}


def test_a_good_update_reports_its_time_matches_and_scores():
    job, *metrics = report.events("update", "success", 61.2, SUMMARY)
    assert job == {"kind": "job", "name": "update", "ok": True, "ms": 61200, "n": 144}
    assert [m["val"] for m in metrics] == [1.0713, 1.0595, 1.0556]


def test_a_failed_update_says_where_and_sends_no_scores():
    assert report.events("update", "failure", 5, SUMMARY, "Run all tests") == [
        {"kind": "job", "name": "update", "ok": False, "ms": 5000, "text": "stopped at: Run all tests"}]
    assert report.events("update", "cancelled")[0]["text"] == "cancelled"


def test_missing_scores_are_left_out():
    assert len(report.events("update", "success", 1, {"matches_scored": 0, "log_loss": {"model": None}})) == 1


def test_a_network_problem_is_printed_not_raised(capsys):
    def broken(*args, **kwargs):
        raise OSError("no network")
    assert report.send({"kind": "job"}, "key", broken) is False
    assert report.failed_step({"GITHUB_REPOSITORY": "a/b", "GITHUB_RUN_ID": "1", "GH_TOKEN": "x"}, broken) == ""
    assert "key" not in capsys.readouterr().out


def test_the_failed_step_is_read_from_github():
    jobs = {"jobs": [{"steps": [{"name": "Install", "conclusion": "success"}, {"name": "Load new matches", "conclusion": "failure"}]}]}
    assert report.failed_step({"GITHUB_REPOSITORY": "a/b", "GITHUB_RUN_ID": "1", "GH_TOKEN": "x"},
                              lambda *a, **k: io.StringIO(json.dumps(jobs))) == "Load new matches"


def test_without_the_key_nothing_is_sent(monkeypatch):
    monkeypatch.setattr(report, "send", lambda *a: (_ for _ in ()).throw(AssertionError("sent")))
    report.main(["update", "success"], {})

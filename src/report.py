"""Tell the private analytics how a scheduled job went, so a missed or failed run is noticed.

Standard library only: it also runs in the check job, which installs nothing.
It never fails the workflow, and without ANALYTICS_TOKEN it does nothing.

Run:
    python -m src.report "hourly check" success
    python -m src.report update success
"""
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

EVENT_URL = "https://site-analytics.billymatrix7.workers.dev/event"
SUMMARY_PATH = Path("results/live_record.json")
# the live record's numbers, under the names the dashboard shows
METRICS = {"model": "Log loss · model", "market_prematch": "Log loss · bookmakers, same moment",
           "market_closing": "Log loss · bookmakers, closing"}


def send(body, token, opener=urllib.request.urlopen):
    """Post one event. Problems are printed, never raised."""
    request = urllib.request.Request(EVENT_URL, data=json.dumps({"app": "footy", **body}).encode(), method="POST", headers={
        "Authorization": f"Bearer {token}", "Content-Type": "application/json", "User-Agent": "football-odds-predictor"})
    try:
        with opener(request, timeout=15):
            return True
    except Exception as error:
        print("Analytics not told:", type(error).__name__, getattr(error, "code", ""))
        return False


def failed_step(environ, opener=urllib.request.urlopen):
    """The name of the step this run failed at, or "" if GitHub does not say."""
    try:
        url = f"https://api.github.com/repos/{environ['GITHUB_REPOSITORY']}/actions/runs/{environ['GITHUB_RUN_ID']}/jobs"
        request = urllib.request.Request(url, headers={"Authorization": f"Bearer {environ['GH_TOKEN']}", "User-Agent": "football-odds-predictor"})
        with opener(request, timeout=15) as response:
            jobs = json.load(response)["jobs"]
        return next((s["name"] for job in jobs for s in job.get("steps", []) if s.get("conclusion") == "failure"), "")
    except Exception as error:
        print("Failed step not found:", type(error).__name__)
        return ""


def events(name, status, seconds=None, summary=None, step=""):
    """The events for one job: how it ended and, after a good update, the live record's numbers."""
    ok = status == "success"
    job = {"kind": "job", "name": name, "ok": ok}
    if seconds is not None:
        job["ms"] = round(seconds * 1000)
    if not ok:
        job["text"] = f"stopped at: {step}" if step else status
    out = [job]
    if ok and summary:
        job["n"] = summary.get("matches_scored")
        out += [{"kind": "metric", "name": label, "val": summary["log_loss"][key]}
                for key, label in METRICS.items() if isinstance(summary.get("log_loss", {}).get(key), (int, float))]
    return out


def main(argv=None, environ=os.environ):
    name, status = argv or sys.argv[1:3]
    token = environ.get("ANALYTICS_TOKEN")
    if not token:
        print("No ANALYTICS_TOKEN: nothing sent")
        return
    started = environ.get("JOB_STARTED", "")
    seconds = time.time() - int(started) if started.isdigit() else None
    summary = None
    if name == "update" and SUMMARY_PATH.exists():
        summary = json.loads(SUMMARY_PATH.read_text(encoding="utf-8"))
    step = failed_step(environ) if status != "success" else ""
    sent = sum(send(event, token) for event in events(name, status, seconds, summary, step))
    print(f"Analytics told: {sent} event(s)")


if __name__ == "__main__":
    main()

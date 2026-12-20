"""Find a crest for every team and a logo for both leagues, and save their links to data/logos.csv.

The images come from TheSportsDB (free API key "123"); the site links to them and
none are stored in this repository. Club crests and league logos belong to the
clubs and leagues and are shown only to identify them.

football-data spells teams its own way ("Man United", "Nott'm Forest"), so
SEARCH_NAMES gives the full name to search for. Every answer is checked to be a
football club in England or Wales before it is kept.

The workflow runs it after loading results, so a promoted team gets its crest with
its first match. By default only teams without a link are looked up (usually none,
so no API calls); --all looks every team up again.
    python -m src.logos
    python -m src.logos --all
"""
import csv
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

from src.db import read_sql
from src.history import load_archive

API = "https://www.thesportsdb.com/api/v1/json/123"
OUT = Path("data/logos.csv")
LEAGUE_IDS = {"E0": 4328, "E1": 4329}   # English Premier League, English League Championship

# football-data name → the club's name at TheSportsDB (teams not listed are searched as they are)
SEARCH_NAMES = {
    "Birmingham": "Birmingham City", "Blackburn": "Blackburn Rovers", "Bolton": "Bolton Wanderers",
    "Brighton": "Brighton and Hove Albion", "Cardiff": "Cardiff City",
    "Charlton": "Charlton Athletic", "Coventry": "Coventry City", "Derby": "Derby County",
    "Hull": "Hull City", "Ipswich": "Ipswich Town", "Leeds": "Leeds United", "Lincoln": "Lincoln City",
    "Man City": "Manchester City", "Man United": "Manchester United", "Newcastle": "Newcastle United",
    "Norwich": "Norwich City", "Preston": "Preston North End",
    "QPR": "Queens Park Rangers", "Stoke": "Stoke City", "Swansea": "Swansea City",
    "Tottenham": "Tottenham Hotspur", "West Brom": "West Bromwich Albion", "West Ham": "West Ham United",
    "Wolves": "Wolverhampton Wanderers", "Leicester": "Leicester City", "Oxford": "Oxford United",
    "Sheffield Weds": "Sheffield Wednesday", "Luton": "Luton Town", "Plymouth": "Plymouth Argyle",
    "Huddersfield": "Huddersfield Town", "Rotherham": "Rotherham United", "Wigan": "Wigan Athletic",
    "Barnsley": "Barnsley", "Peterboro": "Peterborough United", "Wycombe": "Wycombe Wanderers",
    "Burton": "Burton Albion", "Milton Keynes Dons": "Milton Keynes Dons", "Reading": "Reading",
    "Blackpool": "Blackpool", "Wrexham": "Wrexham",
    # only in the results before 2015/16 (src/history.py)
    "Bradford": "Bradford City", "Colchester": "Colchester United", "Crewe": "Crewe Alexandra",
    "Doncaster": "Doncaster Rovers", "Grimsby": "Grimsby Town", "Oldham": "Oldham Athletic",
    "Scunthorpe": "Scunthorpe United", "Southend": "Southend United", "Stockport": "Stockport County",
    "Swindon": "Swindon Town", "Tranmere": "Tranmere Rovers", "Yeovil": "Yeovil Town",
    "Wimbledon": "AFC Wimbledon",   # founded by the club's fans in 2002 to carry it on
}


# Teams whose name search returns another sport's club first: looked up by TheSportsDB's ID instead
TEAM_IDS = {"Nott'm Forest": 133720}


def get(path, attempts=4):
    """One API call. The free key allows about 30 a minute, so wait between calls,
    and after "429 Too Many Requests" wait a minute and try again."""
    req = urllib.request.Request(f"{API}/{path}", headers={"User-Agent": "football-odds-predictor"})
    for attempt in range(attempts):
        time.sleep(3)
        try:
            with urllib.request.urlopen(req, timeout=30) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code != 429 or attempt == attempts - 1:
                raise
            time.sleep(60)


def find_crest(name):
    """The crest link for one team, or None if no English or Welsh football club matches."""
    if name in TEAM_IDS:
        teams = get(f"lookupteam.php?id={TEAM_IDS[name]}").get("teams") or []
        search = None
    else:
        search = SEARCH_NAMES.get(name, name)
        teams = get(f"searchteams.php?t={urllib.parse.quote(search)}").get("teams") or []
    for team in teams:
        if (team.get("strSport") == "Soccer" and team.get("strCountry") in ("England", "Wales")
                and (search is None or team.get("strTeam", "").lower() == search.lower())
                and team.get("strBadge")):
            return team["strBadge"]
    return None


def read_existing():
    """The links already saved, as {(kind, name): url}."""
    if not OUT.exists():
        return {}
    with OUT.open(encoding="utf-8") as f:
        return {(row["kind"], row["name"]): row["url"] for row in csv.DictReader(f)}


def main(everything=False):
    links = {} if everything else read_existing()

    for code, league_id in LEAGUE_IDS.items():
        if ("league", code) not in links:
            league = get(f"lookupleague.php?id={league_id}")["leagues"][0]
            links[("league", code)] = league["strBadge"]

    names = read_sql("SELECT name FROM teams ORDER BY name")["name"].tolist()
    if everything:   # the clubs of the older results too; their links are already in the file otherwise
        names = sorted(set(names) | set(load_archive()["home"]))
    new = [name for name in names if ("team", name) not in links]
    missing = []
    for name in new:
        url = find_crest(name)
        if url:
            links[("team", name)] = url
        else:
            missing.append(name)

    # Leagues first, then teams by name, so the file only changes where a link changes
    rows = sorted(links.items(), key=lambda item: (item[0][0] != "league", item[0][1]))
    with OUT.open("w", newline="\n", encoding="utf-8") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["kind", "name", "url"])
        writer.writerows([kind, name, url] for (kind, name), url in rows)
    print(f"Looked up {len(new)} new team(s); {len(rows)} links in {OUT}")
    if missing:
        # "::warning::" shows as a yellow note on the GitHub Actions run
        print(f"::warning::No crest found for: {', '.join(missing)}. "
              "Add the club's full name to SEARCH_NAMES in src/logos.py.")


if __name__ == "__main__":
    main(everything="--all" in sys.argv)

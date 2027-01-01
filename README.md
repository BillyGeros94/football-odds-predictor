# Football Odds

Win, draw and loss chances for every Premier League and Championship match, published before kick-off and scored in public against the bookmakers.

**[Open the site → footy.vasilisgerontatis.com](https://footy.vasilisgerontatis.com)**

![The match page: Chelsea 40%, draw 27%, Aston Villa 33%](docs/match.png)

The question behind it: **how close can a model get to the bookmakers using only results and shots on target?** On 3,986 matches it had never seen, it closes 74% of the gap between a naive forecast and the closing odds. It does not beat the market, and the site says so.

## The final test

Every choice was made on the 2019/20 to 2021/22 seasons. The test then ran **once**, on 2022/23 to 8 November 2026, with each season predicted from earlier seasons only. It is never rerun.

| Forecast | Log loss | Brier score | Calibration error |
|---|---:|---:|---:|
| Bookmakers' closing odds | **1.0054** | **0.6019** | 0.0092 |
| Logistic regression | 1.0219 | 0.6129 | 0.0088 |
| **The model: average of logistic and boosting** | 1.0229 | 0.6134 | 0.0096 |
| Gradient boosting | 1.0270 | 0.6156 | 0.0092 |
| Baseline: how often home sides, draws and away sides win | 1.0733 | 0.6494 | – |

Lower is better. Calibration error is the average gap between the chance given and how often it happened.

- **Its chances can be taken at face value.** When it says 60%, the result happens about 60% of the time, as reliably as the bookmakers' odds.
- **The average was kept although logistic regression alone came out slightly ahead.** It had been chosen on the tuning seasons (1.0271 against 1.0292). Switching after seeing the final test would defeat the test.

![Chances given against how often they happened](results/calibration_final.png)

## The live record

Since November 2026 every prediction is committed to [`predictions/`](predictions/) before kick-off, so the public Git history shows when it was made. After the match it is scored against the bookmakers on the same games, both at the odds available before the match and at the closing odds.

The [Record page](https://footy.vasilisgerontatis.com/record/) has the current figures. By 14 December 2026, 122 matches had been scored, with the model behind the market (log loss 1.0936, against 1.0763 at closing odds), as the final test suggests it should be. That is still too few matches to say more.

## How it works

```mermaid
flowchart LR
    A[Results, shots, odds<br/>football-data.co.uk] --> B[(PostgreSQL)]
    B --> C[Elo ratings]
    B --> D[Last five matches<br/>SQL window functions]
    C --> E[Two models,<br/>averaged]
    D --> E
    E --> F[Predictions and<br/>season simulation]
    F --> G[JSON files]
    G --> H[The site<br/>Cloudflare Pages]
    F --> I[Scored against<br/>the bookmakers]
    I --> G
```

Every hour a GitHub Actions workflow asks football-data whether anything has changed, and runs the whole chain only if it has. The site itself has no database and no server to keep running: it reads JSON files that each run writes.

1. **Data.** Over 10,500 matches since 2015/16. Loading twice is safe, and a result the source corrects later is corrected here too.
2. **Ratings.** One Elo number per team, on one scale for both leagues, so promoted and relegated clubs carry their strength with them. Bigger wins move it more, and each summer it moves 40% of the way back to its league's average.
3. **Form.** Shots on target, for and against, over the previous five matches. The SQL window ends one match before, so a match never sees its own result.
4. **Models.** Logistic regression and gradient boosting on those five numbers, averaged. Bookmakers' odds are never an input, only the benchmark.
5. **Season chances.** The remaining fixtures are played out 10,000 times for title, promotion, play-off and relegation chances.

Results from 1993/94 to 2014/15 appear in the clubs' histories and in "On this day". The model never sees them.

## What made a difference

Measured on the tuning seasons:

| Step | Log loss |
|---|---:|
| Logistic regression on plain Elo | 1.0348 |
| Size of the win, and the summer pull-back | 1.0309 |
| Shots on target added | 1.0293 |
| Gradient boosting, held to few and shallow trees (1.0528 untuned) | 1.0292 |
| **Average of the two models** | **1.0271** |

- **Shots on target beat goals.** They show how often a team creates real chances. Adding recent goals made the model slightly worse.
- **How ratings move matters more than fine settings.** Changing the home advantage moved log loss by less than 0.0002.
- **More inputs did not help.** Using every feature was worse than these five.

The exploration behind these choices, including how home advantage disappeared in the Premier League without crowds in 2020/21, is in [notebooks/exploration.ipynb](notebooks/exploration.ipynb).

## Limits

- **The live comparison favours the market.** A prediction can be made up to four days before kick-off, while closing odds include late team news. The pre-match odds are the fairer comparison.
- **No line-ups, injuries or expected goals.** The model knows results, shots on target and ratings.
- **A match is missed** only if its fixture is published too close to kick-off for the hourly check.
- **The simulation** keeps ratings and form as they are now, breaks ties on points by current goal difference and leaves out points deductions.

## Run it

Python 3.13 and a PostgreSQL database; a free [Neon](https://neon.tech) one is enough.

```bash
python -m venv .venv
.venv\Scripts\Activate.ps1      # Windows; elsewhere: source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env            # then set DATABASE_URL

python -m src.db                # tables and views
python -m src.download          # this season and the fixtures; put earlier seasons' files in data/raw/
python -m src.ingest
python -m src.elo
python -m src.predict
python -m src.simulate
python -m src.export_site       # writes web/data/
python -m http.server 8000 -d web
python -m pytest                # some tests need the database
```

`python -m src.evaluate` repeats the backtest against the market. The workflow needs the connection string as a repository secret called `DATABASE_URL`.

## What is where

| Folder | Contents |
|---|---|
| `src/` | The pipeline: download, load, rate, predict, score, simulate, export |
| `sql/` | Tables and views, including the form features |
| `web/`, `functions/` | The site: plain HTML, CSS and JavaScript, and its link previews |
| `predictions/` | Every published prediction |
| `results/` | The final test, the calibration charts and the live record |
| `archive/` | Results from 1993/94 to 2014/15, for display only |
| `data/logos.csv` | Links to the club crests and league logos |
| `tests/` | Code and database tests, run before anything is published |

## Licence and data

The code is under the [MIT License](LICENSE). Results and odds come from [football-data.co.uk](https://www.football-data.co.uk). Crests and league logos belong to the clubs and leagues, are linked from [TheSportsDB](https://www.thesportsdb.com) and are shown only to identify them. This is a personal, non-commercial project.

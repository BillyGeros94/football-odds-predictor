-- Kick-off time and the bookmakers' average pre-match odds for each upcoming match, refreshed
-- from fixtures.csv on every run (times can move and odds change until kick-off). The site shows
-- them; they are never a model input. Kept apart from predictions, so the timestamped record of
-- what the model said is never touched.
CREATE TABLE IF NOT EXISTS fixture_info (
    match_date   DATE NOT NULL,
    home_team_id INTEGER NOT NULL REFERENCES teams(team_id),
    away_team_id INTEGER NOT NULL REFERENCES teams(team_id),
    kickoff      TIMESTAMPTZ,          -- UTC; NULL when the file gives no usable time
    avg_home     NUMERIC(6,2),
    avg_draw     NUMERIC(6,2),
    avg_away     NUMERIC(6,2),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (match_date, home_team_id, away_team_id)
);

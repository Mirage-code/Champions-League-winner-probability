-- ============================================================
-- UCL 2025/26 Monte Carlo Analysis
-- Schema & Seed Data
-- Author: Data Analysis Portfolio Project
-- ============================================================

CREATE TABLE IF NOT EXISTS teams (
    team_id     TEXT PRIMARY KEY,
    full_name   TEXT NOT NULL,
    country     TEXT NOT NULL,
    league      TEXT NOT NULL,
    ucl_titles  INTEGER DEFAULT 0,
    strength    REAL NOT NULL   -- normalised form rating 0-1
);

CREATE TABLE IF NOT EXISTS semifinal_legs (
    match_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    semifinal_no    INTEGER NOT NULL,
    leg             INTEGER NOT NULL,   -- 1 or 2
    home_team_id    TEXT NOT NULL REFERENCES teams(team_id),
    away_team_id    TEXT NOT NULL REFERENCES teams(team_id),
    home_goals      INTEGER,
    away_goals      INTEGER,
    match_date      TEXT,
    venue           TEXT
);

CREATE TABLE IF NOT EXISTS odds (
    odds_id         INTEGER PRIMARY KEY AUTOINCREMENT,
    semifinal_no    INTEGER NOT NULL,
    leg             INTEGER NOT NULL,
    home_win_prob   REAL NOT NULL,
    draw_prob       REAL NOT NULL,
    away_win_prob   REAL NOT NULL,
    source          TEXT DEFAULT 'composite_bookmaker',
    recorded_at     TEXT DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS simulation_runs (
    run_id          INTEGER PRIMARY KEY AUTOINCREMENT,
    n_simulations   INTEGER NOT NULL,
    ran_at          TEXT DEFAULT (datetime('now')),
    model_version   TEXT DEFAULT 'v1.0'
);

CREATE TABLE IF NOT EXISTS simulation_results (
    result_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id          INTEGER REFERENCES simulation_runs(run_id),
    team_id         TEXT NOT NULL REFERENCES teams(team_id),
    win_count       INTEGER NOT NULL,
    win_probability REAL NOT NULL,
    finalist_count  INTEGER NOT NULL,
    finalist_prob   REAL NOT NULL
);

CREATE TABLE IF NOT EXISTS finals_pairings (
    pairing_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id          INTEGER REFERENCES simulation_runs(run_id),
    team_a_id       TEXT NOT NULL,
    team_b_id       TEXT NOT NULL,
    pairing_count   INTEGER NOT NULL,
    pairing_prob    REAL NOT NULL
);

-- ============================================================
-- SEED DATA
-- ============================================================

INSERT OR REPLACE INTO teams VALUES
    ('PSG', 'Paris Saint-Germain', 'France',  'Ligue 1',      0, 0.72),
    ('BMU', 'Bayern Munich',       'Germany', 'Bundesliga',   6, 0.68),
    ('ARS', 'Arsenal FC',          'England', 'Premier League', 0, 0.62),
    ('ATM', 'Atletico Madrid',     'Spain',   'La Liga',      0, 0.58);

-- Semi-final 1st leg results
INSERT OR REPLACE INTO semifinal_legs
    (semifinal_no, leg, home_team_id, away_team_id, home_goals, away_goals, match_date, venue)
VALUES
    (1, 1, 'PSG', 'BMU', 5, 4, '2026-04-29', 'Parc des Princes'),
    (2, 1, 'ATM', 'ARS', 1, 1, '2026-04-30', 'Estadio Metropolitano'),
    (1, 2, 'BMU', 'PSG', NULL, NULL, '2026-05-06', 'Allianz Arena'),
    (2, 2, 'ARS', 'ATM', NULL, NULL, '2026-05-07', 'Emirates Stadium');

-- Live odds for 2nd legs
INSERT OR REPLACE INTO odds
    (semifinal_no, leg, home_win_prob, draw_prob, away_win_prob)
VALUES
    (1, 2, 0.568, 0.190, 0.242),   -- Bayern home vs PSG
    (2, 2, 0.583, 0.240, 0.177);   -- Arsenal home vs Atletico

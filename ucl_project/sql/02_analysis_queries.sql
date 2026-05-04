-- ============================================================
-- UCL Monte Carlo — Analytical SQL Queries
-- Run after simulation_results are populated by Python
-- ============================================================

-- Q1: Latest simulation summary with rank
SELECT
    t.full_name,
    t.country,
    t.league,
    t.strength,
    sr.win_probability,
    sr.finalist_prob,
    ROUND(sr.win_count * 1.0 / s.n_simulations * 100, 2) AS win_pct,
    RANK() OVER (ORDER BY sr.win_probability DESC) AS win_rank
FROM simulation_results sr
JOIN teams t ON sr.team_id = t.team_id
JOIN simulation_runs s ON sr.run_id = s.run_id
WHERE sr.run_id = (SELECT MAX(run_id) FROM simulation_runs)
ORDER BY sr.win_probability DESC;

-- Q2: Aggregate score analysis per semi-final
SELECT
    sf.semifinal_no,
    ht.full_name AS home_team,
    at.full_name AS away_team,
    sf.home_goals,
    sf.away_goals,
    CASE
        WHEN sf.home_goals > sf.away_goals THEN ht.full_name
        WHEN sf.away_goals > sf.home_goals THEN at.full_name
        ELSE 'Level'
    END AS leg1_leader,
    ABS(sf.home_goals - sf.away_goals) AS goal_diff,
    sf.venue,
    sf.match_date
FROM semifinal_legs sf
JOIN teams ht ON sf.home_team_id = ht.team_id
JOIN teams at ON sf.away_team_id = at.team_id
WHERE sf.leg = 1;

-- Q3: Win probability vs strength rating correlation
SELECT
    t.team_id,
    t.full_name,
    t.strength                              AS model_strength,
    ROUND(sr.win_probability * 100, 1)      AS sim_win_pct,
    ROUND(sr.finalist_prob * 100, 1)        AS sim_finalist_pct,
    ROUND(
        (sr.win_probability - (t.strength / 2.0)) * 100, 2
    )                                       AS strength_vs_sim_delta
FROM simulation_results sr
JOIN teams t ON sr.team_id = t.team_id
WHERE sr.run_id = (SELECT MAX(run_id) FROM simulation_runs)
ORDER BY sr.win_probability DESC;

-- Q4: Finals pairings frequency
SELECT
    ta.full_name AS team_a,
    tb.full_name AS team_b,
    fp.pairing_count,
    ROUND(fp.pairing_prob * 100, 1) AS probability_pct
FROM finals_pairings fp
JOIN teams ta ON fp.team_a_id = ta.team_id
JOIN teams tb ON fp.team_b_id = tb.team_id
WHERE fp.run_id = (SELECT MAX(run_id) FROM simulation_runs)
ORDER BY fp.pairing_prob DESC;

-- Q5: Historical simulation run comparison (if multiple runs)
SELECT
    s.run_id,
    s.n_simulations,
    s.ran_at,
    t.full_name,
    ROUND(sr.win_probability * 100, 2) AS win_pct
FROM simulation_results sr
JOIN simulation_runs s ON sr.run_id = s.run_id
JOIN teams t ON sr.team_id = t.team_id
ORDER BY s.run_id, sr.win_probability DESC;

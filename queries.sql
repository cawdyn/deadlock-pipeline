# Win rate per hero

-- ============================================================
-- deadlock-pipeline: analysis queries on hero_stats
-- ============================================================
 
 
-- 1. Date range of collected data (number of days, inclusive)
SELECT
    MIN(match_date) AS first_day,
    MAX(match_date) AS last_day,
    MAX(match_date) - MIN(match_date) + 1 AS days
FROM hero_stats;
 
 
-- 2. Sanity check: what does matches_per_bucket count?
--    Sum of matches_played across all heroes equals matches_per_bucket,
--    so matches_per_bucket counts hero slots (12 per game), not games.
SELECT
    match_date,
    SUM(matches_played) AS total_hero_slots,
    MAX(matches_per_bucket) AS matches_per_bucket
FROM hero_stats
WHERE match_date = '2026-11-30'
GROUP BY match_date;
 
 
-- 3. Most played heroes (excluding today's partial day)
SELECT
    hero_stats.hero_id,
    heroes.hero_name,
    SUM(matches_played) AS total_matches
FROM hero_stats
LEFT JOIN heroes ON heroes.hero_id = hero_stats.hero_id
WHERE match_date < CURRENT_DATE
GROUP BY hero_stats.hero_id, heroes.hero_name
ORDER BY total_matches DESC;
 
 
-- 4. Win rate per hero
SELECT
    heroes.hero_name,
    SUM(matches_played) AS matches,
    ROUND(100.0 * SUM(wins) / SUM(matches_played), 2) AS win_rate_pct
FROM hero_stats
LEFT JOIN heroes ON heroes.hero_id = hero_stats.hero_id
GROUP BY hero_stats.hero_id, heroes.hero_name
ORDER BY win_rate_pct DESC;
 
 
-- 5. Pick rate per hero (% of games the hero appears in)
--    games = matches_per_bucket / 12, so pick rate = 12 * picks / slots.
--    Note: heroes released partway through the window (e.g. Baba)
--    look lower here because days before release still count.
SELECT
    hero_stats.hero_id,
    heroes.hero_name,
    ROUND(100.0 * 12 * SUM(matches_played) / SUM(matches_per_bucket), 2) AS pick_rate
FROM hero_stats
LEFT JOIN heroes ON heroes.hero_id = hero_stats.hero_id
GROUP BY hero_stats.hero_id, heroes.hero_name
ORDER BY pick_rate DESC;
 
 
-- 6. Weekly win rate for one hero
SELECT
    heroes.hero_name,
    DATE_TRUNC('week', match_date)::date AS week,
    ROUND(100.0 * SUM(wins) / SUM(matches_played), 2) AS win_rate
FROM hero_stats
LEFT JOIN heroes ON heroes.hero_id = hero_stats.hero_id
WHERE heroes.hero_name = 'Haze'
GROUP BY hero_stats.hero_id, heroes.hero_name, week
ORDER BY week;
 
 
-- 7. Biggest weekly movers: change in win rate vs the previous week
WITH weekly AS (
    SELECT
        heroes.hero_name,
        DATE_TRUNC('week', match_date)::date AS week,
        ROUND(100.0 * SUM(wins) / SUM(matches_played), 2) AS win_rate
    FROM hero_stats
    LEFT JOIN heroes ON heroes.hero_id = hero_stats.hero_id
    GROUP BY hero_stats.hero_id, heroes.hero_name, week
),
changes AS (
    SELECT
        hero_name,
        week,
        win_rate,
        win_rate - LAG(win_rate) OVER (PARTITION BY hero_name ORDER BY week) AS change
    FROM weekly
)
SELECT
    hero_name,
    week,
    win_rate,
    change
FROM changes
WHERE week = '2026-11-30'
ORDER BY ABS(change) DESC NULLS LAST;
 
 
-- 8. Daily win rate for one hero, with day-over-day change
--    Finding: Kelvin dropped ~4.8 points on 2026-11-30 and stayed down,
--    matching the 2026-11-29 patch that rebalanced Kelvin's Arctic Beam.
WITH daily AS (
    SELECT
        heroes.hero_name,
        match_date,
        ROUND(100.0 * SUM(wins) / SUM(matches_played), 2) AS win_rate
    FROM hero_stats
    LEFT JOIN heroes ON heroes.hero_id = hero_stats.hero_id
    WHERE match_date < CURRENT_DATE
    GROUP BY hero_stats.hero_id, heroes.hero_name, match_date
),
changes AS (
    SELECT
        hero_name,
        match_date,
        win_rate,
        win_rate - LAG(win_rate) OVER (PARTITION BY hero_name ORDER BY match_date) AS change
    FROM daily
)
SELECT
    hero_name,
    match_date,
    win_rate,
    change
FROM changes
WHERE hero_name = 'Kelvin'
ORDER BY match_date;
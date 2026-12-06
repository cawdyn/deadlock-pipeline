SELECT
    heroes.hero_name,
    SUM(matches_played) AS matches,
    ROUND(100.0 * SUM(wins) / SUM(matches_played), 2) AS win_rate_pct
FROM hero_stats
LEFT JOIN heroes on hero_stats.hero_id = heroes.hero_id
GROUP BY hero_stats.hero_id, heroes.hero_name
ORDER BY win_rate_pct DESC;
# deadlock-pipeline

A daily ETL pipeline that collects hero statistics for Valve's game **Deadlock** from the community [Deadlock API](https://deadlock-api.com) and stores them in PostgreSQL on a self-hosted home server.

## Summary

Every morning at 6:00 AM, a cron job runs a Python script that pulls per-hero, per-day stats (normal game mode) from the Deadlock API and loads them into a PostgreSQL table. Because the API keeps adding matches to recent days as they are processed, each run re-fetches the **last 3 days** and **upserts** them, so recent numbers are refreshed instead of duplicated or left stale. The table was backfilled with 30 days of history on the first run.

Stats are stored as **raw totals** (wins, matches, kills, damage, etc.) rather than precomputed rates, so rates like win rate or accuracy can be computed correctly in SQL at any level of aggregation.

The data will feed future analysis projects and my existing [Deadlock Coach](https://github.com/cawdyn/deadlock-coach) project.

## Architecture

```
Deadlock API ──► Python (requests) ──► PostgreSQL 17 (Docker)
                      ▲
          cron, daily at 6:00 AM
          on a home Ubuntu server
          (remote access via Tailscale)
```

- **Extract:** `requests` calls the hero stats endpoint with day buckets.
- **Transform:** converts Unix day buckets to dates and maps API fields to table columns.
- **Load:** `psycopg` upserts rows with `INSERT ... ON CONFLICT DO UPDATE`.

## Table: `hero_stats`

One row per **hero per day**. Primary key: `(hero_id, match_date)`.

| Column group | Type | Notes |
|---|---|---|
| `hero_id`, `match_date` | `int`, `date` | Composite primary key |
| `wins`, `losses`, `matches_played`, `matches_per_bucket` | `int` | Match counts |
| `total_*` (kills, deaths, damage, net worth, shots, etc.) | `bigint` | Several totals exceed 2.1 billion, the `int` limit |
| `updated_at` | `timestamptz` | When the row was last written |

Full definition: [`schema.sql`](schema.sql)

## Design Decisions

- **Upsert with a 3-day window:** recent days are still receiving matches, so each run refreshes them using `ON CONFLICT (hero_id, match_date) DO UPDATE`.
- **Composite primary key:** guarantees exactly one row per hero per day, so reruns are safe (idempotent).
- **Raw totals, not rates:** averaging percentages across days gives wrong answers; summing totals and dividing does not.
- **`BIGINT` for totals:** values like total net worth already exceed the 32-bit integer limit.
- **Secrets in `.env`:** the database URL is loaded with `python-dotenv` and never committed.

## How to Run

1. Clone the repo and enter it:
   ```bash
   git clone https://github.com/cawdyn/deadlock-pipeline.git
   cd deadlock-pipeline
   ```
2. Create and activate a virtual environment, then install dependencies:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
3. Create the table by running `schema.sql` against your PostgreSQL database.
4. Create a `.env` file in the project folder:
   ```
   DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/homelab
   ```
5. Run the pipeline:
   ```bash
   python pipeline.py
   ```
6. (Optional) Schedule it daily at 6:00 AM with cron:
   ```
   0 6 * * * cd /path/to/deadlock-pipeline && /path/to/deadlock-pipeline/.venv/bin/python pipeline.py >> /path/to/deadlock-pipeline/pipeline.log 2>&1
   ```

## Sample Query

Win rate per hero across all collected days:

```sql
SELECT
    heroes.hero_name,
    SUM(matches_played) AS matches,
    ROUND(100.0 * SUM(wins) / SUM(matches_played), 2) AS win_rate_pct
FROM hero_stats
LEFT JOIN heroes on hero_stats.hero_id = heroes.hero_id
GROUP BY hero_stats.hero_id, heroes.hero_name
ORDER BY win_rate_pct DESC;
```

## Future Work

- `heroes` lookup table to show hero names instead of IDs
- Dashboard (Streamlit or Grafana) for win rate and pick rate trends
- Player-level stats table to feed Deadlock Coach

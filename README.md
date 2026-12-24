# deadlock-pipeline

A daily ETL pipeline and dashboard for hero statistics in Valve's game **Deadlock**. It pulls data from the community [Deadlock API](https://deadlock-api.com), stores it in PostgreSQL on a home server, and shows win rates, pick rates and weekly changes in Streamlit.

**Stack:** Python, SQL, PostgreSQL 17, Docker, Streamlit, pandas, SQLAlchemy, cron, systemd, Ubuntu

<!-- Add a screenshot as docs/dashboard.png, then uncomment the next line.
![Hero Detail tab of the dashboard](docs/dashboard.png)
-->

## What it found

Kelvin's win rate fell from about 54% to 49% on November 30, 2026, and stayed down. The drop lines up with the November 29 patch, which rebalanced his Arctic Beam. Query 8 in [`queries.sql`](queries.sql) shows the day-by-day change.

## How it works

```
Deadlock API ──► pipeline.py ──► PostgreSQL 17 ──► Streamlit dashboard
                 (cron, 6 AM)       (Docker)        (systemd service)

                 all on a home Ubuntu server, reached over Tailscale
```

- **Extract:** `requests` gets per-hero, per-day stats for normal mode, plus the list of hero names.
- **Transform:** Unix timestamps become dates, and API fields are mapped to table columns.
- **Load:** `psycopg` upserts both tables in one transaction, so a failed run leaves no partial data.

On the server, a health check alerts me if a daily run doesn't finish. A nightly `pg_dump` keeps the last 7 days of backups. Both are set up in cron, not in this repo.

## Dashboard

| Tab | What it shows |
|---|---|
| All heroes | Matches, win rate and pick rate for every hero |
| Hero Detail | One hero's totals and a daily win-rate chart |
| Weekly Movers | The biggest win-rate changes in the last full week, compared with the week before |

Query results are cached for an hour, since the data only changes once a day.

## Data model

**`hero_stats`** has one row per hero per day, with primary key `(hero_id, match_date)`.

| Columns | Type | Notes |
|---|---|---|
| `hero_id`, `match_date` | `int`, `date` | Composite primary key |
| `wins`, `losses`, `matches_played` | `int` | Match counts for that hero |
| `matches_per_bucket` | `int` | Hero slots filled that day across all heroes (12 per game) |
| `total_*` | `bigint` | Kills, deaths, damage, net worth, shots and more |
| `updated_at` | `timestamptz` | When the row was last written |

**`heroes`** maps `hero_id` to `hero_name`. Full definitions are in [`schema.sql`](schema.sql).

## Design decisions

- **Re-fetch the last 3 days on every run.** The API keeps adding matches to recent days, so one fetch per day would leave stale numbers.
- **Upsert on `(hero_id, match_date)`.** Running the pipeline twice updates rows and never duplicates them.
- **Store totals, not rates.** Averaging daily percentages gives a 100-match day the same weight as a 10,000-match day. Rates are calculated in SQL as sum divided by sum.
- **Use `BIGINT` for totals.** Daily net worth already exceeds the 32-bit limit of about 2.1 billion.
- **Calculate pick rate from hero slots.** `matches_per_bucket` counts slots, not games. I checked this by comparing it with the sum of `matches_played` (query 2), so pick rate is `100 * 12 * picks / slots`.

## Run it yourself

You need Python 3.12 or newer and a PostgreSQL database.

1. Clone the repo and install the dependencies:
   ```bash
   git clone https://github.com/cawdyn/deadlock-pipeline.git
   cd deadlock-pipeline
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
2. Create a `.env` file with your database URL. It is gitignored.
   ```
   DATABASE_URL=postgresql://USER:PASSWORD@localhost:5432/homelab
   ```
3. Create the tables:
   ```bash
   psql "postgresql://USER:PASSWORD@localhost:5432/homelab" -f schema.sql
   ```
4. Load the data:
   ```bash
   python pipeline.py
   ```
   This loads the last 3 days. For more history, raise `timedelta(days=3)` in `pipeline.py` for the first run, then change it back.
5. Start the dashboard, then open http://localhost:8501:
   ```bash
   streamlit run dashboard/app.py
   ```
6. Optional: schedule a daily run with cron.
   ```
   0 6 * * * cd /path/to/deadlock-pipeline && .venv/bin/python pipeline.py >> pipeline.log 2>&1
   ```

## Example query

The biggest win-rate changes for one week, using a window function:

```sql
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
SELECT hero_name, win_rate, change
FROM changes
WHERE week = '2026-11-30'
ORDER BY ABS(change) DESC NULLS LAST;
```

[`queries.sql`](queries.sql) has all eight analysis queries.

## Known limits

- The current day is always partial, so its numbers move until the day is over.
- Heroes released partway through the data show a low pick rate, because the days before their release still count.

## Next steps

- Add a player-level stats table to feed [Deadlock Coach](https://github.com/cawdyn/Deadlock-Coach)

---

Not affiliated with Valve. Deadlock is a trademark of Valve Corporation.
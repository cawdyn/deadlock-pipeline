import os
import psycopg
import requests
from dotenv import load_dotenv
from datetime import datetime, timedelta, timezone

# 1. Load DATABASE_URL from .env 
load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")

# 2. start of the day, 3 days ago (UTC)
min_unix_timestamp = int((datetime.now(timezone.utc) - timedelta(days=3)).replace(hour=0, minute=0, second=0, microsecond=0).timestamp())

# 3. GET hero stats and names
stats_url = 'https://api.deadlock-api.com/v1/analytics/hero-stats'
names_url = 'https://api.deadlock-api.com/v1/assets/heroes'
params = {
    "bucket": "start_time_day",
    "game_mode": "normal",
    "min_unix_timestamp": min_unix_timestamp
}
stats_response = requests.get(stats_url, params=params)
stats_response.raise_for_status()
names_response = requests.get(names_url)
names_response.raise_for_status()
data = stats_response.json()
hero_names = {hero['id']: hero['name'] for hero in names_response.json()}

# 4. Convert data into rows for db table
rows = []
for row in data:
    match_date = datetime.fromtimestamp(row['bucket'], tz=timezone.utc).date()
    db_row = (row['hero_id'],
              match_date,
              row['wins'],
              row['losses'],
              row['matches'],
              row['matches_per_bucket'],
              row['total_kills'],
              row['total_deaths'],
              row['total_assists'],
              row['total_net_worth'],
              row['total_last_hits'],
              row['total_denies'],
              row['total_player_damage'],
              row['total_player_damage_taken'],
              row['total_boss_damage'],
              row['total_creep_damage'],
              row['total_neutral_damage'],
              row['total_max_health'],
              row['total_shots_hit'],
              row['total_shots_missed'],
              row['total_permanent_buffs'],
              row['permanent_buff_matches'],
              row['total_first_permanent_buff_time_s'],
              row['permanent_buff_timing_matches'],
              row['bucket_matches_since_first_day'])
    rows.append(db_row)


# 5. Connect with psycopg and run an INSERT ... ON CONFLICT upsert
#    for all rows (cursor.executemany)
stats_sql = """
INSERT INTO hero_stats (
hero_id, match_date, wins, losses, matches_played, matches_per_bucket, total_kills, total_deaths, total_assists, total_net_worth, total_last_hits,
total_denies, total_player_damage, total_player_damage_taken, total_boss_damage, total_creep_damage, total_neutral_damage, total_max_health, total_shots_hit, total_shots_missed,
total_permanent_buffs, permanent_buff_matches, total_first_permanent_buff_time_s, permanent_buff_timing_matches, bucket_matches_since_first_day
)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (hero_id, match_date) DO UPDATE SET
   wins = EXCLUDED.wins,
   losses = EXCLUDED.losses,
   matches_played = EXCLUDED.matches_played,
   matches_per_bucket = EXCLUDED.matches_per_bucket,
   total_kills = EXCLUDED.total_kills,
   total_deaths = EXCLUDED.total_deaths,
   total_assists = EXCLUDED.total_assists,
   total_net_worth = EXCLUDED.total_net_worth,
   total_last_hits = EXCLUDED.total_last_hits,
   total_denies = EXCLUDED.total_denies,
   total_player_damage = EXCLUDED.total_player_damage,
   total_player_damage_taken = EXCLUDED.total_player_damage_taken,
   total_boss_damage = EXCLUDED.total_boss_damage,
   total_creep_damage = EXCLUDED.total_creep_damage,
   total_neutral_damage = EXCLUDED.total_neutral_damage,
   total_max_health = EXCLUDED.total_max_health,
   total_shots_hit = EXCLUDED.total_shots_hit,
   total_shots_missed = EXCLUDED.total_shots_missed,
   total_permanent_buffs = EXCLUDED.total_permanent_buffs,
   permanent_buff_matches = EXCLUDED.permanent_buff_matches,
   total_first_permanent_buff_time_s = EXCLUDED.total_first_permanent_buff_time_s,
   permanent_buff_timing_matches = EXCLUDED.permanent_buff_timing_matches,
   bucket_matches_since_first_day = EXCLUDED.bucket_matches_since_first_day,
   updated_at = now()
"""
names_sql = """
INSERT INTO heroes (hero_id, hero_name)
VALUES (%s, %s)
ON CONFLICT (hero_id) DO UPDATE SET
   hero_name = EXCLUDED.hero_name
"""
with psycopg.connect(DATABASE_URL) as conn:
    with conn.cursor() as cur:
        cur.executemany(stats_sql, rows)
        cur.executemany(names_sql, [(hero_id, hero_names[hero_id]) for hero_id in hero_names])

# 6. Commit, print how many rows were written
print(f"Upserted {len(rows)} stats rows")
print(f"Upserted {len(hero_names)} hero names")
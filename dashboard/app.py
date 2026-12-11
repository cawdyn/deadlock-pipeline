import os
import pandas as pd
import sqlalchemy
import streamlit as st
from dotenv import load_dotenv

@st.cache_data(ttl=3600)
def get_win_rates():
    query = """
        SELECT
            heroes.hero_name,
            SUM(matches_played) AS matches,
            ROUND(100.0 * SUM(wins) / SUM(matches_played), 2) AS win_rate_pct,
            ROUND(100.0 * 12 * SUM(matches_played) / SUM(matches_per_bucket), 2) AS pick_rate
        FROM hero_stats
        LEFT JOIN heroes ON heroes.hero_id = hero_stats.hero_id
        GROUP BY hero_stats.hero_id, heroes.hero_name
        ORDER BY win_rate_pct DESC;
    """
    return pd.read_sql(query, engine)

@st.cache_data(ttl=3600)
def daily_win_rate_for_hero(hero):
    query = sqlalchemy.text("""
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
        WHERE hero_name = :hero
        ORDER BY match_date;
        """)
    return pd.read_sql(query, engine, params={"hero": hero})

@st.cache_data(ttl=3600)
def weekly_movers():
    query = """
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
        WHERE week = (date_trunc('week', CURRENT_DATE) - INTERVAL '7 days')::date
        ORDER BY ABS(change) DESC NULLS LAST;
    """
    return pd.read_sql(query, engine)

load_dotenv()
DATABASE_URL = os.getenv("DATABASE_URL")
DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)
engine = sqlalchemy.create_engine(DATABASE_URL)

st.set_page_config(layout="wide")
st.title("The Deadlock Dashboard")
st.write("These are the beginnings of the Deadlock Dashboard.")
tab1, tab2, tab3 = st.tabs(["All heroes", "Hero Detail", "Weekly Movers"])

with tab1:
    df = get_win_rates()
    st.dataframe(df, hide_index=True)

with tab2:
    hero = st.selectbox("Select a hero", df['hero_name'])
    hero_df = daily_win_rate_for_hero(hero)
    col1, col2, col3 = st.columns(3)
    st.line_chart(hero_df, x="match_date", y="win_rate")
    hero_row = df[df["hero_name"] == hero].iloc[0]
    col1.metric(label="Matches", value=f"{hero_row["matches"]:,}")
    col2.metric(label="Pick Rate %", value=f"{hero_row["pick_rate"]}%")
    col3.metric(label="Win Rate %", value=f"{hero_row["win_rate_pct"]}%")

with tab3:
    st.header("Win rate change vs previous week")
    movers_df = weekly_movers()
    st.dataframe(movers_df, hide_index=True)
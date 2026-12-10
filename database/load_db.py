"""
load_db.py

Program 3a of my web scraping capstone.

Imports every CSV into its own table in data/weather.db (SQLite):
  data/raw/world_weather_raw.csv       -> raw_world_weather
  data/raw/continent_weather_raw.csv   -> raw_continent_weather
  data/clean/world_weather_clean.csv   -> world_weather
  data/clean/cities_weather_clean.csv  -> cities_weather
  data/clean/continent_summary.csv     -> continent_summary

I keep the raw tables too so the dashboard can show before vs after cleaning.

Run from the project root (after clean_weather.py):
    python database/load_db.py
"""

import os
import sqlite3

import pandas as pd

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(PROJECT_ROOT, "data")
DB_PATH = os.path.join(DATA_DIR, "weather.db")

# csv file -> table name
TABLES = {
    os.path.join("raw", "world_weather_raw.csv"): "raw_world_weather",
    os.path.join("raw", "continent_weather_raw.csv"): "raw_continent_weather",
    os.path.join("clean", "world_weather_clean.csv"): "world_weather",
    os.path.join("clean", "cities_weather_clean.csv"): "cities_weather",
    os.path.join("clean", "continent_summary.csv"): "continent_summary",
}


def load_csv_to_table(conn, csv_path, table):
    df = pd.read_csv(csv_path)
    # replace = I can rerun this any time after a new scrape without duplicating rows
    df.to_sql(table, conn, if_exists="replace", index=False)
    print(f"{table:<22} {len(df):>4} rows  <- {os.path.relpath(csv_path, PROJECT_ROOT)}")


def add_indexes(conn):
    # city_url is the key I join on, continent is what I filter on the most
    cur = conn.cursor()
    cur.execute("CREATE INDEX IF NOT EXISTS idx_cities_url ON cities_weather(city_url)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_cities_continent ON cities_weather(continent)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_world_url ON world_weather(city_url)")
    conn.commit()


def main():
    with sqlite3.connect(DB_PATH) as conn:
        for rel_path, table in TABLES.items():
            csv_path = os.path.join(DATA_DIR, rel_path)
            if not os.path.exists(csv_path):
                print(f"missing {csv_path} - run the scraper and cleaning first")
                continue
            load_csv_to_table(conn, csv_path, table)
        add_indexes(conn)

        # quick check that everything landed
        cur = conn.cursor()
        cur.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        print("\ntables in", os.path.relpath(DB_PATH, PROJECT_ROOT), "->", [r[0] for r in cur.fetchall()])


if __name__ == "__main__":
    main()

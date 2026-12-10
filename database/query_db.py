"""
query_db.py

Program 3b of my web scraping capstone: a small command line program to
query data/weather.db.

Examples (run from the project root):
    python database/query_db.py                      # menu
    python database/query_db.py summary              # continent summary
    python database/query_db.py hottest 10           # 10 hottest cities
    python database/query_db.py coldest 5
    python database/query_db.py continent Europe     # cities in one continent
    python database/query_db.py country Brazil       # cities in one country
    python database/query_db.py conditions           # sky conditions by continent
    python database/query_db.py compare              # big cities vs continent average
    python database/query_db.py cleaning             # raw vs clean, side by side
"""

import os
import sqlite3
import sys

import pandas as pd

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(PROJECT_ROOT, "data", "weather.db")


def run(conn, sql, params=()):
    """Run a query and print it as a table."""
    df = pd.read_sql_query(sql, conn, params=params)
    if df.empty:
        print("No results.")
    else:
        print(df.to_string(index=False, na_rep="-"))
    return df


def continent_summary(conn, _arg=None):
    print("\nContinent summary (°C)\n")
    run(conn, "SELECT * FROM continent_summary ORDER BY avg_temp_c DESC")


def hottest(conn, arg=None, coldest=False):
    limit = int(arg) if arg and arg.isdigit() else 10
    order = "ASC" if coldest else "DESC"
    print(f"\n{limit} {'coldest' if coldest else 'hottest'} cities right now\n")
    run(conn, f"""
        SELECT city_name AS city, country_name AS country, continent,
               temp_c, temp_f, sky, feels
        FROM cities_weather
        WHERE temp_c IS NOT NULL
        ORDER BY temp_c {order}
        LIMIT ?""", (limit,))


def coldest(conn, arg=None):
    hottest(conn, arg, coldest=True)


def by_continent(conn, arg=None):
    if not arg:
        print("Usage: continent <name>  e.g. continent Europe")
        return
    print(f"\nCities in {arg}\n")
    run(conn, """
        SELECT city_name AS city, country_name AS country, temp_c, sky_group,
               wind_mph, local_time_24h AS local_time
        FROM cities_weather
        WHERE continent LIKE ?
        ORDER BY temp_c DESC""", (f"%{arg}%",))


def by_country(conn, arg=None):
    if not arg:
        print("Usage: country <name>  e.g. country Brazil")
        return
    print(f"\nCities in {arg}\n")
    run(conn, """
        SELECT city_name AS city, city_region AS region, temp_c, temp_f, sky, feels,
               wind_mph, wind_direction
        FROM cities_weather
        WHERE country_name LIKE ?
        ORDER BY temp_c DESC""", (f"%{arg}%",))


def conditions(conn, _arg=None):
    print("\nHow many cities have each kind of sky, by continent\n")
    run(conn, """
        SELECT continent, sky_group, COUNT(*) AS cities,
               ROUND(AVG(temp_c), 1) AS avg_temp_c
        FROM cities_weather
        GROUP BY continent, sky_group
        ORDER BY continent, cities DESC""")


def compare(conn, _arg=None):
    # JOIN: the big cities from the main page vs their continent's average
    print("\nBig cities (main world page) vs their continent average - top 15 above average\n")
    run(conn, """
        SELECT w.city_name AS city, w.country_name AS country, w.continent,
               w.temp_c, s.avg_temp_c AS continent_avg_c,
               ROUND(w.temp_c - s.avg_temp_c, 1) AS diff_c
        FROM world_weather w
        JOIN continent_summary s ON w.continent = s.continent
        WHERE w.temp_c IS NOT NULL
        ORDER BY diff_c DESC
        LIMIT 15""")


def cleaning(conn, _arg=None):
    # JOIN raw vs clean on the city page url to show what cleaning changed
    print("\nRaw vs clean for a few cities (shows what the cleaning step changed)\n")
    run(conn, """
        SELECT r.city AS raw_city, c.city_name, c.city_region,
               r.temperature AS raw_temp, c.temp_c,
               r.condition AS raw_condition, c.sky, c.feels,
               r.wind AS raw_wind, c.wind_mph, c.wind_direction
        FROM raw_continent_weather r
        JOIN cities_weather c ON r.city_url = c.city_url
        WHERE r.city LIKE '%(%' OR r.wind LIKE '%Not available%' OR r.wind_direction IS NULL
        LIMIT 12""")
    print("\nRows dropped by cleaning (no weather reported)\n")
    run(conn, """
        SELECT r.city, r.country, r.continent
        FROM raw_continent_weather r
        LEFT JOIN cities_weather c ON r.city_url = c.city_url
        WHERE c.city_url IS NULL""")


COMMANDS = {
    "summary": (continent_summary, "continent averages"),
    "hottest": (hottest, "hottest cities [n]"),
    "coldest": (coldest, "coldest cities [n]"),
    "continent": (by_continent, "cities in a continent <name>"),
    "country": (by_country, "cities in a country <name>"),
    "conditions": (conditions, "sky conditions by continent"),
    "compare": (compare, "big cities vs continent average (JOIN)"),
    "cleaning": (cleaning, "raw vs clean data (JOIN)"),
}


def print_menu():
    print("\nCommands:")
    for name, (_, help_text) in COMMANDS.items():
        print(f"  {name:<11} {help_text}")
    print("  quit")


def main():
    if not os.path.exists(DB_PATH):
        print(f"Can't find {DB_PATH}. Run database/load_db.py first.")
        return

    with sqlite3.connect(DB_PATH) as conn:
        # one shot mode: python database/query_db.py hottest 5
        if len(sys.argv) > 1:
            cmd = sys.argv[1].lower()
            arg = " ".join(sys.argv[2:]) or None
            if cmd in COMMANDS:
                COMMANDS[cmd][0](conn, arg)
            else:
                print(f"Unknown command: {cmd}")
                print_menu()
            return

        # interactive mode
        print("Weather database - type a command")
        print_menu()
        while True:
            try:
                line = input("\n> ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if not line:
                continue
            if line.lower() in ("quit", "exit", "q"):
                break
            cmd, _, arg = line.partition(" ")
            if cmd.lower() in COMMANDS:
                COMMANDS[cmd.lower()][0](conn, arg.strip() or None)
            else:
                print_menu()


if __name__ == "__main__":
    main()

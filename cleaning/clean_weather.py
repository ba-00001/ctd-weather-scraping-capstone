"""
clean_weather.py

Program 2 of 4 for my web scraping capstone.

Loads the raw CSVs from data/raw/ into pandas, shows what the data looks like
before cleaning, fixes missing / duplicate / malformed values, adds a few
useful columns, shows the "after", and saves the clean CSVs to data/clean/.

Run from the project root (after scrape_weather.py):
    python cleaning/clean_weather.py
"""

import os
import re

import numpy as np
import pandas as pd

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(PROJECT_ROOT, "data", "raw")
CLEAN_DIR = os.path.join(PROJECT_ROOT, "data", "clean")

# words the site uses at the end of a condition to say how it feels
# ("Sunny. Pleasantly warm", "Fog. Quite cool", or just "Mild")
FEEL_PATTERN = re.compile(r"(cold|cool|chilly|mild|warm|hot|frigid|sweltering|scorching)$", re.I)

# my own buckets for the sky part of the condition
SKY_GROUPS = [
    ("Thunderstorm", r"thunder"),
    ("Snow / Ice", r"snow|flurr|sleet|ice|hail"),
    ("Rain", r"rain|drizzle|sprinkle|shower"),
    ("Fog / Haze", r"fog|haze|mist|smoke|dust|sand"),
    ("Clear / Sunny", r"clear|sunny|sun"),
    ("Cloudy", r"cloud|overcast"),
]

# a wind reading above this with calm-looking weather is a broken station, not real weather
MAX_REAL_WIND_MPH = 100

# temperature bands in Celsius: (upper limit, label)
TEMP_BANDS = [(0, "Freezing (below 0°C)"), (10, "Cold (0-10°C)"), (20, "Mild (10-20°C)"),
              (30, "Warm (20-30°C)"), (np.inf, "Hot (30°C+)")]


# ---------- small helpers ----------

def show_snapshot(df, label):
    """Print a quick look at a DataFrame so I can compare before and after."""
    print(f"\n===== {label} =====")
    print(f"shape: {df.shape}")
    print("missing values per column:")
    print(df.isna().sum()[df.isna().sum() > 0].to_string() or "  none")
    print("dtypes:")
    print(df.dtypes.to_string())
    print(df.head(5).to_string())


def split_place(name):
    """'San Jose (US-CA)' -> ('San Jose', 'US-CA'). No parentheses -> (name, None)."""
    if pd.isna(name):
        return name, None
    match = re.match(r"^(.*?)\s*\((.+)\)\s*$", name)
    if match:
        return match.group(1).strip(), match.group(2).strip()
    return name.strip(), None


def split_condition(text):
    """'Haze. Warm' -> ('Haze', 'Warm'), 'Mild' -> (None, 'Mild'), 'Clear' -> ('Clear', None)."""
    if pd.isna(text):
        return None, None
    parts = [p.strip() for p in text.split(".") if p.strip()]
    feel = parts[-1] if FEEL_PATTERN.search(parts[-1]) else None
    sky_parts = parts[:-1] if feel else parts
    sky = ". ".join(sky_parts) if sky_parts else None
    return sky, feel


def sky_group(sky):
    if sky is None or pd.isna(sky) or sky == "Not reported":
        return "Not reported"
    for group, pattern in SKY_GROUPS:
        if re.search(pattern, sky, re.I):
            return group
    return "Other"


def temp_band(temp_c):
    if pd.isna(temp_c):
        return None
    for limit, label in TEMP_BANDS:
        if temp_c < limit:
            return label


def day_part(hour):
    if pd.isna(hour):
        return None
    if hour < 6:
        return "Night (12am-6am)"
    if hour < 12:
        return "Morning (6am-12pm)"
    if hour < 18:
        return "Afternoon (12pm-6pm)"
    return "Evening (6pm-12am)"


# ---------- main cleaning step ----------

def clean(df):
    df = df.copy()

    # 1) trim spaces / line breaks in every text column
    for col in df.select_dtypes(include=["object", "string"]).columns:
        df[col] = df[col].str.replace(r"\s+", " ", regex=True).str.strip()

    # 2) malformed values: the site shows "? Not available" when a station has no data
    df = df.replace(to_replace=r".*Not available.*", value=np.nan, regex=True)
    df = df.replace("", np.nan)

    # 3) duplicates: exact copies first, then the same city page showing up twice
    before = len(df)
    df = df.drop_duplicates()
    df = df.drop_duplicates(subset="city_url", keep="first")
    print(f"duplicates removed: {before - len(df)}")

    # 4) missing: a row with no temperature AND no condition is useless for my charts
    no_weather = df["temperature"].isna() & df["condition"].isna()
    print(f"rows with no weather data dropped: {no_weather.sum()}")
    print(df.loc[no_weather, ["city", "country"]].to_string() if no_weather.any() else "")
    df = df[~no_weather]

    # 5) numbers out of text: "79 °F" -> 79, "3 mph" -> 3
    df["temp_f"] = pd.to_numeric(df["temperature"].str.extract(r"(-?\d+(?:\.\d+)?)")[0], errors="coerce")
    df["temp_c"] = ((df["temp_f"] - 32) * 5 / 9).round(1)
    df["wind_mph"] = pd.to_numeric(df["wind"].str.extract(r"(\d+(?:\.\d+)?)")[0], errors="coerce")

    # found this while building the dashboard: one station reported 148 mph wind with
    # "Passing clouds", which isn't real. Anything over 100 mph is treated as a bad reading.
    bad_wind = df["wind_mph"] > MAX_REAL_WIND_MPH
    if bad_wind.any():
        print(f"wind readings over {MAX_REAL_WIND_MPH} mph set to missing:")
        print(df.loc[bad_wind, ["city", "country", "wind", "condition"]].to_string())
    df.loc[bad_wind, ["wind_mph", "wind_direction"]] = [np.nan, "Unknown"]
    df["wind_kmh"] = (df["wind_mph"] * 1.609).round(1)

    # wind direction: "From West-northwest" -> "West-northwest"
    # calm wind (0 mph) has no arrow on the site, so I label it instead of leaving it blank
    df["wind_direction"] = df["wind_direction"].str.replace(r"^From\s+", "", regex=True)
    df.loc[df["wind_direction"].isna() & (df["wind_mph"] == 0), "wind_direction"] = "Calm"
    df["wind_direction"] = df["wind_direction"].fillna("Unknown")

    # 6) split city and country names that carry an extra region in parentheses
    city_parts = df["city"].apply(split_place)
    df["city_name"] = city_parts.str[0]
    df["city_region"] = city_parts.str[1]
    country_parts = df["country"].apply(split_place)
    df["country_name"] = country_parts.str[0]

    # 7) split the condition into the sky part and the "feels" part
    cond_parts = df["condition"].apply(split_condition)
    df["sky"] = cond_parts.str[0].fillna("Not reported")
    df["feels"] = cond_parts.str[1].fillna("Not reported")
    df["sky_group"] = df["sky"].apply(sky_group)

    # 8) local time: "Thu 7:32 am" -> day "Thu", hour 7, "07:32"
    parsed = pd.to_datetime(df["local_time"].str.split(" ", n=1).str[1], format="%I:%M %p", errors="coerce")
    df["local_day"] = df["local_time"].str.split(" ").str[0]
    df["local_hour"] = parsed.dt.hour
    df["local_time_24h"] = parsed.dt.strftime("%H:%M")
    df["day_part"] = df["local_hour"].apply(day_part)

    # 9) my own grouping column for the dashboard
    df["temp_band"] = df["temp_c"].apply(temp_band)

    # scrape time as a real datetime
    df["scraped_at_utc"] = pd.to_datetime(df["scraped_at_utc"])

    return df.reset_index(drop=True)


def build_continent_summary(df):
    """One row per continent - this is the grouping/aggregation step."""
    summary = (
        df.groupby("continent")
        .agg(
            cities=("city_url", "count"),
            avg_temp_c=("temp_c", "mean"),
            min_temp_c=("temp_c", "min"),
            max_temp_c=("temp_c", "max"),
            avg_wind_mph=("wind_mph", "mean"),
            most_common_sky=("sky_group", lambda s: s.mode().iat[0]),
        )
        .round(1)
        .reset_index()
        .sort_values("avg_temp_c", ascending=False)
    )
    return summary


def main():
    os.makedirs(CLEAN_DIR, exist_ok=True)

    world_raw = pd.read_csv(os.path.join(RAW_DIR, "world_weather_raw.csv"))
    continent_raw = pd.read_csv(os.path.join(RAW_DIR, "continent_weather_raw.csv"))

    # ----- BEFORE -----
    show_snapshot(world_raw, "BEFORE: world_weather_raw")
    show_snapshot(continent_raw, "BEFORE: continent_weather_raw")

    # ----- CLEAN -----
    print("\n----- cleaning continent table -----")
    cities = clean(continent_raw)
    print("\n----- cleaning world table -----")
    world = clean(world_raw)

    # the main world page has no continent column, so I bring it over
    # from the continent pages (same city page URL = same city)
    world = world.merge(cities[["city_url", "continent"]], on="city_url", how="left")
    print(f"world cities without a continent match: {world['continent'].isna().sum()}")

    # flag the big cities that also show on the main world page
    cities["on_world_page"] = cities["city_url"].isin(world["city_url"])

    summary = build_continent_summary(cities)

    # column order I want in the clean files
    cols = ["city_name", "city_region", "country_name", "continent", "temp_f", "temp_c",
            "temp_band", "sky", "sky_group", "feels", "wind_mph", "wind_kmh", "wind_direction",
            "local_day", "local_time_24h", "local_hour", "day_part", "city_url", "scraped_at_utc"]
    world = world[cols]
    cities = cities[cols + ["on_world_page"]]

    # ----- AFTER -----
    show_snapshot(world, "AFTER: world_weather_clean")
    show_snapshot(cities, "AFTER: cities_weather_clean")
    print("\n===== continent summary =====")
    print(summary.to_string(index=False))

    print("\n===== before vs after (row counts) =====")
    print(f"world:     {len(world_raw)} -> {len(world)}")
    print(f"continent: {len(continent_raw)} -> {len(cities)}")

    world.to_csv(os.path.join(CLEAN_DIR, "world_weather_clean.csv"), index=False)
    cities.to_csv(os.path.join(CLEAN_DIR, "cities_weather_clean.csv"), index=False)
    summary.to_csv(os.path.join(CLEAN_DIR, "continent_summary.csv"), index=False)
    print(f"\nSaved clean CSVs to {CLEAN_DIR}")


if __name__ == "__main__":
    main()

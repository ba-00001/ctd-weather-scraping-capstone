# Weather Around The World - Web Scraping Capstone

This is my web scraping capstone for Code the Dream Python 100. I scraped the current weather for 620 cities around the world from timeanddate.com with Selenium, cleaned it with pandas, saved it to a SQLite database, and built a Streamlit dashboard on top of it so you can compare temperatures, sky conditions and wind by continent.

![Dashboard screenshot](docs/dashboard.png)

## Summary

The project is four programs that run one after the other:

1. **Scraper** (`scraper/scrape_weather.py`) - Selenium opens the world weather page and the 6 continent pages and saves every table row to raw CSVs.
2. **Cleaning** (`cleaning/clean_weather.py`) - pandas loads the raw CSVs, prints a before and after, fixes missing / duplicate / bad values, adds new columns and saves clean CSVs.
3. **Database** (`database/load_db.py` and `database/query_db.py`) - loads every CSV into its own SQLite table, then a command line program lets you query it (with JOINs).
4. **Dashboard** (`dashboard/streamlit_app.py`) - Streamlit + Plotly dashboard that reads the database. The sidebar filters drive every chart.

What I found in my snapshot (scraped 2026-12-10 around 07:30 UTC):

- Australia & Pacific was the warmest continent on average (27.3°C) because it's summer down there. Europe was the coldest (2.2°C).
- The hottest city was Alice Springs, Australia at 40°C. The coldest was Verkhoyansk, Russia at -45°C. Asia has the biggest spread by far, from Siberia to Jakarta.
- Cloudy skies were the most common (298 of 611 cities), then clear / sunny (183).
- The data isn't perfect: 9 cities had no weather reported, a few had "Not available" for wind, and one station said 148 mph wind with "Passing clouds", which I treat as a bad reading.

## Data source and robots.txt

Data comes from [Weather Around The World](https://www.timeanddate.com/weather/) on timeanddate.com, the site the course recommends.

I scrape 7 pages, once each per run:

- `/weather/` - the main table of 143 big cities
- `/weather/?continent=africa`, `asia`, `australasia`, `europe`, `namerica`, `samerica` - one table per continent

Before scraping I read https://www.timeanddate.com/robots.txt. For normal user agents (`User-agent: *`) it only blocks weather URLs with `sort` or `hd=` in them (`/weather/*sort*`, `/weather/*?hd=*`, and the historic/hourly `hd=` pages). The main page and the `?continent=` pages are allowed, and I never click the sort links. There's no crawl-delay, but I still:

- wait 5 seconds between pages
- send a normal browser user-agent
- keep a set of visited URLs so nothing gets requested twice
- stop if the site shows a bot check page instead of trying to get around it

The site's HTML also has a note that scripts downloading content need permission, so I kept this small: 7 page loads for a class project, and the data is already saved in the repo so nobody has to scrape again to run it.

## Project layout

```
scraper/scrape_weather.py      program 1: Selenium scraper
cleaning/clean_weather.py      program 2: pandas cleaning
database/load_db.py            program 3a: CSVs -> SQLite
database/query_db.py           program 3b: command line queries
dashboard/streamlit_app.py     program 4: Streamlit dashboard
data/raw/                      raw CSVs from the scraper
data/clean/                    clean CSVs
data/weather.db                SQLite database
docs/dashboard.png             screenshot
```

## Setup

You need Python 3.11+ and Google Chrome (only for the scraper).

```bash
git clone <this repo>
cd weather-capstone
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

The raw CSVs, clean CSVs and `data/weather.db` are already in the repo, so you can go straight to the dashboard if you want.

## How to run each program

Run everything from the project root.

**1. Scrape** (about a minute, needs Chrome; webdriver-manager downloads the right driver)

```bash
python scraper/scrape_weather.py
```

Saves `data/raw/world_weather_raw.csv` (143 rows) and `data/raw/continent_weather_raw.csv` (620 rows).

**2. Clean**

```bash
python cleaning/clean_weather.py
```

Prints the before snapshot, what got fixed, the after snapshot and a continent summary. Saves `data/clean/world_weather_clean.csv`, `cities_weather_clean.csv` and `continent_summary.csv`.

**3. Database**

```bash
python database/load_db.py
python database/query_db.py                    # menu
python database/query_db.py summary            # continent averages
python database/query_db.py hottest 10         # 10 hottest cities
python database/query_db.py coldest 5
python database/query_db.py continent Europe   # every city in a continent
python database/query_db.py country Brazil     # every city in a country
python database/query_db.py conditions         # sky conditions by continent (GROUP BY)
python database/query_db.py compare            # big cities vs their continent average (JOIN)
python database/query_db.py cleaning           # raw vs clean side by side (JOIN + LEFT JOIN)
```

**4. Dashboard**

```bash
streamlit run dashboard/streamlit_app.py
```

Then open http://localhost:8501.

## What the scraper collects

| column | example |
|---|---|
| city | Accra |
| city_url | https://www.timeanddate.com/weather/ghana/accra |
| country | Ghana |
| condition | Haze. Warm |
| temperature | 79 °F |
| wind | 3 mph |
| wind_direction | From West-northwest |
| local_time | Thu 7:32 am |
| source_page | page it came from |
| scraped_at_utc | 2026-12-10 07:31:59 |
| continent | Africa (continent pages only) |

Every field is read with a helper that returns an empty value if the tag is missing, so one bad row doesn't crash the run.

## What the cleaning does

- Trims extra spaces and line breaks
- Turns the site's "? Not available" values into real missing values
- Drops exact duplicates and duplicate city pages
- Drops cities with no temperature and no condition (9 of 620)
- Turns "79 °F" into numbers in both °F and °C, and "3 mph" into mph and km/h
- Treats wind over 100 mph as a bad reading (1 city)
- Wind direction: removes "From", and labels 0 mph as "Calm" (the site shows no arrow for calm wind)
- Splits names like "San Jose (US-CA)" into city and region, and "Réunion (French)" into just the country
- Splits the condition "Haze. Warm" into the sky ("Haze") and how it feels ("Warm"), then groups the sky into Clear / Sunny, Cloudy, Fog / Haze, Rain, Snow / Ice, Thunderstorm
- Parses local time into a 24h time, hour and part of day (night, morning, afternoon, evening)
- Adds a temperature band (Freezing, Cold, Mild, Warm, Hot)
- Adds the continent to the main world table by matching city page URLs, and flags which cities are on the main page
- Groups by continent into a summary table

## The database

| table | from | rows |
|---|---|---|
| raw_world_weather | data/raw/world_weather_raw.csv | 143 |
| raw_continent_weather | data/raw/continent_weather_raw.csv | 620 |
| world_weather | data/clean/world_weather_clean.csv | 143 |
| cities_weather | data/clean/cities_weather_clean.csv | 611 |
| continent_summary | data/clean/continent_summary.csv | 6 |

One table per CSV. I load the raw files too so I can compare raw vs clean in SQL and in the dashboard. `city_url` is the key that links the tables.

## The dashboard

Sidebar controls: temperature unit (°C / °F), continents (multiselect), temperature range (slider), sky type (multiselect), big cities only (checkbox), and how many cities to show in the hottest / coldest chart (slider). Every chart, the numbers at the top and the table use the same filtered data.

1. Box plot of temperatures by continent, with every city as a dot
2. Scatter plot of temperature vs wind speed, colored by continent
3. Bar chart of how many cities have each sky type
4. Hottest and coldest cities bar charts
5. Average temperature by continent and local time of day

Under the charts there's the data table and a "Before vs after cleaning" section. Each continent keeps the same color in every chart.

## Rubric checklist

| Rubric item | Where |
|---|---|
| Uses Selenium to get the data | `scraper/scrape_weather.py` |
| Handles missing tags, pagination, user-agent | `safe_text` / `safe_attr` helpers, loops over the 6 continent pages, custom user-agent, retries |
| Saves raw data as CSV | `data/raw/*.csv` |
| No duplicate or redundant requests | `visited` set, one load per page, 5 second delay |
| Loads raw data into pandas | `cleaning/clean_weather.py` |
| Cleans missing, duplicate, malformed entries | `clean()` in `clean_weather.py` |
| Transformations, groupings, filters | °C/°F, mph/km/h, sky groups, temp bands, day part, continent summary |
| Shows before/after | printed by `clean_weather.py`, `query_db.py cleaning`, and the dashboard expander |
| Saves clean data to SQLite | `database/load_db.py` -> `data/weather.db` |
| 3+ visualizations | 5 Plotly charts in `dashboard/streamlit_app.py` |
| Dropdowns / sliders that change the charts | sidebar filters |
| Streamlit dashboard with titles and instructions | `dashboard/streamlit_app.py` |
| Dependencies listed | `requirements.txt` |
| README with summary, setup, screenshot | this file |

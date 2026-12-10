# Weather Around The World - Web Scraping Capstone

This is my web scraping capstone for Code the Dream Python 100. I'm scraping current weather for cities around the world from timeanddate.com with Selenium, cleaning it with pandas, saving it to a SQLite database, and building a Streamlit dashboard on top of it so you can compare temperatures, conditions and wind by continent.

## Where I'm at (week 8)

- [x] Scraper (Selenium) -> raw CSVs
- [x] Cleaning (pandas) -> clean CSVs
- [ ] SQLite database + command line queries
- [ ] Streamlit dashboard

## Data source

[Weather Around The World](https://www.timeanddate.com/weather/) on timeanddate.com.

I scrape 7 pages, once each:

- `/weather/` - the main table of about 140 big cities
- `/weather/?continent=africa`, `asia`, `australasia`, `europe`, `namerica`, `samerica` - one table per continent

Before scraping I checked https://www.timeanddate.com/robots.txt. For normal user agents it only blocks weather URLs with `sort` or `hd=` in them (sorted tables and historic/hourly data), so I stay away from those. The scraper waits 5 seconds between pages, uses a normal browser user-agent, never asks for the same URL twice, and stops if the site shows a bot check page instead of trying to get around it.

## Setup

You need Python 3.11+ and Google Chrome.

```bash
git clone <this repo>
cd weather-capstone
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Run it

Run everything from the project root.

```bash
python scraper/scrape_weather.py   # scrapes the site -> data/raw/*.csv (takes about a minute)
python cleaning/clean_weather.py   # cleans the raw data -> data/clean/*.csv
```

The raw and clean CSVs are already in the repo, so you can skip the scraper if you just want to look at the data.

## What the scraper collects

`data/raw/world_weather_raw.csv` (main page) and `data/raw/continent_weather_raw.csv` (continent pages, plus a `continent` column):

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

## What the cleaning does

`cleaning/clean_weather.py` prints a before snapshot (shape, missing values, types, first rows), cleans, then prints the after snapshot so you can compare.

- Trims extra spaces and line breaks
- Turns the site's "? Not available" values into real missing values
- Drops exact duplicates and duplicate city pages
- Drops rows that have no temperature and no condition (some stations just don't report)
- Turns "79 °F" into numbers in both °F and °C, and "3 mph" into mph and km/h
- Wind direction: removes "From", and labels 0 mph as "Calm" (the site shows no arrow for calm wind)
- Splits names like "San Jose (US-CA)" into city and region, and "Réunion (French)" into just the country
- Splits the condition "Haze. Warm" into the sky part ("Haze") and how it feels ("Warm"), then groups the sky into buckets like Cloudy, Rain, Snow / Ice
- Parses local time into a 24h time, hour and part of day
- Adds a temperature band (Freezing, Cold, Mild, Warm, Hot)
- Adds the continent to the main world table by matching city page URLs
- Groups by continent into a summary table

Output in `data/clean/`: `world_weather_clean.csv`, `cities_weather_clean.csv` and `continent_summary.csv`.

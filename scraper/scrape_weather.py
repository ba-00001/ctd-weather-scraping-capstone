"""
scrape_weather.py

Program 1 of 4 for my web scraping capstone.

Scrapes the current weather tables from timeanddate.com "Weather Around The
World" with Selenium and saves the raw data to CSV files in data/raw/.

Pages I scrape (all allowed by https://www.timeanddate.com/robots.txt):
  - /weather/                      -> the main world table (~140 big cities)
  - /weather/?continent=<name>     -> one table per continent (6 pages)

robots.txt only blocks /weather/ URLs that have "sort" or "hd=" in them, so I
don't touch the sort links or the historic/hourly pages.

Run from the project root:
    python scraper/scrape_weather.py
"""

import os
import time
from datetime import datetime, timezone

import pandas as pd
from selenium import webdriver
from selenium.common.exceptions import (
    NoSuchElementException,
    TimeoutException,
    WebDriverException,
)
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager

BASE_URL = "https://www.timeanddate.com"
WORLD_URL = BASE_URL + "/weather/"

# continent slugs used by the site's own "browse by continent" links
CONTINENTS = {
    "africa": "Africa",
    "asia": "Asia",
    "australasia": "Australia & Pacific",
    "europe": "Europe",
    "namerica": "North America",
    "samerica": "South America",
}

# a normal desktop browser user-agent (headless Chrome adds "HeadlessChrome" otherwise)
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

DELAY_SECONDS = 5  # pause between page loads so I don't hammer the site
MAX_RETRIES = 2

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW_DIR = os.path.join(PROJECT_ROOT, "data", "raw")


def make_driver():
    """Headless Chrome with a normal user-agent."""
    options = webdriver.ChromeOptions()
    options.add_argument("--headless=new")
    options.add_argument("--disable-gpu")
    options.add_argument("--window-size=1920,1080")
    options.add_argument("--no-sandbox")  # needed on some Linux machines
    options.add_argument(f"--user-agent={USER_AGENT}")

    # same setup as the lesson: webdriver_manager downloads the matching driver
    try:
        service = ChromeService(ChromeDriverManager().install())
        return webdriver.Chrome(service=service, options=options)
    except Exception as e:
        # if webdriver_manager can't download (no internet, proxy, etc.)
        # Selenium 4 can still find a driver on its own with Selenium Manager
        print(f"webdriver_manager failed ({e}), letting Selenium find the driver")
        return webdriver.Chrome(options=options)


def safe_text(parent, css):
    """Return the text of the first match, or None if the tag is missing."""
    try:
        text = parent.find_element(By.CSS_SELECTOR, css).text.strip()
        return text if text else None
    except NoSuchElementException:
        return None


def safe_attr(parent, css, attr):
    """Return an attribute of the first match, or None if the tag is missing."""
    try:
        value = parent.find_element(By.CSS_SELECTOR, css).get_attribute(attr)
        return value.strip() if value else None
    except NoSuchElementException:
        return None


def load_page(driver, url):
    """Load a page and wait for the weather table. Retries a couple times."""
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            driver.get(url)
            # if the site shows a bot check page I stop instead of trying to get around it
            if "just a moment" in driver.title.lower():
                raise RuntimeError(f"{url} returned a bot check page, stopping.")
            WebDriverWait(driver, 20).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, "table tbody tr"))
            )
            return True
        except (TimeoutException, WebDriverException) as e:
            print(f"  attempt {attempt} failed for {url}: {type(e).__name__}")
            if attempt < MAX_RETRIES:
                time.sleep(DELAY_SECONDS * attempt)
    return False


def scrape_table(driver, source_page, continent=None):
    """Read every row of the weather table on the current page."""
    scraped_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    rows = driver.find_elements(By.CSS_SELECTOR, "table tbody tr")
    results = []

    for row in rows:
        # every field goes through safe_text/safe_attr so a missing tag
        # just becomes an empty value instead of crashing the whole run
        city_cell = "td.tad-weather-table__city-cell"
        record = {
            "city": safe_text(row, city_cell + " a") or safe_text(row, city_cell),
            "city_url": safe_attr(row, city_cell + " a", "href"),
            "country": safe_text(row, "td.tad-weather-table__country-cell"),
            "condition": safe_text(row, ".tad-weather-table__conditions-text"),
            "temperature": safe_text(row, "td.tad-weather-table__temperature-cell"),
            "wind": safe_text(row, "td.tad-weather-table__wind-cell"),
            "wind_direction": safe_attr(
                row, "td.tad-weather-table__wind-cell svg title", "textContent"
            ),
            "local_time": safe_text(row, ".tad-weather-table__row-time-value"),
            "source_page": source_page,
            "scraped_at_utc": scraped_at,
        }
        if continent:
            record["continent"] = continent
        # skip rows that came back totally empty (spacer rows, ads, etc.)
        if record["city"] or record["temperature"]:
            results.append(record)

    return results


def main():
    os.makedirs(RAW_DIR, exist_ok=True)
    visited = set()  # so the same URL never gets requested twice in one run

    driver = make_driver()
    try:
        # 1) main world table
        print(f"Scraping {WORLD_URL}")
        world_rows = []
        if load_page(driver, WORLD_URL):
            world_rows = scrape_table(driver, WORLD_URL)
        visited.add(WORLD_URL)
        print(f"  {len(world_rows)} rows")

        # 2) one page per continent (this is my "pagination")
        continent_rows = []
        for slug, name in CONTINENTS.items():
            url = f"{WORLD_URL}?continent={slug}"
            if url in visited:
                continue
            time.sleep(DELAY_SECONDS)  # be polite between requests
            print(f"Scraping {url}")
            if load_page(driver, url):
                page_rows = scrape_table(driver, url, continent=name)
                continent_rows.extend(page_rows)
                print(f"  {len(page_rows)} rows")
            else:
                print("  skipped, page didn't load")
            visited.add(url)
    finally:
        driver.quit()

    # save the raw data exactly as scraped (cleaning happens in the next program)
    world_df = pd.DataFrame(world_rows)
    continent_df = pd.DataFrame(continent_rows)

    world_path = os.path.join(RAW_DIR, "world_weather_raw.csv")
    continent_path = os.path.join(RAW_DIR, "continent_weather_raw.csv")
    world_df.to_csv(world_path, index=False)
    continent_df.to_csv(continent_path, index=False)

    print(f"\nSaved {len(world_df)} rows to {world_path}")
    print(f"Saved {len(continent_df)} rows to {continent_path}")
    print(world_df.head())


if __name__ == "__main__":
    main()

"""
streamlit_app.py

Program 4 of 4 for my web scraping capstone: the dashboard.

Reads data/weather.db (built by database/load_db.py) and shows interactive
Plotly charts. Every filter in the sidebar drives every chart on the page.

Run from the project root:
    streamlit run dashboard/streamlit_app.py
"""

import os
import sqlite3

import pandas as pd
import plotly.express as px
import streamlit as st

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(PROJECT_ROOT, "data", "weather.db")

# one fixed color per continent so a continent keeps its color in every chart,
# even when the filters hide some of the others
CONTINENT_COLORS = {
    "Africa": "#257de0",
    "Asia": "#f47230",
    "Australia & Pacific": "#00b894",
    "Europe": "#f2a600",
    "North America": "#ee7fac",
    "South America": "#008a17",
}
CONTINENT_ORDER = list(CONTINENT_COLORS)
SKY_ORDER = ["Clear / Sunny", "Cloudy", "Fog / Haze", "Rain", "Snow / Ice",
             "Thunderstorm", "Not reported"]
SINGLE_COLOR = "#257de0"


# ---------- data ----------

@st.cache_data
def load_table(table):
    with sqlite3.connect(DB_PATH) as conn:
        return pd.read_sql_query(f"SELECT * FROM {table}", conn)


def style_fig(fig, height=420):
    """Same clean look on every chart: white background, light grid, no clutter."""
    fig.update_layout(
        template="plotly_white",
        height=height,
        margin=dict(l=10, r=10, t=50, b=10),
        legend_title_text="",
        font=dict(color="#191919"),
        barcornerradius=4,
    )
    fig.update_xaxes(gridcolor="#e7e7e7", linecolor="#c2c2c2")
    fig.update_yaxes(gridcolor="#e7e7e7", linecolor="#c2c2c2")
    return fig


# ---------- page ----------

st.set_page_config(page_title="Weather Around The World", layout="wide")

if not os.path.exists(DB_PATH):
    st.error("Can't find data/weather.db. Run database/load_db.py first.")
    st.stop()

cities = load_table("cities_weather")
raw = load_table("raw_continent_weather")
scraped_at = cities["scraped_at_utc"].max()

st.title("Weather Around The World")
st.markdown(
    f"Current weather for **{len(cities)} cities** ({cities['temp_c'].notna().sum()} with a temperature reading) scraped from "
    f"[timeanddate.com](https://www.timeanddate.com/weather/) on **{scraped_at} UTC**. "
    "It's a snapshot, so it's a mix of day and night depending on the time zone.  \n"
    "**How to use it:** pick continents, a temperature range and sky types in the sidebar "
    "on the left. Every chart and the table update to match. Hover any bar or dot for details."
)

# ---------- sidebar filters ----------

st.sidebar.header("Filters")

unit = st.sidebar.radio("Temperature unit", ["°C", "°F"], horizontal=True)
temp_col = "temp_c" if unit == "°C" else "temp_f"

continents = st.sidebar.multiselect(
    "Continents", CONTINENT_ORDER, default=CONTINENT_ORDER
)

t_min = int(cities[temp_col].min()) - 1
t_max = int(cities[temp_col].max()) + 1
temp_range = st.sidebar.slider(
    f"Temperature range ({unit})", t_min, t_max, (t_min, t_max)
)

sky_groups = st.sidebar.multiselect(
    "Sky", SKY_ORDER, default=SKY_ORDER,
    help="My own grouping of the site's condition text, e.g. 'Passing clouds' -> Cloudy",
)

big_only = st.sidebar.checkbox(
    "Only big cities (the ones on the main world page)", value=False
)

top_n = st.sidebar.slider("How many cities in the hottest / coldest chart", 5, 25, 10)

# apply every filter in one place so all charts use the same rows
df = cities[
    cities["continent"].isin(continents)
    & cities[temp_col].between(*temp_range)
    & cities["sky_group"].isin(sky_groups)
]
if big_only:
    df = df[df["on_world_page"] == 1]

st.sidebar.markdown(f"**{len(df)}** of {len(cities)} cities match")

if df.empty:
    st.warning("No cities match these filters. Try widening them in the sidebar.")
    st.stop()

# ---------- headline numbers ----------

hottest = df.loc[df[temp_col].idxmax()]
coldest = df.loc[df[temp_col].idxmin()]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Cities shown", len(df))
c2.metric("Average temperature", f"{df[temp_col].mean():.1f} {unit}")
c3.metric(f"Hottest: {hottest['city_name']}, {hottest['country_name']}", f"{hottest[temp_col]:.0f} {unit}")
c4.metric(f"Coldest: {coldest['city_name']}, {coldest['country_name']}", f"{coldest[temp_col]:.0f} {unit}")

# ---------- chart 1: temperature spread by continent ----------

st.subheader("1. How temperatures spread out on each continent")
st.caption("Each dot is a city. The box shows the middle half of the cities, the line in it is the median.")
shown_order = [c for c in CONTINENT_ORDER if c in df["continent"].unique()]
fig1 = px.box(
    df, x="continent", y=temp_col, color="continent", points="all",
    category_orders={"continent": shown_order},
    color_discrete_map=CONTINENT_COLORS,
    hover_name="city_name",
    hover_data={"country_name": True, "sky": True, "continent": False, temp_col: ":.1f"},
    labels={temp_col: f"Temperature ({unit})", "continent": "", "country_name": "Country", "sky": "Sky"},
)
fig1.update_traces(marker=dict(size=8, opacity=0.6), showlegend=False)
st.plotly_chart(style_fig(fig1), width="stretch")

# ---------- chart 2 + 3 side by side ----------

left, right = st.columns(2)

with left:
    st.subheader("2. Temperature vs wind speed")
    st.caption("Does wind go with cold? Hover a dot to see the city.")
    scatter_df = df.dropna(subset=["wind_mph"])
    fig2 = px.scatter(
        scatter_df, x=temp_col, y="wind_mph", color="continent",
        category_orders={"continent": shown_order},
        color_discrete_map=CONTINENT_COLORS,
        hover_name="city_name",
        hover_data={"country_name": True, "wind_direction": True, "feels": True, "continent": False},
        labels={temp_col: f"Temperature ({unit})", "wind_mph": "Wind (mph)",
                "country_name": "Country", "wind_direction": "Wind from", "feels": "Feels"},
    )
    fig2.update_traces(marker=dict(size=9, opacity=0.75, line=dict(width=1, color="#ffffff")))
    fig2.update_layout(legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0))
    st.plotly_chart(style_fig(fig2), width="stretch")

with right:
    st.subheader("3. What the sky looks like right now")
    st.caption("Number of cities in each sky group, for the cities you picked.")
    sky_counts = (
        df["sky_group"].value_counts()
        .reindex([s for s in SKY_ORDER if s in df["sky_group"].unique()])
        .rename_axis("sky_group").reset_index(name="cities")
    )
    fig3 = px.bar(
        sky_counts, x="cities", y="sky_group", orientation="h", text="cities",
        labels={"cities": "Number of cities", "sky_group": ""},
    )
    fig3.update_traces(marker_color=SINGLE_COLOR, textposition="outside", cliponaxis=False)
    fig3.update_yaxes(autorange="reversed")
    st.plotly_chart(style_fig(fig3), width="stretch")

# ---------- chart 4: hottest and coldest ----------

st.subheader(f"4. The {top_n} hottest and {top_n} coldest cities")
st.caption("Change the number with the slider in the sidebar.")
hot = df.nlargest(top_n, temp_col)
cold = df.nsmallest(top_n, temp_col)
h_col, c_col = st.columns(2)
for col, data, title in [(h_col, hot, "Hottest"), (c_col, cold, "Coldest")]:
    data = data.assign(label=data["city_name"] + ", " + data["country_name"])
    fig = px.bar(
        data, x=temp_col, y="label", color="continent", orientation="h",
        color_discrete_map=CONTINENT_COLORS,
        category_orders={"continent": shown_order},
        hover_data={"sky": True, "feels": True, "local_time_24h": True, "label": False},
        labels={temp_col: f"Temperature ({unit})", "label": "", "sky": "Sky",
                "feels": "Feels", "local_time_24h": "Local time"},
        title=title,
    )
    fig.update_yaxes(categoryorder="array", categoryarray=list(data["label"])[::-1])
    fig.update_layout(legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0.3))
    col.plotly_chart(style_fig(fig, height=max(320, 28 * top_n)), width="stretch")

# ---------- chart 5: continent averages ----------

st.subheader("5. Average temperature by continent and time of day")
st.caption("Local time when I scraped. Night readings pull the average down on continents that were dark.")
avg = (
    df.groupby(["continent", "day_part"], as_index=False)[temp_col].mean().round(1)
)
day_order = ["Night (12am-6am)", "Morning (6am-12pm)", "Afternoon (12pm-6pm)", "Evening (6pm-12am)"]
fig5 = px.bar(
    avg, x="continent", y=temp_col, color="day_part", barmode="group",
    category_orders={"continent": shown_order, "day_part": day_order},
    color_discrete_sequence=["#0f4a96", "#519ced", "#f2a600", "#f47230"],
    labels={temp_col: f"Average temperature ({unit})", "continent": "", "day_part": ""},
)
fig5.update_layout(bargap=0.25, bargroupgap=0.08)
st.plotly_chart(style_fig(fig5), width="stretch")

# ---------- data table ----------

st.subheader("The data behind the charts")
table_cols = ["city_name", "country_name", "continent", temp_col, "sky", "feels",
              "wind_mph", "wind_direction", "local_time_24h", "temp_band"]
st.dataframe(
    df[table_cols].sort_values(temp_col, ascending=False),
    width="stretch", hide_index=True,
    column_config={temp_col: st.column_config.NumberColumn(f"Temp ({unit})", format="%.1f")},
)

# ---------- before / after cleaning ----------

with st.expander("Before vs after cleaning"):
    st.markdown(
        "Left is what the scraper saved, right is the same cities after "
        "`cleaning/clean_weather.py`. Cleaning turned text like `79 °F` and `3 mph` into numbers, "
        "split the condition into sky and feel, labeled calm wind, and dropped "
        f"{len(raw) - len(cities)} cities that had no weather reported."
    )
    sample_urls = df["city_url"].head(8)
    b, a = st.columns(2)
    b.markdown("**Raw (raw_continent_weather)**")
    b.dataframe(raw[raw["city_url"].isin(sample_urls)][["city", "country", "condition", "temperature", "wind", "wind_direction", "local_time"]],
                hide_index=True, width="stretch")
    a.markdown("**Clean (cities_weather)**")
    a.dataframe(df[df["city_url"].isin(sample_urls)][["city_name", "country_name", "sky", "feels", "temp_c", "wind_mph", "wind_direction", "local_time_24h"]],
                hide_index=True, width="stretch")

st.caption("Data: timeanddate.com Weather Around The World. Built by Brian Bazurto for Code the Dream Python 100.")

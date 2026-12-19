"""Streamlit app: Cairo air quality monitor.

Reads the committed files in data/processed/, so the app starts instantly and works
on Streamlit Community Cloud without an API key. The GitHub Action in
.github/workflows/refresh.yml refreshes those files once a day.

Run locally:  streamlit run dashboard/app.py
"""

from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"

MAIN = "#1f4e5f"
ACCENT = "#d98c3f"
BAND_SHORT = {
    "Good": "Good",
    "Moderate": "Moderate",
    "Unhealthy for sensitive groups": "Sensitive groups",
    "Unhealthy": "Unhealthy",
    "Very unhealthy": "Very unhealthy",
    "Hazardous": "Hazardous",
}
BAND_COLOURS = {
    "Good": "#4caf50",
    "Moderate": "#f2c14e",
    "Unhealthy for sensitive groups": "#f08a3c",
    "Unhealthy": "#d1495b",
    "Very unhealthy": "#8e3b8b",
    "Hazardous": "#5c1a1a",
}
WHO_24H = 15.0

st.set_page_config(page_title="Cairo air quality", page_icon="🌫️", layout="wide")


@st.cache_data
def load_hourly() -> pd.DataFrame:
    frame = pd.read_parquet(PROCESSED / "hourly.parquet")
    frame["time"] = pd.to_datetime(frame["time"])
    return frame


@st.cache_data
def load_daily() -> pd.DataFrame:
    return pd.read_csv(PROCESSED / "daily.csv", parse_dates=["date"])


@st.cache_data
def load_forecast() -> pd.DataFrame | None:
    path = PROCESSED / "forecast.csv"
    if not path.exists():
        return None
    frame = pd.read_csv(path, parse_dates=["time"])
    return frame


hourly = load_hourly()
daily = load_daily()
forecast = load_forecast()

st.title("Cairo air quality monitor")
st.caption(
    "Hourly PM2.5, PM10, dust and weather for Cairo, from Open-Meteo "
    "(CAMS air quality + ERA5 weather). No API key, refreshed daily by a GitHub Action."
)

# ------------------------------------------------------------------- sidebar
years = sorted(daily["date"].dt.year.unique())
year_choice = st.sidebar.selectbox("Year", ["All years"] + [str(y) for y in years])
if year_choice == "All years":
    daily_view = daily
    hourly_view = hourly
else:
    year = int(year_choice)
    daily_view = daily[daily["date"].dt.year == year]
    hourly_view = hourly[hourly["time"].dt.year == year]

st.sidebar.markdown(
    f"""
**About the index**

The AQI shown here follows the US EPA formula for PM2.5, computed from a
trailing 24-hour average. It was checked against the API's own AQI value and
matches within 10 points in 98% of hours.

The WHO 2021 guideline for a 24-hour mean is {WHO_24H:.0f} ug/m3.
"""
)

# ---------------------------------------------------------------- headline
latest = hourly.sort_values("time").iloc[-1]
last_24h = hourly.sort_values("time").tail(24)
week = hourly.sort_values("time").tail(24 * 7)

c1, c2, c3, c4, c5 = st.columns(5)
c1.metric("Latest PM2.5", f"{latest['pm2_5']:.0f} ug/m3", help="Most recent hour in the dataset")
c2.metric(
    "AQI (24h PM2.5)",
    f"{latest['aqi_pm25_24h']:.0f}",
    delta=BAND_SHORT.get(latest["aqi_band"], latest["aqi_band"]),
    delta_color="off",
    help="US EPA index computed from the trailing 24-hour mean PM2.5",
)
c3.metric("Last 24h mean PM2.5", f"{last_24h['pm2_5'].mean():.0f} ug/m3")
c4.metric("Last 7 days mean", f"{week['pm2_5'].mean():.0f} ug/m3")
days_above = int(daily_view["above_who_daily"].sum())
c5.metric(
    "Days above WHO guideline",
    f"{days_above:,} ({100 * days_above / len(daily_view):.0f}%)",
    help=f"Daily mean above {WHO_24H:.0f} ug/m3, out of {len(daily_view):,} days in view",
)

tab_now, tab_patterns, tab_drivers, tab_data = st.tabs(["Now", "Patterns", "What drives it", "Data"])

# --------------------------------------------------------------------- now
with tab_now:
    left, right = st.columns([1.15, 1])
    with left:
        recent = hourly.sort_values("time").tail(24 * 10)
        fig = go.Figure()
        fig.add_scatter(
            x=recent["time"], y=recent["pm2_5"], mode="lines", name="PM2.5",
            line=dict(color=MAIN, width=2),
        )
        fig.add_scatter(
            x=recent["time"], y=recent["pm10"], mode="lines", name="PM10",
            line=dict(color=ACCENT, width=1.4),
        )
        fig.add_hline(y=WHO_24H, line_dash="dot", line_color="#777",
                      annotation_text="WHO 24h guideline", annotation_position="top left")
        fig.update_layout(
            title="Last 10 days, hourly",
            yaxis_title="ug/m3",
            legend=dict(orientation="h", y=1.1),
            margin=dict(t=70, b=10),
        )
        st.plotly_chart(fig, width="stretch")

    with right:
        if forecast is not None and not forecast.empty:
            fig_forecast = go.Figure()
            fig_forecast.add_scatter(
                x=forecast["time"], y=forecast["pm2_5"], mode="lines",
                name="Forecast PM2.5", line=dict(color=ACCENT, width=2),
            )
            fig_forecast.add_hline(y=WHO_24H, line_dash="dot", line_color="#777")
            fig_forecast.update_layout(
                title="Forecast, next 5 days",
                yaxis_title="PM2.5 (ug/m3)",
                margin=dict(t=70, b=10),
            )
            st.plotly_chart(fig_forecast, width="stretch")
        else:
            st.info("No forecast file. Run `python src/fetch_data.py --forecast` to add one.")

        band_now = latest["aqi_band"]
        st.markdown(
            f"""
**Right now ({latest['time']:%d %b %Y, %H:00})**

| Reading | Value |
| --- | --- |
| PM2.5 | {latest['pm2_5']:.1f} ug/m3 |
| PM10 | {latest['pm10']:.0f} ug/m3 |
| Dust | {latest['dust']:.0f} ug/m3 |
| Temperature | {latest['temperature_2m']:.1f} C |
| Wind | {latest['wind_speed_10m']:.1f} km/h |
| AQI (24h PM2.5) | {latest['aqi_pm25_24h']:.0f} ({band_now}) |
"""
        )

# ---------------------------------------------------------------- patterns
with tab_patterns:
    monthly = (
        daily_view.assign(month=daily_view["date"].dt.to_period("M").dt.to_timestamp())
        .groupby("month")
        .agg(pm2_5=("pm2_5_mean", "mean"), dust_days=("dust_event", "sum"))
        .reset_index()
    )
    fig_monthly = go.Figure()
    fig_monthly.add_bar(x=monthly["month"], y=monthly["pm2_5"], marker_color=MAIN, name="Monthly mean PM2.5")
    fig_monthly.add_hline(y=WHO_24H, line_dash="dot", line_color="#777",
                          annotation_text="WHO 24h guideline", annotation_position="top left")
    fig_monthly.update_layout(title="Monthly mean PM2.5", yaxis_title="ug/m3", margin=dict(t=70, b=10))
    st.plotly_chart(fig_monthly, width="stretch")

    left, right = st.columns(2)
    with left:
        heat = hourly_view.pivot_table(index="hour", columns="month", values="pm2_5", aggfunc="mean")
        heat.columns = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
                        "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][: len(heat.columns)]
        fig_heat = px.imshow(
            heat,
            aspect="auto",
            color_continuous_scale="YlOrRd",
            labels=dict(x="Month", y="Hour of day", color="PM2.5"),
            title="Mean PM2.5 by hour and month",
        )
        st.plotly_chart(fig_heat, width="stretch")
    with right:
        weekday = (
            hourly_view.assign(weekday=hourly_view["time"].dt.day_name())
            .groupby("weekday")["pm2_5"]
            .mean()
            .reindex(["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"])
            .reset_index()
        )
        fig_week = px.bar(
            weekday, x="weekday", y="pm2_5", title="Mean PM2.5 by weekday",
            color_discrete_sequence=[ACCENT],
        )
        fig_week.update_layout(xaxis_title="", yaxis_title="PM2.5 (ug/m3)", margin=dict(t=70, b=10))
        st.plotly_chart(fig_week, width="stretch")

    st.markdown(
        f"""
**What the pattern shows.** The morning peak around 06:00 and the winter months
both point at the same mechanism: low overnight wind and a shallow boundary layer
trap traffic and heating emissions close to the ground. Summer afternoons mix the
air and the index falls.
"""
    )

# ----------------------------------------------------------------- drivers
with tab_drivers:
    left, right = st.columns([1.2, 1])
    with left:
        scatter_data = daily_view.assign(
            dust_label=daily_view["dust_event"].map({True: "Dust event day", False: "Normal day"})
        )
        fig_scatter = px.scatter(
            scatter_data,
            x="wind_mean",
            y="pm2_5_mean",
            color="dust_label",
            color_discrete_map={"Dust event day": ACCENT, "Normal day": MAIN},
            labels={"wind_mean": "Daily mean wind (km/h)", "pm2_5_mean": "Daily mean PM2.5 (ug/m3)",
                    "dust_label": ""},
            title="Wind speed against PM2.5",
            hover_data=["date", "pm10_max"],
        )
        fig_scatter.add_hline(y=WHO_24H, line_dash="dot", line_color="#777")
        st.plotly_chart(fig_scatter, width="stretch")
    with right:
        fig_dust = px.scatter(
            daily_view,
            x="dust_mean",
            y="pm2_5_mean",
            labels={"dust_mean": "Daily mean dust (ug/m3)", "pm2_5_mean": "Daily mean PM2.5 (ug/m3)"},
            title="Dust against PM2.5",
            color_discrete_sequence=[ACCENT],
            hover_data=["date"],
        )
        st.plotly_chart(fig_dust, width="stretch")

    corr = daily_view[["pm2_5_mean", "wind_mean", "dust_mean", "humidity_mean", "temperature_mean"]].corr()
    st.markdown("**Correlation with daily mean PM2.5**")
    st.dataframe(
        corr["pm2_5_mean"].drop("pm2_5_mean").round(2).rename("correlation").to_frame(),
        width="stretch",
    )
    st.caption(
        "Correlation is not causation: wind and dust are both consequences of the same "
        "weather systems that move particulate matter into and out of the city."
    )

# -------------------------------------------------------------------- data
with tab_data:
    st.markdown("**Worst days in the selected period**")
    worst = daily_view.nlargest(20, "pm2_5_mean").copy()
    worst["date"] = worst["date"].dt.strftime("%Y-%m-%d")
    st.dataframe(
        worst[
            ["date", "pm2_5_mean", "pm2_5_max", "pm10_max", "dust_mean",
             "wind_mean", "aqi_max", "aqi_band_max", "dust_event"]
        ].rename(
            columns={
                "date": "Date", "pm2_5_mean": "Mean PM2.5", "pm2_5_max": "Max PM2.5",
                "pm10_max": "Max PM10", "dust_mean": "Dust", "wind_mean": "Wind km/h",
                "aqi_max": "Peak AQI", "aqi_band_max": "Peak band", "dust_event": "Dust event",
            }
        ),
        width="stretch",
        hide_index=True,
    )
    st.download_button(
        "Download the daily table as CSV",
        daily_view.to_csv(index=False).encode(),
        file_name="cairo_air_daily.csv",
        mime="text/csv",
    )

st.caption(
    f"Data: Open-Meteo (CC BY 4.0). Period {daily['date'].min():%d %b %Y} to "
    f"{daily['date'].max():%d %b %Y}, {len(hourly):,} hourly records. "
    "Built by Saad Shalabi."
)

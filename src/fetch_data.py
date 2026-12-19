"""Fetch hourly air quality and weather for Cairo from the Open-Meteo API.

Two endpoints are combined on the timestamp:
  * air quality (CAMS): PM2.5, PM10, dust, and Open-Meteo's own AQI values
  * weather (ERA5 archive): temperature, humidity, wind speed, precipitation

The weather variables are fetched because dust transport and winter inversions
are the two mechanisms that explain most of the bad-air days in Cairo, and both
show up in wind speed and humidity.

Usage
-----
    python src/fetch_data.py                       # start of archive to yesterday
    python src/fetch_data.py --start 2025-01-01    # a shorter window
    python src/fetch_data.py --forecast            # also refresh the 5-day forecast
"""

import argparse
import json
import urllib.parse
import urllib.request
from datetime import date, timedelta

import pandas as pd

from config import (
    AIR_QUALITY_URL,
    AIR_VARIABLES,
    DATA_RAW,
    FORECAST_URL,
    LATITUDE,
    LONGITUDE,
    START_DATE,
    TIMEZONE,
    WEATHER_URL,
    WEATHER_VARIABLES,
)


def get_json(url: str, params: dict) -> dict:
    query = urllib.parse.urlencode(params)
    with urllib.request.urlopen(f"{url}?{query}", timeout=90) as response:
        return json.loads(response.read().decode())


def fetch_air(start: str, end: str) -> pd.DataFrame:
    payload = get_json(
        AIR_QUALITY_URL,
        {
            "latitude": LATITUDE,
            "longitude": LONGITUDE,
            "start_date": start,
            "end_date": end,
            "hourly": ",".join(AIR_VARIABLES),
            "timezone": TIMEZONE,
        },
    )
    frame = pd.DataFrame(payload["hourly"])
    frame["time"] = pd.to_datetime(frame["time"])
    return frame


def fetch_weather(start: str, end: str) -> pd.DataFrame:
    payload = get_json(
        WEATHER_URL,
        {
            "latitude": LATITUDE,
            "longitude": LONGITUDE,
            "start_date": start,
            "end_date": end,
            "hourly": ",".join(WEATHER_VARIABLES),
            "timezone": TIMEZONE,
        },
    )
    frame = pd.DataFrame(payload["hourly"])
    frame["time"] = pd.to_datetime(frame["time"])
    return frame


def fetch_forecast(days: int = 5) -> pd.DataFrame:
    """Hourly PM2.5 forecast for the next few days."""
    payload = get_json(
        FORECAST_URL,
        {
            "latitude": LATITUDE,
            "longitude": LONGITUDE,
            "hourly": "pm2_5,pm10,dust,us_aqi",
            "forecast_days": days,
            "timezone": TIMEZONE,
        },
    )
    frame = pd.DataFrame(payload["hourly"])
    frame["time"] = pd.to_datetime(frame["time"])
    return frame


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch Cairo air quality data")
    parser.add_argument("--start", default=START_DATE)
    parser.add_argument("--end", default=str(date.today() - timedelta(days=1)))
    parser.add_argument("--forecast", action="store_true")
    args = parser.parse_args()

    print(f"Fetching air quality {args.start} to {args.end} ...")
    air = fetch_air(args.start, args.end)
    print(f"Fetching weather {args.start} to {args.end} ...")
    weather = fetch_weather(args.start, args.end)

    merged = air.merge(weather, on="time", how="left").sort_values("time")
    target = DATA_RAW / "cairo_air_hourly.csv"
    merged.to_csv(target, index=False)
    print(f"Wrote {target} ({len(merged):,} rows, {merged['time'].min()} to {merged['time'].max()})")

    if args.forecast:
        forecast = fetch_forecast()
        forecast_target = DATA_RAW / "cairo_forecast.csv"
        forecast.to_csv(forecast_target, index=False)
        print(f"Wrote {forecast_target} ({len(forecast):,} rows)")


if __name__ == "__main__":
    main()

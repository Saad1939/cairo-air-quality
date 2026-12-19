"""Turn the raw hourly feed into the tables the dashboard and report use.

Steps:
  1. Parse timestamps and add calendar columns.
  2. Compute a US-EPA style AQI from PM2.5 using the published breakpoints, so the
     project shows how the index is built rather than treating it as a given.
     The result is compared with the AQI value the API returns, as a check.
  3. Build a daily table: means, maxima, hours above the WHO 24-hour guideline,
     and a flag for sustained dust events.
  4. Write hourly parquet, daily CSV and the cleaned forecast.

Run:  python src/build_dataset.py
"""

import pandas as pd

from config import (
    AQI_BREAKPOINTS,
    DATA_PROCESSED,
    DATA_RAW,
    DUST_EVENT_HOURS,
    DUST_EVENT_PM10,
    WHO_24H_GUIDELINE,
)


def aqi_from_pm25(concentration: float) -> float:
    """US EPA AQI for a PM2.5 concentration, piecewise linear between breakpoints."""
    if pd.isna(concentration):
        return float("nan")
    for c_low, c_high, i_low, i_high, _ in AQI_BREAKPOINTS:
        if concentration <= c_high:
            return round((i_high - i_low) / (c_high - c_low) * (concentration - c_low) + i_low)
    return 500.0


def aqi_band(aqi: float) -> str:
    if pd.isna(aqi):
        return "Unknown"
    for _, _, i_low, i_high, label in AQI_BREAKPOINTS:
        if aqi <= i_high:
            return label
    return "Hazardous"


def build_hourly() -> pd.DataFrame:
    hourly = pd.read_csv(DATA_RAW / "cairo_air_hourly.csv", parse_dates=["time"])
    hourly = hourly.dropna(subset=["pm2_5"]).copy()

    hourly["date"] = hourly["time"].dt.date
    hourly["year"] = hourly["time"].dt.year
    hourly["month"] = hourly["time"].dt.month
    hourly["month_name"] = hourly["time"].dt.strftime("%b")
    hourly["hour"] = hourly["time"].dt.hour
    hourly["weekday"] = hourly["time"].dt.day_name()
    # EPA defines the PM2.5 index on a 24-hour average, so the headline AQI uses a
    # trailing 24-hour mean. The hourly value is kept for "right now" readings.
    hourly["aqi_pm25"] = hourly["pm2_5"].map(aqi_from_pm25)
    rolling_mean = hourly["pm2_5"].rolling(24, min_periods=12).mean()
    hourly["aqi_pm25_24h"] = rolling_mean.map(aqi_from_pm25)
    hourly["aqi_band"] = hourly["aqi_pm25_24h"].map(aqi_band)
    hourly["above_who_24h"] = hourly["pm2_5"] > WHO_24H_GUIDELINE
    return hourly


def build_daily(hourly: pd.DataFrame) -> pd.DataFrame:
    daily = (
        hourly.groupby("date")
        .agg(
            pm2_5_mean=("pm2_5", "mean"),
            pm2_5_max=("pm2_5", "max"),
            pm10_mean=("pm10", "mean"),
            pm10_max=("pm10", "max"),
            dust_mean=("dust", "mean"),
            aqi_max=("aqi_pm25_24h", "max"),
            hours_above_who=("above_who_24h", "sum"),
            hours_pm10_over_150=("pm10", lambda s: int((s > DUST_EVENT_PM10).sum())),
            wind_mean=("wind_speed_10m", "mean"),
            temperature_mean=("temperature_2m", "mean"),
            humidity_mean=("relative_humidity_2m", "mean"),
            precipitation_sum=("precipitation", "sum"),
        )
        .reset_index()
    )
    for column in ["pm2_5_mean", "pm2_5_max", "pm10_mean", "pm10_max", "dust_mean"]:
        daily[column] = daily[column].round(1)
    daily["wind_mean"] = daily["wind_mean"].round(1)
    daily["temperature_mean"] = daily["temperature_mean"].round(1)
    daily["humidity_mean"] = daily["humidity_mean"].round(0)
    daily["precipitation_sum"] = daily["precipitation_sum"].round(1)
    daily["aqi_max"] = daily["aqi_max"].astype("Int64")
    daily["aqi_band_max"] = daily["aqi_max"].map(aqi_band)
    daily["dust_event"] = daily["hours_pm10_over_150"] >= DUST_EVENT_HOURS
    daily["above_who_daily"] = daily["pm2_5_mean"] > WHO_24H_GUIDELINE
    daily["date"] = pd.to_datetime(daily["date"])
    return daily


def build_forecast() -> pd.DataFrame | None:
    path = DATA_RAW / "cairo_forecast.csv"
    if not path.exists():
        return None
    forecast = pd.read_csv(path, parse_dates=["time"])
    forecast["aqi_pm25"] = forecast["pm2_5"].map(aqi_from_pm25)
    forecast["aqi_band"] = forecast["aqi_pm25"].map(aqi_band)
    return forecast


def main() -> None:
    hourly = build_hourly()
    daily = build_daily(hourly)
    forecast = build_forecast()

    hourly.to_parquet(DATA_PROCESSED / "hourly.parquet", index=False)
    daily.to_csv(DATA_PROCESSED / "daily.csv", index=False)
    if forecast is not None:
        forecast.to_csv(DATA_PROCESSED / "forecast.csv", index=False)

    # Validation: how close is the computed AQI to the one the API returns?
    both = hourly.dropna(subset=["us_aqi"])
    diff_24h = (both["aqi_pm25_24h"] - both["us_aqi"]).abs()
    diff_now = (both["aqi_pm25"] - both["us_aqi"]).abs()
    print(f"Hourly rows: {len(hourly):,}  ({hourly['time'].min()} to {hourly['time'].max()})")
    print(f"Days: {len(daily):,}")
    print(f"AQI from 24h mean vs API: median abs difference {diff_24h.median():.0f}, "
          f"share within 10 points {(diff_24h <= 10).mean():.1%}")
    print(f"AQI from hourly value vs API: median abs difference {diff_now.median():.0f}, "
          f"share within 10 points {(diff_now <= 10).mean():.1%}")
    print(f"Dust event days: {int(daily['dust_event'].sum())}")
    print(f"Days above WHO 24h guideline: {int(daily['above_who_daily'].sum())} "
          f"({daily['above_who_daily'].mean():.1%} of days)")
    print(f"Wrote {DATA_PROCESSED / 'hourly.parquet'} and {DATA_PROCESSED / 'daily.csv'}")


if __name__ == "__main__":
    main()

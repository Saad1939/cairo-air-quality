"""Settings for the Cairo air quality monitor.

Data source: Open-Meteo (https://open-meteo.com), which serves CAMS air quality
data and ERA5 weather. No API key is needed for either endpoint.
"""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATA_RAW = PROJECT_ROOT / "data" / "raw"
DATA_PROCESSED = PROJECT_ROOT / "data" / "processed"
REPORTS = PROJECT_ROOT / "reports"
FIGURES = REPORTS / "figures"

for folder in (DATA_RAW, DATA_PROCESSED, REPORTS, FIGURES):
    folder.mkdir(parents=True, exist_ok=True)

# Cairo city centre. The API returns the nearest grid cell, about 30.0 N 31.2 E.
LATITUDE = 30.0444
LONGITUDE = 31.2357
LOCATION_NAME = "Cairo"
TIMEZONE = "Africa/Cairo"

# The archive starts here. Three years gives two full seasonal cycles plus the
# current year, which is what the monthly and hour-of-day patterns need.
START_DATE = "2024-01-01"

AIR_QUALITY_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"
WEATHER_URL = "https://archive-api.open-meteo.com/v1/archive"
FORECAST_URL = "https://air-quality-api.open-meteo.com/v1/air-quality"

AIR_VARIABLES = ["pm2_5", "pm10", "dust", "us_aqi", "european_aqi"]
WEATHER_VARIABLES = ["temperature_2m", "relative_humidity_2m", "wind_speed_10m", "precipitation"]

# WHO 2021 air quality guidelines for PM2.5.
WHO_ANNUAL_GUIDELINE = 5.0     # ug/m3, annual mean
WHO_24H_GUIDELINE = 15.0       # ug/m3, 24-hour mean

# A sustained dust event: PM10 well above normal with dust in the same hours.
DUST_EVENT_PM10 = 150.0        # ug/m3 hourly PM10
DUST_EVENT_HOURS = 6           # hours in a day above the threshold

# US EPA AQI breakpoints for PM2.5 (24-hour concentration, ug/m3).
AQI_BREAKPOINTS = [
    (0.0, 9.0, 0, 50, "Good"),
    (9.1, 35.4, 51, 100, "Moderate"),
    (35.5, 55.4, 101, 150, "Unhealthy for sensitive groups"),
    (55.5, 125.4, 151, 200, "Unhealthy"),
    (125.5, 225.4, 201, 300, "Very unhealthy"),
    (225.5, 325.4, 301, 500, "Hazardous"),
]

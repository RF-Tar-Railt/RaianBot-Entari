from __future__ import annotations

import platform
from datetime import UTC, datetime
from pathlib import Path

from entari_plugin_htmlrender import HtmlRenderer, RasterOptions, RenderedImage, TemplateRef

from .data import HeWeatherData
from .model import Air, Daily, Hourly, HourlyType

asset_path = Path(__file__).resolve().parents[2] / "assets"


async def render(
    renderer: HtmlRenderer,
    weather: HeWeatherData,
    hourly_type: HourlyType,
) -> RenderedImage:
    current_hour = datetime.now().hour
    air = None
    if weather.air:
        if weather.air.now:
            air = add_tag_color(weather.air.now)
    variables = {
        "now": weather.now.now,
        "days": add_date(weather.daily.daily),
        "city": weather.name,
        "warnings": weather.warning.warning if weather.warning and weather.warning.warning else [],
        "air": air,
        "hours": add_hour_data(weather.hourly.hourly, hourly_type),
        "is_night": current_hour < 6 or current_hour >= 18,
    }

    return await renderer.rasterize_template(
        TemplateRef(asset_path, "templates/weather.html"),
        variables,
        raster=RasterOptions(width=1000, format="jpeg", quality=80),
    )


def add_hour_data(hourly: list[Hourly], hourly_type: int):
    min_temp = min([int(hour.temp) for hour in hourly])
    high = max([int(hour.temp) for hour in hourly])
    low = int(min_temp - (high - min_temp))
    for hour in hourly:
        date_time = datetime.fromisoformat(hour.fxTime)
        if platform.system() == "Windows":
            hour.hour = date_time.strftime("%#I%p")
        else:
            hour.hour = date_time.strftime("%-I%p")
        if high == low:
            hour.temp_percent = "100px"
        else:
            hour.temp_percent = f"{int((int(hour.temp) - low) / (high - low) * 100)}px"
    if hourly_type == HourlyType.current_12h:
        hourly = hourly[:12]
    if hourly_type == HourlyType.current_24h:
        hourly = hourly[::2]
    return hourly


def add_date(daily: list[Daily]):
    week_map = [
        "周日",
        "周一",
        "周二",
        "周三",
        "周四",
        "周五",
        "周六",
    ]

    for day in daily:
        date = day.fxDate.split("-")
        _year = int(date[0])
        _month = int(date[1])
        _day = int(date[2])
        week = int(datetime(_year, _month, _day, 0, 0, tzinfo=UTC).strftime("%w"))
        day.week = week_map[week] if day != 0 else "今日"
        day.date = f"{_month}月{_day}日"

    return daily


def add_tag_color(air: Air):
    color = {
        "优": "#95B359",
        "良": "#A9A538",
        "轻度污染": "#E0991D",
        "中度污染": "#D96161",
        "重度污染": "#A257D0",
        "严重污染": "#D94371",
    }
    air.tag_color = color[air.category]
    return air

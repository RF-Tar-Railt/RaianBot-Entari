from __future__ import annotations

from arclet.alconna import Alconna, Args, CommandMeta, Field
from arclet.entari import Image, MessageChain, Session, command, metadata, plugin
from entari_plugin_htmlrender import HtmlRenderer
from entari_plugin_llm import LLMToolEvent

from .data import CityNotFoundError, HeWeather, QWeatherConfig
from .render import render

metadata(
    name="天气查询",
    author=[{"name": "RF-Tar-Railt", "email": "rf_tar_railt@qq.com"}],
    version="0.1.0",
    description="和风天气",
    config=QWeatherConfig,
)

cmd = Alconna(
    "天气",
    Args["city?", str, Field(unmatch_tips=lambda x: f"请输入城市名字，而不是{x}")],
    meta=CommandMeta("查询某个城市的天气", example="$天气 北京\n$北京天气"),
)
# cmd.shortcut(
#     "(?P<city>.+)天气",
#     {
#         "fuzzy": False,
#         "prefix": True,
#         "command": "天气 {city}",
#         "humanized": "<城市>天气"
#     },
# )

weather_disp = command.mount(cmd, skip_for_unmatch=False).as_execute()

cfg = plugin.plugin_config(QWeatherConfig)


heweather = HeWeather(cfg)
hourlytype = cfg.hourlytype


@weather_disp.handle(label="天气")
async def weather(session: Session, city: command.Match[str], renderer: HtmlRenderer):
    """查询和风天气"""
    if city.available:
        city_name = city.result
    else:
        resp = await session.prompt("请输入地点名称：\n如 [回复机器人] 北京", timeout=30)
        if not resp:
            return
        city_name = resp.extract_plain_text()
    try:
        data = await heweather.load_data(city_name)
    except CityNotFoundError:
        return "地点是...空气吗?? >_<"

    image = await render(renderer, data, hourlytype)
    return MessageChain(Image.of(raw=image.data, mime="image/jpeg"))


tools = plugin.dispatch(LLMToolEvent)


@tools
async def query_weather(city_name: str):
    """获取指定城市的天气信息

    如果用户未给出指定城市名称，需要询问用户

    Args:
        city_name: 城市名

    Returns:
        str | dict: 结构化 json 数据
    """
    try:
        data = await heweather.load_data(city_name)
    except CityNotFoundError:
        return "地点是...空气吗?? >_<"
    return data.model_dump()

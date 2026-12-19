"""Scene registry. Add any new fun scene here to extend Kindle AI Canvas!"""

from datetime import datetime
from typing import Callable
from PIL import Image

from generator.ai_client import AIClient
from generator.weather import WeatherInfo
from generator.scenes.art_frame import render_art_frame
from generator.scenes.dashboard import render_dashboard
from generator.scenes.literary_clock import render_literary_clock
from generator.scenes.news_more import render_news_more
from generator.scenes.stock_board import render_stock_board

SceneFunc = Callable[[datetime, WeatherInfo, AIClient], Image.Image]

SCENES: dict[str, SceneFunc] = {
    "dashboard": render_dashboard,
    "news_more": render_news_more,
    "art_frame": render_art_frame,
    "literary_clock": render_literary_clock,
    "stock_board": render_stock_board,
}


def pick_scene_by_time(now: datetime) -> str:
    """Automatic schedule: Morning Dashboard -> Daytime AI Art -> Night Literary Clock."""
    hour = now.hour
    if 6 <= hour < 11:
        return "dashboard"
    if 11 <= hour < 21:
        return "art_frame"
    return "literary_clock"

from typing import Protocol
from pathlib import Path

from arclet.letoderea import Depends
from entari_plugin_htmlrender import HtmlRenderer, RasterOptions, RenderedImage
from entari_plugin_htmlrender.resources import FileResourceRef


class md2img(Protocol):
    async def __call__(self, markdown: str, width: int = 800, height: int | None = None) -> RenderedImage:
        ...


def md2img_getter() -> md2img:
    async def _render(renderer: HtmlRenderer):
        async def wrapper(markdown: str, width: int = 800, height: int | None = None):
            return await renderer.rasterize_markdown(
                markdown,
                raster=RasterOptions(width=width, height=height, format="jpeg"),
            )
        return wrapper
    return Depends(_render, cache=True)


class text2img(Protocol):
    async def __call__(self, text: str, width: int = 800, height: int | None = None) -> RenderedImage:
        ...


def text2img_getter() -> text2img:
    async def _render(renderer: HtmlRenderer):
        async def wrapper(text: str, width: int = 800, height: int | None = None):
            return await renderer.rasterize_text(
                text,
                stylesheet=FileResourceRef(Path("assets/css/text.css")),
                raster=RasterOptions(width=width, height=height, format="jpeg"),
            )
        return wrapper
    return Depends(_render, cache=True)

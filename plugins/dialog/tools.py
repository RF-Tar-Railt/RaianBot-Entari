from arclet.alconna import command_manager
from arclet.entari import Image, MessageChain, Session

from entari_plugin_llm import register_tool
from entari_plugin_htmlrender import HtmlRenderer, RasterOptions


@register_tool
async def ask_user_for_argument(session: Session, prompt: str, timeout: int = 120):
    """
    向用户询问参数并等待

    Args:
        session (Session): 当前会话对象
        prompt (str): 询问提示语
        timeout (int): 超时时间，单位秒
    Returns:
        str: 用户输入的参数
        null: 等待超时或用户未输入
    """
    resp = await session.prompt(prompt, timeout=timeout)
    if not resp:
        return "未提供必要的信息，无法继续操作"
    return resp.extract_plain_text()


@register_tool
async def list_command():
    """如果用户输入了是一个看似需要执行的指令，通过该工具列出所有可用的指令，方便模型选择。

    Returns:
        str: 返回一个字符串，列出所有可用的指令。
    """
    return command_manager.all_command_help()


@register_tool
async def get_command_help(command_name: str):
    """获取指定指令的帮助信息, 以便模型了解如何使用该指令。

    Args:
        command_name (str): 指令名称。

    Returns:
        str: 返回该指令的帮助信息。
    """
    return (
        command_manager.get_command(command_name)
        .get_help()
        .replace("&#91;", "[")
        .replace("&#93;", "]")
        .replace("&lt;", "<")
        .replace("&gt;", ">")
    )


@register_tool
async def execute_command(session: Session, command_string: str, send_result: bool = True) -> str:
    """执行指定的指令，可以调用多次。例如某个指令可以返回一个中间结果，模型可以根据中间结果再调用其他指令。

    Args:
        session (Session): 当前会话对象。
        command_string (str): 指令字符串，不需要带命令前缀。
        send_result (bool): 是否将指令执行结果发送给用户，一般在确定指令返回的是最终结果后再设置为 True。
    Returns:
        str: 指令执行结果中的字符串。
    """
    result = await session.execute(command_string)
    if result:
        if send_result:
            await session.send(result)
        return MessageChain(result).display()
    return ""


@register_tool
async def render_html(session: Session, renderer: HtmlRenderer, html: str, width: int = 800, height: int = 600) -> bool:
    """将 HTML 渲染为图片并发送给用户。

    Args:
        session (Session): 当前会话对象。
        renderer (HtmlRenderer): HTML 渲染器实例。
        html (str): 要渲染的 HTML 内容。
        width (int): 渲染图片的宽度。
        height (int): 渲染图片的高度。
    Returns:
        bool: 图片是否成功发送给用户。
    """
    image = await renderer.rasterize_html(
        html, raster=RasterOptions(width=width, height=height)
    )
    try:
        res = await session.send([Image.of(raw=image.data, width=image.width, height=image.height, name="rendered-html")])
    except Exception as e:
        return False
    return not not res


@register_tool
async def render_markdown(session: Session, renderer: HtmlRenderer, markdown: str, width: int = 800, height: int = 600) -> bool:
    """将 Markdown 渲染为图片并发送给用户。

    Args:
        session (Session): 当前会话对象。
        renderer (HtmlRenderer): HTML 渲染器实例。
        markdown (str): 要渲染的 Markdown 内容。
        width (int): 渲染图片的宽度。
        height (int): 渲染图片的高度。
    Returns:
        bool: 图片是否成功发送给用户。
    """
    markdown = (
            "<style>html, body { margin: 0; padding: 0; background-color: #fff; }</style>\n\n"
            + markdown
    )
    image = await renderer.rasterize_markdown(
        markdown,
        raster=RasterOptions(width=width, height=height),
    )
    try:
        res = await session.send([Image.of(raw=image.data, width=image.width, height=image.height, name="rendered-markdown")])
    except Exception as e:
        return False
    return not not res


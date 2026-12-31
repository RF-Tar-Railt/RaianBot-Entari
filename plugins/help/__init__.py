import random

from arclet.alconna import Alconna, Args, CommandMeta, Field, command_manager
from arclet.alconna.tools.formatter import MarkdownTextFormatter
from arclet.entari import Entari, MessageChain, Ready, Session, command, metadata, plugin
from arclet.entari.event.command import CommandOutput
from satori.element import Custom, Image
from tarina import lang

from core.image import md2img, md2img_getter

metadata(
    "帮助",
    author=[{"name": "RF-Tar-Railt", "email": "rf_tar_railt@qq.com"}],
    description="展示所有命令的帮助(菜单)",
    readme="""
# 帮助指令

该插件提供查看所有命令帮助的功能等。

## 使用

- 查看所有命令帮助: `帮助` 或 `菜单`
- 查看指定命令帮助: `帮助 [id|name]` 或 `菜单 [id|name]`
""",
)


cmd_help = Alconna(
    "帮助",
    Args[
        "query#选择某条命令的id或者名称查看具体帮助;/?",
        str,
        Field(
            "",
            completion=lambda: f"试试 {random.randint(0, len(command_manager.get_commands()))}",
            unmatch_tips=lambda x: f"预期输入为某个命令的id或者名称，而不是 {x}\n例如：/帮助 0",
        ),
    ],
    meta=CommandMeta("查看帮助"),
)
cmd_help.shortcut(r"帮助(\d+)", {"prefix": True, "args": ["{0}"]})
cmd_help.shortcut("菜单", {"prefix": True})


help_disp = command.mount(cmd_help, skip_for_unmatch=False).as_execute()


@help_disp.handle(label="帮助菜单")
async def help_send(session: Session, query: str, app: Entari, render: md2img = md2img_getter()):
    if not query:
        md = f"""\
# {session.account.self_info.user.name or "莱安"} {session.account.self_id} 帮助菜单
#{lang.require("manager", "help_header")}

命令前缀：{app.config.basic.prefix}

| id  | 命令 | 介绍 | 备注 |
| --- | --- | --- | --- |
"""
        cmds = list(filter(lambda x: not x.meta.hide, command_manager.get_commands()))
        command_string = "\n".join(
            (
                f"| {index} | {slot.name.replace('|', '&#124;').replace('[', '&#91;')} | "
                f"{slot.meta.description} | {slot.meta.usage.splitlines()[0] if slot.meta.usage else None} |"
            )
            for index, slot in enumerate(cmds)
        )
        md += command_string
        md += """
---
* 输入'命令名 --help' 查看特定命令的语法

* 部分情况下需要先 @机器人本身 才能使用指令（例如当本 bot携带 机器人 标识时）

* 想给点饭钱的话，这里有赞助链接：https://afdian.net/@rf_tar_railt

* 更多功能待开发，如有特殊需求可以向 3165388245 询问, 或前往 122680593 交流
"""
        if session.account.platform == "qq":
            return MessageChain(Custom("markdown", children=[md]))
        img = await render(md)
        return MessageChain(Image.of(raw=img.data, width=img.width, height=img.height, name="help"))
    if query.isdigit():
        cmds = list(command_manager.all_command_raw_help().keys())
        text = command_manager.get_command(cmds[int(query)]).get_help()
    else:
        cmds = list(
            filter(
                lambda x: query in x,
                command_manager.all_command_raw_help().keys(),
            )
        )
        text = command_manager.get_command(cmds[0]).get_help()
    if session.account.platform == "qq":
        return MessageChain(
            Custom(
                "markdown",
                children=[text.replace("&#91;", "[").replace("&#93;", "]").replace("&lt;", "<").replace("&gt;", ">")],
            )
        )
    img = await render(text)
    return MessageChain(Image.of(raw=img.data, width=img.width, height=img.height, name=f"help_{query}"))


@plugin.listen(CommandOutput)
async def convert_md_to_img(event: CommandOutput, render: md2img = md2img_getter()):
    if event.type == "help":
        if event.session.account.platform == "qq":
            return MessageChain(
                Custom(
                    "markdown",
                    children=[
                        event.content.replace("&#91;", "[")
                        .replace("&#93;", "]")
                        .replace("&lt;", "<")
                        .replace("&gt;", ">")
                    ],
                )
            )
        img = await render(event.content)
        return MessageChain(Image.of(raw=img.data, width=img.width, height=img.height, name=f"help_{event.session.account.platform}"))


@plugin.listen(Ready)
async def on_ready():
    for cmd in command_manager.get_commands():

        def _recover(_path=cmd.path, _formatter=cmd.formatter):
            try:
                cmd_ = command_manager.get_command(_path)
                cmd_.formatter = _formatter
            except ValueError:
                pass

        md_formatter = MarkdownTextFormatter()
        md_formatter.data = cmd.formatter.data.copy()
        md_formatter.ignore_names = cmd.formatter.ignore_names.copy()
        cmd.formatter = md_formatter
        plugin.collect_disposes(_recover)

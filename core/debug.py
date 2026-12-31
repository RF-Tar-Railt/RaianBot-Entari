from __future__ import annotations

from arclet.entari import Entari, MessageCreatedEvent, Session, command, plugin
from arclet.entari.event.send import SendResponse
from arclet.entari.filter import admins
from arclet.letoderea import BLOCK
from entari_plugin_database import AsyncSession, select
from entari_plugin_user.models import Bind, User
from sqlalchemy import func

from .utils import logger


@plugin.listen(MessageCreatedEvent, priority=0)
async def protect(sess: Session):
    try:
        if sess.account.platform in ("onebot", "milky") and sess.event.user and sess.event.user.id == "3382510837":
            return BLOCK
    except Exception as e:
        logger.warning(f"保护机制异常: {e!r}")


@plugin.listen(MessageCreatedEvent, priority=1)
async def record_recv(app: Entari):
    try:
        recv = await app.cache.get("recv", 0)
        await app.cache.set("recv", recv + 1)
    except Exception as e:
        logger.warning(f"记录接收消息数异常: {e!r}")


@plugin.listen(SendResponse, priority=1)
async def record_sent(app: Entari):
    try:
        sent = await app.cache.get("sent", 0)
        await app.cache.set("sent", sent + 1)
    except Exception as e:
        logger.warning(f"记录发送消息数异常: {e!r}")


@command.command("调试", "显示调试信息")
@admins()
async def debug(sess: Session, app: Entari, db_sess: AsyncSession):
    async with db_sess.begin():
        stmt = (
            select(func.count("*"))
            .select_from(User)
            .join(Bind, User.id == Bind.bind_id)
            .where(Bind.platform == sess.account.platform)
        )
        user_count = await db_sess.scalar(stmt)
    if sess.account.platform in ("onebot", "milky"):
        guilds = [guild async for guild in sess.account.guild_list()]
        channels = [channel for guild in guilds async for channel in sess.account.channel_list(guild.id)]
        text = f"{len(guilds)} | {len(channels)}"
    else:
        text = "N/A"
    return (
        f"{sess.account.self_info.user.name or sess.account.self_info.platform} ({sess.account.self_id}) 调试信息\n"
        f"当前共加载模块：      {len(plugin.get_plugins())} 个\n"
        f"当前共加入群与频道：  {text} 个\n"
        f"参与机器人交互的用户：{user_count} 人\n"
        f"自启动后共收到消息：  {await app.cache.get('recv', 0)} 条\n"
        f"自启动后共发出消息：  {await app.cache.get('sent', 0)} 条"
    )

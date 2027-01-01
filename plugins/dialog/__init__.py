import asyncio
import json
import random
import re
from collections import deque
from pathlib import Path

from agno.exceptions import ModelProviderError
from arclet.entari import (
    Entari,
    MessageChain,
    MessageCreatedEvent,
    SendResponse,
    Session,
    Reply,
    listen,
    metadata,
    plugin_config,
    command,
    local_data,
    keeping,
    use
)
from arclet.entari.plugin import find_plugin
from arclet.entari.event.plugin import PluginLoadedSuccess
from arclet.entari.event.base import ReactionAddedEvent
from arclet.letoderea import BLOCK, Contexts
from entari_plugin_llm.event.agent import RunStarted, RunCompleted, RunError, RunCancelled
from entari_plugin_llm.chatlog.format import format_quote_blockquote
from entari_plugin_llm.exception import ModelNotFoundError
from entari_plugin_llm.manager import LLMSessionManager
from entari_plugin_llm.config import _conf as llm_conf
from entari_plugin_user import UserSession
from entari_plugin_user.depends import get_user_session
from satori import ChannelType
from satori.exception import BadRequestException

from .config import DialogConfig
from . import tools
from . import qface

metadata(name="通用模板对话", author=[{"name": "RF-Tar-Railt", "email": "rf_tar_railt@qq.com"}], config=DialogConfig)

root = Path(__file__).parent

with (root / "assets" / "templates.json").open(encoding="utf-8") as f_obj:
    dialog_templates: dict = json.load(f_obj)


RECORD = deque(maxlen=16)
_conf = plugin_config(DialogConfig)


channel_full_amount_file = local_data.get_data_file("dialog", "allow_full_amount.json")


def _load_data() -> dict:
    if channel_full_amount_file.exists():
        with channel_full_amount_file.open("r", encoding="utf-8") as f:
            return json.load(f)
    return {}


def _save_data(data: dict):
    with channel_full_amount_file.open("w+", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


full_amount: dict[str, list[str]] = keeping(
    "full_amount", obj_factory=_load_data, dispose=_save_data
)


@command.command("全量对话 <switch:开启|关闭|bool>", "开启/关闭全量对话模式")
async def full_amount_command(sess: Session, switch: str | bool):
    """开启/关闭全量对话模式"""
    if isinstance(switch, str):
        switch = switch == "开启"
    token = f"{sess.account.platform}_{sess.account.self_id}"
    if switch:
        full_amount.setdefault(token, []).append(sess.channel.id)
        await sess.send("已开启全量对话模式")
    else:
        full_amount.setdefault(token, []).remove(sess.channel.id)
        await sess.send("已关闭全量对话模式")


@listen(SendResponse)
async def _record(event: SendResponse):
    if event.result and event.session:
        RECORD.append(event.session.event.sn)


@listen(MessageCreatedEvent, priority=18, label="AI-对话")
async def dialog(sess: Session[MessageCreatedEvent], app: Entari):
    content = sess.elements.extract_plain_text().strip()
    ans: str | None = None
    nickname = app.config.basic.nickname or "莱安"
    if content == nickname:
        ans = random.choice(dialog_templates["default"])
    elif content.startswith(nickname):
        for pattern, answers in dialog_templates["patterns"].items():
            if re.fullmatch(pattern, content[len(nickname) :].strip()):
                ans = random.choice(answers)
                break
    if ans:
        await sess.send(ans)
        return BLOCK


@listen(MessageCreatedEvent, priority=19, label="AI-对话")
async def llm_dialog(
    sess: UserSession, ctx: Contexts, app: Entari, reply: Reply | None = None,
    is_reply_me: bool = False, is_notice_me: bool = False
):
    """利用 LLM 进行对话"""
    if sess.session.event.sn in RECORD:
        return BLOCK
    content = sess.session.elements
    nickname = app.config.basic.nickname or "莱安"
    tome = False
    if is_reply_me or is_notice_me:
        tome = True
    elif content.startswith(nickname):
        content = content.removeprefix(nickname)
        tome = True
    elif sess.session.channel.id in full_amount.get(f"{sess.account.platform}_{sess.account.self_id}", []) and random.random() < 0.1:
        pass
    elif random.random() < llm_conf.get_chance_of(sess.session):
        pass
    else:
        return BLOCK
    if _conf.noticeme_filter_qqbot and is_notice_me and sess.account.adapter == "qqbot":
        return BLOCK
    try:
        answer = await LLMSessionManager.chat(
            content,
            session=sess,
            ctx=ctx,
            addressed=tome,
            quote_text=await format_quote_blockquote(sess.session, reply) if reply else None,
        )
        await LLMSessionManager.send_answer(sess, answer, ctx)
    except (RuntimeError, ModelNotFoundError, ModelProviderError) as e:
        await sess.send(MessageChain(str(e)))
    return BLOCK


@listen(ReactionAddedEvent, priority=19, label="AI-对话")
async def llm_dialog_reaction(sess: Session, ctx: Contexts, event: ReactionAddedEvent):
    origin = await sess.message_get(event.message.id)
    if not origin.user or origin.user.id != sess.account.self_id:
        return BLOCK
    if random.random() < 0.1:
        return BLOCK
    face_id = event.emoji.id
    face = qface.query(face_id)
    if face:
        reaction = f"{face['qDes']}({face_id})"
    else:
        reaction = face_id
    try:
        user_sess = await get_user_session(sess)
        answer = await LLMSessionManager.chat(
            MessageChain(f"[用户对你的消息 {origin.content!r} 做了表情反应: {reaction}]"),
            session=user_sess,
            ctx=ctx,
            addressed=True
        )
        await LLMSessionManager.send_answer(user_sess, answer, ctx)
    except (RuntimeError, ModelNotFoundError, ModelProviderError) as e:
        await sess.send(MessageChain(str(e)))
    return BLOCK


@listen(PluginLoadedSuccess)
async def _hook(event: PluginLoadedSuccess):
    if event.plugin_id == "entari_plugin_llm.handlers.chat":
        if plg := find_plugin("entari_plugin_llm.handlers.chat"):
            if tasks := plg.disable():
                await asyncio.wait(tasks)


@use(RunStarted)
async def _assign_reaction_start(sess: Session | None = None):
    if not sess or not isinstance(sess.event, MessageCreatedEvent):
        return
    if sess.account.adapter in ("onebot", "milky") and sess.channel.type == ChannelType.TEXT and sess.user.id != sess.account.self_id:
        try:
            await sess.reaction_create("289")
        except BadRequestException:
            pass


@use(RunCompleted)
async def _assign_reaction_finish(sess: Session | None = None):
    if not sess or not isinstance(sess.event, MessageCreatedEvent):
        return
    if sess.account.adapter in ("onebot", "milky") and sess.channel.type == ChannelType.TEXT and sess.user.id != sess.account.self_id:
        try:
            await sess.reaction_delete("289")
        except BadRequestException:
            pass
        try:
            await sess.reaction_create("478")
        except BadRequestException:
            pass


@use(RunError)
async def _assign_reaction_error(sess: Session | None = None):
    if not sess or not isinstance(sess.event, MessageCreatedEvent):
        return
    if sess.account.adapter in ("onebot", "milky") and sess.channel.type == ChannelType.TEXT and sess.user.id != sess.account.self_id:
        try:
            await sess.reaction_delete("289")
        except BadRequestException:
            pass
        try:
            await sess.reaction_create("357")
        except BadRequestException:
            pass


@use(RunCancelled)
async def _assign_reaction_cancel(sess: Session | None = None):
    if not sess or not isinstance(sess.event, MessageCreatedEvent):
        return
    if sess.account.adapter in ("onebot", "milky") and sess.channel.type == ChannelType.TEXT and sess.user.id != sess.account.self_id:
        try:
            await sess.reaction_delete("289")
        except BadRequestException:
            pass
        try:
            await sess.reaction_create("479")
        except BadRequestException:
            pass

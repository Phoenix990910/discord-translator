"""디스코드 번역 봇.

- 모든 채팅 아래에 봇이 🌐 번역 버튼을 단다 → 누른 사람의 디스코드 앱 언어로, 그 사람에게만 번역을 보여줌
- 메시지 우클릭 → 앱 → 번역 → 내 디스코드 언어로 번역 (나에게만 보임)
"""

import asyncio
import json
import logging
import os
from collections import OrderedDict

import aiohttp
import discord
from discord import app_commands
from dotenv import load_dotenv

from languages import LANG_INFO, MENU_LANGUAGES, lang_for_locale
from translator import TranslationError, keep_warm, make_session, translate

# 실행 위치와 상관없이 bot.py 와 같은 폴더의 .env 를 읽는다 (실행 위치의 .env 도 확인)
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_PATH = os.path.join(BASE_DIR, ".env")
load_dotenv(ENV_PATH)
load_dotenv(os.path.join(os.getcwd(), ".env"))

TOKEN_NAMES = ("DISCORD_TOKEN", "TOKEN", "BOT_TOKEN", "DISCORD_BOT_TOKEN")
TOKEN = next(
    (v.strip().strip('"').strip("'") for v in (os.getenv(n) for n in TOKEN_NAMES) if v and v.strip()),
    "",
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("translator")

MAX_INPUT = 4900  # Google 번역 1회 요청 한도(5000자)보다 약간 작게
EMBED_LIMIT = 4096
VIEW_TIMEOUT = 14 * 60  # 상호작용 토큰은 15분 동안만 유효
BUTTON_PREFIX = "tr"
QUICK_REPLY_SECONDS = 2.2  # 이 시간 안에 번역이 끝나면 "생각 중" 없이 바로 보낸다

ERROR_TEXT = "⚠️ 번역 서비스에 연결하지 못했어요. 잠시 후 다시 시도해 주세요."

# 같은 메시지·언어 번역 결과를 재사용해서 무료 번역 한도를 아낀다
_cache: OrderedDict[tuple[int, str], str] = OrderedDict()
_CACHE_LIMIT = 2000

# 버튼을 달 때 원문을 저장해 두고, 버튼을 누르면 디스코드에 다시 요청하지 않고 바로 쓴다
_originals: OrderedDict[int, discord.Message] = OrderedDict()
_ORIGINALS_LIMIT = 5000


class TranslatorBot(discord.Client):
    session: aiohttp.ClientSession

    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True  # 버튼을 눌렀을 때 원문을 읽기 위해 필요
        super().__init__(intents=intents)
        self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        self.session = make_session()
        self._warm_task = asyncio.create_task(keep_warm(self.session))
        self.tree.add_command(app_commands.ContextMenu(name="번역", callback=translate_menu))
        synced = await self.tree.sync()
        log.info("명령어 %d개 등록됨", len(synced))

    async def close(self):
        if hasattr(self, "_warm_task"):
            self._warm_task.cancel()
        if hasattr(self, "session"):
            await self.session.close()
        await super().close()


client = TranslatorBot()


# ── 사용자별 기본 번역 언어 ──────────────────────────────────
# 번역 아래 메뉴에서 언어를 고르면 그 사람의 기본 언어로 기억한다 (봇을 재시작해도 유지)

PREFS_PATH = os.path.join(BASE_DIR, "user_languages.json")


def _load_prefs() -> dict[str, str]:
    try:
        with open(PREFS_PATH, encoding="utf-8") as f:
            data = json.load(f)
        return {k: v for k, v in data.items() if v in LANG_INFO}
    except FileNotFoundError:
        return {}
    except Exception:
        log.exception("기본 언어 파일을 읽지 못함 → 빈 설정으로 시작")
        return {}


_prefs: dict[str, str] = _load_prefs()


def _save_prefs():
    tmp = PREFS_PATH + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(_prefs, f, ensure_ascii=False)
        os.replace(tmp, PREFS_PATH)  # 저장 도중 꺼져도 파일이 깨지지 않게
    except OSError:
        log.exception("기본 언어 파일 저장 실패")


def _user_lang(interaction: discord.Interaction) -> str:
    """저장해 둔 기본 언어가 있으면 그것, 없으면 디스코드 앱 언어."""
    return _prefs.get(str(interaction.user.id)) or lang_for_locale(str(interaction.locale))


def _remember_lang(interaction: discord.Interaction, lang: str):
    user_id = str(interaction.user.id)
    if lang == lang_for_locale(str(interaction.locale)):
        changed = _prefs.pop(user_id, None) is not None  # 디스코드 앱 언어와 같으면 따로 저장할 필요 없음
    else:
        changed = _prefs.get(user_id) != lang
        _prefs[user_id] = lang
    if changed:
        _save_prefs()


# ── 번역 공통 ────────────────────────────────────────────────

def _message_text(message: discord.Message) -> str:
    parts = [message.content] if message.content else []
    # 다른 봇이 보낸 임베드 메시지도 번역할 수 있도록
    for embed in message.embeds:
        if embed.title:
            parts.append(embed.title)
        if embed.description:
            parts.append(embed.description)
    return "\n".join(parts).strip()[:MAX_INPUT]


async def _translate_cached(message_id: int, text: str, lang: str) -> str:
    key = (message_id, lang)
    if key in _cache:
        _cache.move_to_end(key)
        return _cache[key]
    result = await translate(client.session, text, lang)
    _cache[key] = result
    if len(_cache) > _CACHE_LIMIT:
        _cache.popitem(last=False)
    return result


def _build_embed(message: discord.Message, translated: str, lang: str) -> discord.Embed:
    name, flag = LANG_INFO[lang]
    embed = discord.Embed(description=translated[:EMBED_LIMIT], color=0x5865F2)
    embed.set_author(name=message.author.display_name, icon_url=message.author.display_avatar.url)
    embed.add_field(name="원문", value=f"[메시지로 이동]({message.jump_url})")
    embed.set_footer(text=f"{flag} {name}")
    return embed


class LanguageSelect(discord.ui.Select):
    """나에게만 보이는 번역 아래에 붙는 '다른 언어로 번역' 메뉴."""

    def __init__(self, message: discord.Message, text: str, current: str):
        self.message = message
        self.text = text
        options = [
            discord.SelectOption(
                label=LANG_INFO[code][0], value=code, emoji=LANG_INFO[code][1], default=(code == current)
            )
            for code in MENU_LANGUAGES
        ]
        super().__init__(placeholder="다른 언어로 번역…", options=options)

    async def callback(self, interaction: discord.Interaction):
        lang = self.values[0]
        _remember_lang(interaction, lang)
        for option in self.options:
            option.default = option.value == lang
        try:
            result, slow = await _translate_fast(interaction, self.message.id, self.text, lang)
            if slow:
                await interaction.response.defer()
                result = await result
        except TranslationError as e:
            log.error("번역 실패: %s", e)
            if interaction.response.is_done():
                await interaction.followup.send(ERROR_TEXT, ephemeral=True)
            else:
                await interaction.response.send_message(ERROR_TEXT, ephemeral=True)
            return

        embed = _build_embed(self.message, result, lang)
        if slow:
            await interaction.edit_original_response(embed=embed, view=self.view)
        else:
            await interaction.response.edit_message(embed=embed, view=self.view)
        _log_latency(interaction, lang, slow)


class LanguageView(discord.ui.View):
    def __init__(self, message: discord.Message, text: str, current: str):
        super().__init__(timeout=VIEW_TIMEOUT)
        self.add_item(LanguageSelect(message, text, current))


async def _translate_fast(interaction: discord.Interaction, message_id: int, text: str, lang: str):
    """번역을 먼저 시도하고, 빨리 끝나면 (결과, False) / 오래 걸려 "생각 중"을 띄웠으면 (결과, True)."""
    task = asyncio.ensure_future(_translate_cached(message_id, text, lang))
    # 디스코드는 3초 안에 응답해야 하므로, 그 전에 끝나면 결과를 한 번에 보낸다
    remaining = QUICK_REPLY_SECONDS - (discord.utils.utcnow() - interaction.created_at).total_seconds()
    try:
        return await asyncio.wait_for(asyncio.shield(task), timeout=max(remaining, 0.1)), False
    except asyncio.TimeoutError:
        pass
    return task, True


def _log_latency(interaction: discord.Interaction, lang: str, deferred: bool):
    took = (discord.utils.utcnow() - interaction.created_at).total_seconds()
    log.info("버튼 클릭 → 번역 표시 %.2f초 (%s%s)", took, lang, ", 생각 중 표시됨" if deferred else "")


async def _send_private_translation(interaction: discord.Interaction, message: discord.Message, lang: str):
    """누른 사람에게만 보이는 번역을 보낸다."""
    text = _message_text(message)
    if not text:
        await interaction.response.send_message("번역할 글자가 없는 메시지예요.", ephemeral=True)
        return

    try:
        result, slow = await _translate_fast(interaction, message.id, text, lang)
        if slow:
            await interaction.response.defer(ephemeral=True, thinking=True)
            result = await result
    except TranslationError as e:
        log.error("번역 실패: %s", e)
        if interaction.response.is_done():
            await interaction.followup.send(ERROR_TEXT, ephemeral=True)
        else:
            await interaction.response.send_message(ERROR_TEXT, ephemeral=True)
        return

    kwargs = dict(embed=_build_embed(message, result, lang), view=LanguageView(message, text, lang), ephemeral=True)
    if slow:
        await interaction.followup.send(**kwargs)
    else:
        await interaction.response.send_message(**kwargs)
    _log_latency(interaction, lang, slow)


# ── 모든 채팅 아래에 🌐 번역 버튼 ──────────────────────────────

@client.event
async def on_message(message: discord.Message):
    # 봇·웹후크 메시지와 DM은 무시 (봇끼리 무한 반복 방지)
    if message.author.bot or message.webhook_id or message.guild is None:
        return
    # 글자가 없는 메시지(이미지만, 숫자만, 이모지만 등)는 번역할 게 없으니 건너뜀
    if not any(ch.isalpha() for ch in _message_text(message)):
        return

    _originals[message.id] = message
    if len(_originals) > _ORIGINALS_LIMIT:
        _originals.popitem(last=False)

    view = discord.ui.View(timeout=None)
    view.add_item(
        discord.ui.Button(
            emoji="🌐",
            style=discord.ButtonStyle.secondary,
            custom_id=f"{BUTTON_PREFIX}:{message.id}",
        )
    )
    try:
        await message.reply(view=view, mention_author=False, silent=True)
    except discord.Forbidden:
        pass  # 봇이 글을 쓸 수 없는 채널
    except discord.HTTPException:
        log.exception("버튼 메시지 전송 실패: channel=%s", message.channel.id)


@client.event
async def on_raw_message_edit(payload: discord.RawMessageUpdateEvent):
    # 원문이 수정되면 예전 번역을 버린다
    for key in [k for k in _cache if k[0] == payload.message_id]:
        del _cache[key]


@client.event
async def on_raw_message_delete(payload: discord.RawMessageDeleteEvent):
    _originals.pop(payload.message_id, None)


@client.event
async def on_interaction(interaction: discord.Interaction):
    # 버튼의 custom_id에 원문 메시지 id가 들어 있어서, 봇을 재시작해도 예전 버튼이 계속 작동한다
    if interaction.type != discord.InteractionType.component:
        return
    custom_id = (interaction.data or {}).get("custom_id", "")
    parts = custom_id.split(":")
    if len(parts) != 2 or parts[0] != BUTTON_PREFIX or not parts[1].isdigit():
        return

    message_id = int(parts[1])
    message = _originals.get(message_id)
    if message is None:  # 봇 재시작 전 메시지 등 저장해 둔 게 없으면 디스코드에서 가져온다
        try:
            message = await interaction.channel.fetch_message(message_id)
        except discord.NotFound:
            await interaction.response.send_message("원문 메시지가 삭제됐어요.", ephemeral=True)
            return
    await _send_private_translation(interaction, message, _user_lang(interaction))


# ── 우클릭 → 앱 → 번역 ───────────────────────────────────────

async def translate_menu(interaction: discord.Interaction, message: discord.Message):
    await _send_private_translation(interaction, message, _user_lang(interaction))


@client.event
async def on_ready():
    log.info("로그인: %s (id=%s)", client.user, client.user.id)


def _explain_missing_token():
    """토큰을 못 찾았을 때 원인을 찾기 쉽도록 상황을 출력한다 (토큰 값은 출력하지 않음)."""
    print("=" * 60)
    print("토큰(DISCORD_TOKEN)을 찾지 못했어요.")
    print("bot.py 위치  :", BASE_DIR)
    print("실행 위치    :", os.getcwd())
    print(".env 찾은 곳 :", ENV_PATH, "→", "있음" if os.path.exists(ENV_PATH) else "없음")
    try:
        print("bot.py 폴더 파일:", sorted(os.listdir(BASE_DIR)))
    except OSError:
        pass
    if os.path.exists(ENV_PATH):
        with open(ENV_PATH, encoding="utf-8-sig", errors="replace") as f:
            names = [line.split("=", 1)[0].strip() for line in f if "=" in line]
        print(".env 안의 변수 이름:", names or "(없음 — 'DISCORD_TOKEN=토큰' 형식인지 확인)")
    token_like = [k for k in os.environ if "TOKEN" in k.upper()]
    print("TOKEN이 들어간 환경변수 이름:", token_like or "(없음)")
    print("=" * 60)


if __name__ == "__main__":
    if not TOKEN:
        _explain_missing_token()
        raise SystemExit(".env 파일이나 환경변수에 DISCORD_TOKEN 을 설정하세요.")
    client.run(TOKEN, log_handler=None)

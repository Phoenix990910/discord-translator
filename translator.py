"""무료 번역 엔진: Google(키 없음) 우선, 막히면 MyMemory로 대체."""

import asyncio
import logging
import time

import aiohttp
from deep_translator import GoogleTranslator
from deep_translator.exceptions import TooManyRequests

log = logging.getLogger("translator.engine")

# Google이 요청을 차단(429)하면 이 시간(초) 동안 Google을 건너뛴다
GOOGLE_COOLDOWN = 600
_google_blocked_until = 0.0

MYMEMORY_URL = "https://api.mymemory.translated.net/get"
MYMEMORY_MAX_BYTES = 480  # MyMemory는 요청 하나에 500바이트까지 허용
# Google 언어 코드 → MyMemory 언어 코드 (다른 것만)
MYMEMORY_CODES = {"iw": "he", "no": "nb"}


class TranslationError(Exception):
    pass


def _google(text: str, target: str) -> str:
    return GoogleTranslator(source="auto", target=target).translate(text)


def _chunks(text: str, max_bytes: int) -> list[str]:
    """줄/단어 단위로 끊어서 각 조각이 max_bytes(UTF-8)를 넘지 않게 나눈다."""
    chunks: list[str] = []
    current = ""
    for token in text.replace("\n", "\n ").split(" "):
        piece = token if not current else " " + token
        if len((current + piece).encode()) <= max_bytes:
            current += piece
            continue
        if current:
            chunks.append(current)
        # 단어 하나가 너무 길면 글자 단위로 자른다
        current = ""
        for ch in token:
            if len((current + ch).encode()) > max_bytes:
                chunks.append(current)
                current = ""
            current += ch
    if current:
        chunks.append(current)
    return [c.replace("\n ", "\n") for c in chunks if c.strip()]


async def _mymemory(session: aiohttp.ClientSession, text: str, target: str) -> str:
    target = MYMEMORY_CODES.get(target, target)
    results = []
    for chunk in _chunks(text, MYMEMORY_MAX_BYTES):
        params = {"q": chunk, "langpair": f"Autodetect|{target}"}
        async with session.get(MYMEMORY_URL, params=params, timeout=aiohttp.ClientTimeout(total=15)) as resp:
            data = await resp.json(content_type=None)
        if data.get("quotaFinished") or str(data.get("responseStatus")) != "200":
            raise TranslationError(f"MyMemory 오류: {data.get('responseDetails')}")
        results.append(data["responseData"]["translatedText"])
    return "\n".join(results) if "\n" in text else " ".join(results)


async def translate(session: aiohttp.ClientSession, text: str, target: str) -> str:
    global _google_blocked_until

    if time.monotonic() >= _google_blocked_until:
        try:
            result = await asyncio.to_thread(_google, text, target)
            if result:
                return result
        except TooManyRequests:
            _google_blocked_until = time.monotonic() + GOOGLE_COOLDOWN
            log.warning("Google 번역이 차단됨 → %d초 동안 MyMemory 사용", GOOGLE_COOLDOWN)
        except Exception:
            log.exception("Google 번역 실패 → MyMemory 시도")

    try:
        return await _mymemory(session, text, target)
    except TranslationError:
        raise
    except Exception as e:
        raise TranslationError(f"MyMemory 요청 실패: {e}") from e

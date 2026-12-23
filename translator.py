"""무료 번역 엔진: Google(키 없음) 우선, 막히거나 느리면 MyMemory로 대체."""

import asyncio
import logging
import time

import aiohttp

log = logging.getLogger("translator.engine")

GOOGLE_URL = "https://translate.googleapis.com/translate_a/single"
GOOGLE_TIMEOUT = 4  # 초. 이보다 오래 걸리면 MyMemory로 넘어감
GOOGLE_MAX_BYTES = 1500  # 요청 하나에 보낼 최대 크기 (주소 길이 제한 때문)
GOOGLE_COOLDOWN = 600  # Google이 차단(429)하면 이 시간(초) 동안 Google을 건너뜀
_google_blocked_until = 0.0

MYMEMORY_URL = "https://api.mymemory.translated.net/get"
MYMEMORY_TIMEOUT = 10
MYMEMORY_MAX_BYTES = 480  # MyMemory는 요청 하나에 500바이트까지 허용
MYMEMORY_CODES = {"iw": "he", "no": "nb"}  # Google 코드와 다른 것만


KEEP_WARM_SECONDS = 30  # 이 간격으로 구글에 아주 작은 요청을 보내 연결을 열어 둔다


def make_session() -> aiohttp.ClientSession:
    """연결과 DNS 결과를 오래 재사용하는 세션 (매번 새로 연결하면 1초쯤 더 걸림)."""
    connector = aiohttp.TCPConnector(keepalive_timeout=120, ttl_dns_cache=600)
    return aiohttp.ClientSession(connector=connector)


async def keep_warm(session: aiohttp.ClientSession):
    """구글과의 연결이 끊겨서 다음 번역이 느려지지 않도록 주기적으로 연결을 사용한다."""
    while not session.closed:
        if time.monotonic() >= _google_blocked_until:
            try:
                await _google(session, "hi", "ko")
            except Exception:
                pass
        await asyncio.sleep(KEEP_WARM_SECONDS)


class TranslationError(Exception):
    pass


class _Blocked(Exception):
    pass


def _chunks(text: str, max_bytes: int) -> list[str]:
    """줄/단어 단위로 끊어서 각 조각이 max_bytes(UTF-8)를 넘지 않게 나눈다."""
    if len(text.encode()) <= max_bytes:
        return [text]
    chunks: list[str] = []
    current = ""
    for token in text.replace("\n", "\n ").split(" "):
        piece = token if not current else " " + token
        if len((current + piece).encode()) <= max_bytes:
            current += piece
            continue
        if current:
            chunks.append(current)
        current = ""
        for ch in token:  # 단어 하나가 너무 길면 글자 단위로 자른다
            if len((current + ch).encode()) > max_bytes:
                chunks.append(current)
                current = ""
            current += ch
    if current:
        chunks.append(current)
    return [c.replace("\n ", "\n") for c in chunks if c.strip()]


def _join(parts: list[str], original: str) -> str:
    return "\n".join(parts) if "\n" in original and len(parts) > 1 else " ".join(parts)


async def _google(session: aiohttp.ClientSession, text: str, target: str) -> str:
    results = []
    for chunk in _chunks(text, GOOGLE_MAX_BYTES):
        params = {"client": "gtx", "sl": "auto", "tl": target, "dt": "t", "q": chunk}
        async with session.get(GOOGLE_URL, params=params, timeout=aiohttp.ClientTimeout(total=GOOGLE_TIMEOUT)) as resp:
            if resp.status == 429 or "sorry" in str(resp.url):
                raise _Blocked()
            resp.raise_for_status()
            data = await resp.json(content_type=None)
        results.append("".join(seg[0] for seg in data[0] if seg and seg[0]))
    return _join(results, text)


async def _mymemory(session: aiohttp.ClientSession, text: str, target: str) -> str:
    target = MYMEMORY_CODES.get(target, target)
    results = []
    for chunk in _chunks(text, MYMEMORY_MAX_BYTES):
        params = {"q": chunk, "langpair": f"Autodetect|{target}"}
        async with session.get(MYMEMORY_URL, params=params, timeout=aiohttp.ClientTimeout(total=MYMEMORY_TIMEOUT)) as resp:
            data = await resp.json(content_type=None)
        if data.get("quotaFinished") or str(data.get("responseStatus")) != "200":
            raise TranslationError(f"MyMemory 오류: {data.get('responseDetails')}")
        results.append(data["responseData"]["translatedText"])
    return _join(results, text)


async def translate(session: aiohttp.ClientSession, text: str, target: str) -> str:
    global _google_blocked_until
    start = time.monotonic()

    if start >= _google_blocked_until:
        try:
            result = await _google(session, text, target)
            if result:
                log.info("Google 번역 %.2f초 (%d자 → %s)", time.monotonic() - start, len(text), target)
                return result
        except _Blocked:
            _google_blocked_until = time.monotonic() + GOOGLE_COOLDOWN
            log.warning("Google 번역이 차단됨 → %d초 동안 MyMemory 사용", GOOGLE_COOLDOWN)
        except TimeoutError:
            log.warning("Google 번역이 %d초 안에 응답하지 않음 → MyMemory 시도", GOOGLE_TIMEOUT)
        except Exception as e:
            log.warning("Google 번역 실패(%s) → MyMemory 시도", e)

    mm_start = time.monotonic()
    try:
        result = await _mymemory(session, text, target)
    except TranslationError:
        raise
    except Exception as e:
        raise TranslationError(f"MyMemory 요청 실패: {e!r}") from e
    log.info(
        "MyMemory 번역 %.2f초 (전체 %.2f초, %d자 → %s)",
        time.monotonic() - mm_start, time.monotonic() - start, len(text), target,
    )
    return result

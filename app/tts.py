"""Natural, keyless text-to-speech in every supported language (Microsoft neural voices via edge-tts).

It needs outbound internet from the server only. If it is missing, offline or failing, the browser falls back to the
device voice, so a reply is never lost.
"""

from __future__ import annotations

import re
import time
from collections import OrderedDict
from typing import Optional

from . import config
from .langs import LANGS, lang_of

MAX_CHARS = 700
_cache: "OrderedDict[tuple, bytes]" = OrderedDict()
_CACHE_BYTES = 0
_CACHE_LIMIT = 24 * 1024 * 1024
_fails = 0
_open_until = 0.0
_available: Optional[bool] = None


def available() -> bool:
    global _available
    if config.NEURAL_TTS_MODE == "off":
        return False
    if _available is None:
        try:
            import edge_tts  # noqa: F401
            _available = True
        except ImportError:
            _available = False
    return bool(_available) and time.monotonic() >= _open_until


def clean(text: str) -> str:
    text = re.sub(r"https?://\S+", " ", text)
    text = re.sub(r"[*_`#>]", "", text)
    return re.sub(r"\s+", " ", text).strip()[:MAX_CHARS]


async def _stream(text: str, voice: str) -> bytes:
    import edge_tts

    data = bytearray()
    async for chunk in edge_tts.Communicate(text, voice, rate="-4%").stream():
        if chunk["type"] == "audio":
            data.extend(chunk["data"])
    return bytes(data)


async def synthesize(text: str, lang: str) -> Optional[bytes]:
    """MP3 bytes for the reply, or None when neural speech is unavailable."""
    global _fails, _open_until, _CACHE_BYTES
    text = clean(text)
    if not text or not available():
        return None
    lang = lang_of(lang)
    key = (lang, text)
    if key in _cache:
        _cache.move_to_end(key)
        return _cache[key]
    try:
        audio = await _stream(text, LANGS[lang]["voice"])
    except Exception:  # network, TLS or service errors: never surface to the user
        _fails += 1
        if _fails >= 3:
            _open_until, _fails = time.monotonic() + 60, 0
        return None
    if not audio:
        return None
    _fails = 0
    _cache[key] = audio
    _CACHE_BYTES += len(audio)
    while _CACHE_BYTES > _CACHE_LIMIT and _cache:
        _, old = _cache.popitem(last=False)
        _CACHE_BYTES -= len(old)
    return audio

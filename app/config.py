"""Runtime settings. Everything is optional: with no environment variables HISSA runs on rules only."""

from __future__ import annotations

import os
from pathlib import Path

# Keys placed in a .env file next to the app are picked up for local runs (Docker Compose reads .env itself).
# Real environment variables always win, and the database path is never taken from the file.
_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"
if _ENV_FILE.is_file():
    for _line in _ENV_FILE.read_text(encoding="utf-8-sig", errors="ignore").splitlines():
        _line = _line.strip()
        if not _line or _line.startswith("#") or "=" not in _line:
            continue
        _key, _val = _line.split("=", 1)
        _key, _val = _key.strip(), _val.strip().strip("\"'")
        if _key and _key != "HISSA_DB_PATH" and _val and not os.environ.get(_key):
            os.environ[_key] = _val


def _flag(name: str, default: str = "auto") -> str:
    return os.getenv(name, default).strip().lower()


def _default_db() -> str:
    return "/data/hissa.db" if Path("/data").is_dir() else str(Path(__file__).resolve().parent.parent / "data" / "hissa.db")


DB_PATH = os.getenv("HISSA_DB_PATH") or _default_db()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash-lite").strip()
GROQ_API_KEY = os.getenv("GROQ_API_KEY", "").strip()
GROQ_LLM_MODEL = os.getenv("GROQ_LLM_MODEL", "qwen/qwen3.8-27b").strip()
# Each Groq model has its own free per-minute quota, so a second model doubles the headroom.
GROQ_LLM_BACKUP = os.getenv("GROQ_LLM_BACKUP", "openai/gpt-oss-20b").strip()
GROQ_LLM_MODELS = [m for m in dict.fromkeys([GROQ_LLM_MODEL, GROQ_LLM_BACKUP]) if m]
# Whisper large-v3 is clearly more accurate than turbo for Indic languages; turbo is the automatic backup.
GROQ_STT_MODEL = os.getenv("GROQ_STT_MODEL", "whisper-large-v3").strip()
GROQ_STT_BACKUP = os.getenv("GROQ_STT_BACKUP", "whisper-large-v3-turbo").strip()

# "auto" uses any configured key; "off" forces rules-only behaviour (useful for demos and tests).
AI_MODE = _flag("HISSA_AI")
NEURAL_TTS_MODE = _flag("HISSA_NEURAL_TTS")
DEMO_TOOLS = _flag("HISSA_DEMO_TOOLS", "on") != "off"

NLU_TIMEOUT = float(os.getenv("HISSA_NLU_TIMEOUT", "7"))
NLU_DEADLINE = float(os.getenv("HISSA_NLU_DEADLINE", "11"))
STT_TIMEOUT = float(os.getenv("HISSA_STT_TIMEOUT", "20"))
MAX_AUDIO_BYTES = 6 * 1024 * 1024
MAX_HOUSEHOLDS = 5000

"""Backend environment configuration loaded via python-dotenv."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

_PLACEHOLDER_KEYS = {"", "your_google_ai_studio_api_key_here", "replace_me"}


def get_gemini_api_key() -> str:
    key = (os.getenv("GEMINI_API_KEY") or "").strip()
    return "" if key in _PLACEHOLDER_KEYS else key


def get_gemini_model() -> str:
    return (os.getenv("GEMINI_MODEL") or "gemini-4-hydrogen").strip()


def get_reels_fetcher_api_key() -> str:
    return (os.getenv("REELS_FETCHER_API_KEY") or "").strip()


def get_allowed_origins() -> list[str]:
    raw = (
        os.getenv("ALLOWED_ORIGINS")
        or "http://127.0.0.1:5500,http://localhost:5500,http://127.0.0.1:4173,http://localhost:4173,http://127.0.0.1:8000,http://localhost:8000"
    )
    origins = [origin.strip() for origin in raw.split(",") if origin.strip()]
    return origins or ["*"]


def get_rate_limit_per_minute() -> int:
    raw = (os.getenv("RATE_LIMIT_PER_MINUTE") or "20").strip()
    try:
        val = int(raw)
        return max(1, val)
    except ValueError:
        return 20

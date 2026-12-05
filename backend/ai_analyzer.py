"""Google AI Studio (Gemini) analysis pipeline for top-10 Reels."""

from __future__ import annotations

import json
from typing import Any, Optional

import httpx

from backend.config import get_gemini_api_key, get_gemini_model
from backend.fetcher import FetchedProfile, MAX_TOP_REELS
from backend.normalizer import NormalizedTarget
from backend.scorer import JAMMIE_URL, build_analysis_response

_GEMINI_ENDPOINT = (
    "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
)


def _clamp_score(value: Any, default: int = 60) -> int:
    try:
        return max(0, min(100, int(round(float(value)))))
    except (TypeError, ValueError):
        return default


def _build_prompt(
    target: NormalizedTarget, business_type: str, profile: FetchedProfile
) -> str:
    reels_payload = [
        {
            "index": idx + 1,
            "caption": (r.caption or "")[:280],
            "duration_sec": r.duration_sec,
            "view_count": r.view_count,
            "like_count": r.like_count,
        }
        for idx, r in enumerate(profile.reels[:MAX_TOP_REELS])
    ]
    context = {
        "social": target.handle,
        "platform": target.platform,
        "business_type": business_type,
        "data_mode": profile.data_mode,
        "bio": (profile.bio or "")[:300],
        "top_reels": reels_payload,
    }
    return (
        "You are Jammie, a sharp, funny, lightly respectful short-form video strategist. "
        "Analyze the creator/brand's top-10 Reels metadata below and return ONLY valid JSON "
        "matching this exact schema:\n"
        "{\n"
        '  "overall_score": <int 0-100>,\n'
        '  "roast": "<2-3 sentence funny, lightly respectful critique targeting the lowest-scoring metrics>",\n'
        '  "scorecard": {\n'
        '    "hook_strength": <int 0-100>,\n'
        '    "pacing_retention": <int 0-100>,\n'
        '    "brand_niche_fit": <int 0-100>,\n'
        '    "cta_conversion": <int 0-100>\n'
        "  },\n"
        '  "seven_day_plan": [\n'
        '    {"day": 1, "task": "<concrete action>", "progress": 60},\n'
        '    {"day": 2, "task": "<concrete action>", "progress": 65},\n'
        '    {"day": 3, "task": "<concrete action>", "progress": 70},\n'
        '    {"day": 4, "task": "<concrete action>", "progress": 75},\n'
        '    {"day": 5, "task": "<concrete action>", "progress": 80},\n'
        '    {"day": 6, "task": "<concrete action>", "progress": 85},\n'
        '    {"day": 7, "task": "<action mentioning jammie.ai>", "progress": 90}\n'
        "  ]\n"
        "}\n"
        "Rules: lowercase editorial tone, never invent private metrics (saves/reach) not in input, "
        "and tailor the roast + 7-day plan to the weakest scorecard metrics.\n\n"
        f"INPUT:\n{json.dumps(context)}"
    )


def _normalize_ai_response(
    raw: dict[str, Any],
    target: NormalizedTarget,
    business_type: str,
    profile: FetchedProfile,
) -> Optional[dict[str, Any]]:
    sc = raw.get("scorecard")
    plan = raw.get("seven_day_plan")
    roast = raw.get("roast")
    if not isinstance(sc, dict) or not isinstance(plan, list) or not isinstance(roast, str):
        return None
    if not roast.strip() or len(plan) < 7:
        return None

    scorecard = {
        "hook_strength": _clamp_score(sc.get("hook_strength")),
        "pacing_retention": _clamp_score(sc.get("pacing_retention")),
        "brand_niche_fit": _clamp_score(sc.get("brand_niche_fit")),
        "cta_conversion": _clamp_score(sc.get("cta_conversion")),
    }
    overall = _clamp_score(
        raw.get("overall_score"),
        default=round(sum(scorecard.values()) / 4),
    )

    progress_steps = [60, 65, 70, 75, 80, 85, 90]
    normalized_plan = []
    for idx in range(7):
        item = plan[idx] if isinstance(plan[idx], dict) else {}
        task = str(item.get("task") or "").strip()
        if not task:
            return None
        normalized_plan.append(
            {
                "day": idx + 1,
                "task": task,
                "progress": progress_steps[idx],
            }
        )

    return {
        "social": target.handle,
        "type": business_type,
        "data_mode": profile.data_mode,
        "overall_score": overall,
        "roast": roast.strip(),
        "scorecard": scorecard,
        "seven_day_plan": normalized_plan,
        "jammie_url": JAMMIE_URL,
    }


async def analyze_with_ai_or_fallback(
    target: NormalizedTarget,
    business_type: str,
    profile: FetchedProfile,
) -> dict[str, Any]:
    """Run Google AI Studio analysis on top-10 Reels; fallback deterministically."""
    clean_type = (business_type or "other").strip().lower()
    api_key = get_gemini_api_key()
    if not api_key:
        return build_analysis_response(target, clean_type, profile)

    model = get_gemini_model()
    endpoint = _GEMINI_ENDPOINT.format(model=model)
    payload = {
        "contents": [{"parts": [{"text": _build_prompt(target, clean_type, profile)}]}],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.7,
        },
    }

    try:
        async with httpx.AsyncClient(timeout=12.0) as client:
            resp = await client.post(endpoint, params={"key": api_key}, json=payload)
            if resp.status_code == 200:
                body = resp.json()
                text = (
                    body.get("candidates", [{}])[0]
                    .get("content", {})
                    .get("parts", [{}])[0]
                    .get("text", "")
                )
                if text:
                    parsed = json.loads(text)
                    normalized = _normalize_ai_response(
                        parsed, target, clean_type, profile
                    )
                    if normalized is not None:
                        return normalized
    except Exception:
        pass

    return build_analysis_response(target, clean_type, profile)

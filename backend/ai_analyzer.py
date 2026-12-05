"""Google AI Studio (Gemini) analysis pipeline grounded strictly in posted content."""

from __future__ import annotations

import json
import re
from typing import Any, Optional

import httpx

from backend.config import get_gemini_api_key, get_gemini_model
from backend.fetcher import FetchedProfile, MAX_TOP_REELS
from backend.normalizer import NormalizedTarget
from backend.scorer import (
    JAMMIE_URL,
    build_analysis_response,
    compute_overall_score,
    score_with_rubric,
)

_GEMINI_ENDPOINT = (
    "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
)
_TAG_RE = re.compile(r"#\w+")

_PLAIN_LABELS = {
    "hook_strength": "first 3 seconds attention",
    "pacing_retention": "watch-through flow",
    "brand_niche_fit": "audience & store match",
    "cta_conversion": "clear next step for viewers",
}


def _build_prompt(
    target: NormalizedTarget,
    business_type: str,
    profile: FetchedProfile,
    scorecard: dict[str, int],
    default_notes: dict[str, str],
) -> str:
    reels_payload = [
        {
            "index": idx + 1,
            "caption": (r.caption or "")[:280],
            "hashtags": _TAG_RE.findall(r.caption or "")[:8],
            "duration_sec": r.duration_sec,
            "timestamp": r.timestamp,
            "view_count": r.view_count,
            "like_count": r.like_count,
        }
        for idx, r in enumerate(profile.reels[:MAX_TOP_REELS])
    ]
    weakest_metrics = [
        _PLAIN_LABELS[k] for k, _ in sorted(scorecard.items(), key=lambda kv: kv[1])[:2]
    ]
    context = {
        "social": target.handle,
        "platform": target.platform,
        "business_type": business_type,
        "data_mode": profile.data_mode,
        "bio": (profile.bio or "")[:300],
        "has_website_link_in_bio": bool(profile.external_url),
        "fetched_reels_count": len(reels_payload),
        "top_reels": reels_payload,
        "computed_scorecard": {
            _PLAIN_LABELS[k]: v for k, v in scorecard.items()
        },
        "weakest_areas": weakest_metrics,
        "evidence_baselines": default_notes,
    }
    return (
        "You are Jammie, a sharp, funny, ego-stinging short-form video coach. "
        "Return ONLY valid JSON matching this exact schema:\n"
        "{\n"
        '  "roast": "<2-3 sentence punchy, sharp, funny, ego-challenging roast targeting INPUT.weakest_areas>",\n'
        '  "scorecard_notes": {\n'
        '    "hook_strength": "<1 simple sentence about first 3 seconds attention, citing real fetched posts or bio>",\n'
        '    "pacing_retention": "<1 simple sentence about watch-through flow, citing real fetched video lengths or post count>",\n'
        '    "brand_niche_fit": "<1 simple sentence about audience & store match, citing real captions/bio vs business_type>",\n'
        '    "cta_conversion": "<1 simple sentence about clear next step for viewers, citing real captions/website link>"\n'
        "  },\n"
        '  "seven_day_plan": [\n'
        '    {"day": 1, "task": "<crisp daily action in plain words targeting weakest area>", "progress": 60},\n'
        '    {"day": 2, "task": "<crisp daily action in plain words>", "progress": 65},\n'
        '    {"day": 3, "task": "<crisp daily action in plain words>", "progress": 70},\n'
        '    {"day": 4, "task": "<crisp daily action in plain words>", "progress": 75},\n'
        '    {"day": 5, "task": "<crisp daily action in plain words>", "progress": 80},\n'
        '    {"day": 6, "task": "<crisp daily action in plain words>", "progress": 85},\n'
        '    {"day": 7, "task": "<closing reach review + bridge to jammie.ai>", "progress": 90}\n'
        "  ]\n"
        "}\n"
        "STRICT RULES:\n"
        "1. ONLY use facts, captions, hashtags, durations, timestamps, and view/like counts present in INPUT.top_reels and INPUT.bio.\n"
        "2. NEVER invent outside facts, unretrieved metrics (saves, shares, watch-time, hidden reach, follower counts), or assumptions not in INPUT.\n"
        "3. FORBIDDEN ABBREVIATIONS & JARGON: Never output CTA, ROI, KPI, D2C, B2B, CTR, SEO, URL, or DM. Always spell out the action in simple everyday words (for example: 'clear next step for viewers', 'website link', 'direct message', 'click rate').\n"
        "4. Every roast line, scorecard explanation, and 7-day fix step must cite real observed facts from INPUT (exact post counts, caption patterns, video lengths, or missing next-step instructions) in simple, direct sentences.\n"
        "5. If INPUT.data_mode is 'fallback' or INPUT.top_reels is empty, state clearly that live posts could not be loaded and ground notes in the account name and business_type baseline only.\n"
        "6. Focus the roast on INPUT.weakest_areas—no polite fluff, sting the ego while staying accurate, and use lowercase editorial style.\n\n"
        f"INPUT:\n{json.dumps(context)}"
    )


def _merge_ai_output(
    raw: dict[str, Any],
    target: NormalizedTarget,
    business_type: str,
    profile: FetchedProfile,
    scorecard: dict[str, int],
    default_notes: dict[str, str],
) -> Optional[dict[str, Any]]:
    roast = raw.get("roast")
    plan = raw.get("seven_day_plan")
    raw_notes = raw.get("scorecard_notes")
    if not isinstance(roast, str) or not roast.strip():
        return None
    if not isinstance(plan, list) or len(plan) < 7:
        return None

    notes = dict(default_notes)
    if isinstance(raw_notes, dict):
        for key in ("hook_strength", "pacing_retention", "brand_niche_fit", "cta_conversion"):
            val = raw_notes.get(key)
            if isinstance(val, str) and val.strip():
                notes[key] = val.strip()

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
        "overall_score": compute_overall_score(scorecard),
        "roast": roast.strip(),
        "scorecard": scorecard,
        "scorecard_notes": notes,
        "seven_day_plan": normalized_plan,
        "jammie_url": JAMMIE_URL,
    }


async def analyze_with_ai_or_fallback(
    target: NormalizedTarget,
    business_type: str,
    profile: FetchedProfile,
) -> dict[str, Any]:
    """Compute deterministic scores, then generate grounded plain-language roast & plan."""
    clean_type = (business_type or "other").strip().lower()
    scorecard, default_notes = score_with_rubric(target, clean_type, profile)
    api_key = get_gemini_api_key()
    if not api_key:
        return build_analysis_response(target, clean_type, profile)

    model = get_gemini_model()
    endpoint = _GEMINI_ENDPOINT.format(model=model)
    payload = {
        "contents": [
            {
                "parts": [
                    {
                        "text": _build_prompt(
                            target, clean_type, profile, scorecard, default_notes
                        )
                    }
                ]
            }
        ],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.25,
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
                    merged = _merge_ai_output(
                        parsed, target, clean_type, profile, scorecard, default_notes
                    )
                    if merged is not None:
                        return merged
    except Exception:
        pass

    return build_analysis_response(target, clean_type, profile)

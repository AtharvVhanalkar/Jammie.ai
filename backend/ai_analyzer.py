"""Google AI Studio (Gemini) analysis pipeline grounded strictly in posted content."""

from __future__ import annotations

import json
import re
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Optional

import httpx

from backend.config import get_gemini_api_key, get_gemini_model
from backend.fetcher import FetchedProfile, MAX_TOP_REELS, ReelItem
from backend.normalizer import NormalizedTarget
from backend.scorer import (
    JAMMIE_URL,
    _build_problem_cards,
    build_analysis_response,
    compute_overall_score,
    compute_score_verdict,
    score_with_rubric,
)
# nice try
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


def _compute_posting_gaps(reels: list[ReelItem]) -> Optional[dict[str, Any]]:
    timestamps = sorted(
        {int(r.timestamp) for r in reels if r.timestamp is not None},
        reverse=True,
    )
    if len(timestamps) < 2:
        return None
    gaps_days = [
        round((timestamps[i] - timestamps[i + 1]) / 86400, 1)
        for i in range(len(timestamps) - 1)
    ]
    return {
        "average_days_between_posts": round(sum(gaps_days) / len(gaps_days), 1),
        "longest_gap_days": max(gaps_days),
        "shortest_gap_days": min(gaps_days),
    }


def _build_prompt(
    target: NormalizedTarget,
    business_type: str,
    profile: FetchedProfile,
    scorecard: dict[str, int],
    default_notes: dict[str, str],
) -> str:
    reels_slice = profile.reels[:MAX_TOP_REELS]
    hashtag_counts: Counter[str] = Counter()
    reels_payload = []

    for idx, r in enumerate(reels_slice):
        caption = (r.caption or "").strip()
        opening_line = caption.splitlines()[0][:120].strip() if caption else ""
        tags = _TAG_RE.findall(caption)[:8]
        hashtag_counts.update(t.lower() for t in tags)
        posted_date = (
            datetime.fromtimestamp(r.timestamp, tz=timezone.utc).strftime("%Y-%m-%d")
            if r.timestamp is not None
            else None
        )
        reels_payload.append(
            {
                "index": idx + 1,
                "opening_line": opening_line,
                "caption_preview": caption[:280],
                "hashtags": tags,
                "duration_sec": r.duration_sec,
                "posted_date": posted_date,
                "view_count": r.view_count,
                "like_count": r.like_count,
                "comment_count": r.comment_count,
            }
        )

    repeated_hashtags = [
        {"tag": tag, "count": count}
        for tag, count in hashtag_counts.most_common(5)
        if count > 1
    ]
    reels_analyzed = len(reels_payload)
    zero_reels = profile.fetch_status == "zero_reels_confirmed"
    weakest_metrics = [
        _PLAIN_LABELS[k] for k, _ in sorted(scorecard.items(), key=lambda kv: kv[1])[:2]
    ]
    strongest_metric = _PLAIN_LABELS[
        max(scorecard.items(), key=lambda kv: kv[1])[0]
    ]
    context = {
        "social": target.handle,
        "platform": target.platform,
        "business_type": business_type,
        "data_mode": profile.data_mode,
        "fetch_status": profile.fetch_status,
        "reels_analyzed": reels_analyzed,
        "zero_reels": zero_reels,
        "bio": (profile.bio or "")[:300],
        "has_website_link_in_bio": bool(profile.external_url),
        "posting_gaps": _compute_posting_gaps(reels_slice),
        "repeated_hashtags": repeated_hashtags,
        "top_reels": reels_payload,
        "computed_scorecard": {
            _PLAIN_LABELS[k].replace("&", "and"): v for k, v in scorecard.items()
        },
        "weakest_areas": [m.replace("&", "and") for m in weakest_metrics],
        "strongest_area": strongest_metric.replace("&", "and"),
        "evidence_baselines": default_notes,
    }
    return (
        "You are Jammie, a chaotic, brutally honest, unhinged roast comedian dissecting a creator's short-form video feed. "
        "Return ONLY valid JSON matching this exact schema:\n"
        "{\n"
        '  "roast": "<3 short, punchy paragraphs separated by blank lines (\\n\\n), totaling roughly 110-150 words>",\n'
        '  "problem_cards": [\n'
        '    {"title": "<2-4 word specific problem heading like slow warm-up, halfway drop-off, weak watch-through, or missing viewer step>", "detail": "<1-2 punchy, humorous sentences using you/your explaining what is wrong and why it hurts>"}\n'
        "  ],\n"
        '  "scorecard_notes": {\n'
        '    "hook_strength": "<1 simple sentence about first 3 seconds attention>",\n'
        '    "pacing_retention": "<1 simple sentence about watch-through flow>",\n'
        '    "brand_niche_fit": "<1 simple sentence about audience and store match>",\n'
        '    "cta_conversion": "<1 simple sentence about clear next step for viewers>"\n'
        "  },\n"
        '  "seven_day_plan": [\n'
        '    {"day": 1, "focus": "<3-6 word focus>", "task": "<1 brief, direct sentence combining the action and why it matters>", "progress": 60},\n'
        '    {"day": 2, "focus": "<3-6 word focus>", "task": "<1 brief, direct sentence combining the action and why it matters>", "progress": 65},\n'
        '    {"day": 3, "focus": "<3-6 word focus>", "task": "<1 brief, direct sentence combining the action and why it matters>", "progress": 70},\n'
        '    {"day": 4, "focus": "<3-6 word focus>", "task": "<1 brief, direct sentence combining the action and why it matters>", "progress": 75},\n'
        '    {"day": 5, "focus": "<3-6 word focus>", "task": "<1 brief, direct sentence combining the action and why it matters>", "progress": 80},\n'
        '    {"day": 6, "focus": "<3-6 word focus>", "task": "<1 brief, direct sentence combining the action and why it matters>", "progress": 85},\n'
        '    {"day": 7, "focus": "<3-6 word focus>", "task": "<review strongest angle, prepare weekly drafts, and note how sustaining this manual pace daily alongside running a business is where founders burn out>", "progress": 90}\n'
        "  ]\n"
        "}\n"
        "ROAST STRUCTURE (3 DISTINCT PARAGRAPHS SEPARATED BY \\n\\n, ~110-150 WORDS TOTAL):\n"
        "- Paragraph 1 (The Sting + Receipt): Speak directly using 'you' and 'your' (never @handle or account name), call out INPUT.weakest_areas sharply and humorously using real facts and numbers from INPUT.top_reels, with zero parentheses and writing 'and' instead of '&'.\n"
        "- Paragraph 2 (Why It Hurts — Simple Explanation): Explain in plain, everyday language why those exact weaknesses cost real reach or interest on social feeds—such as why dragging out the first 3 seconds makes viewers swipe away or why ending without a clear next step leaves people watching and leaving without taking action.\n"
        "- Paragraph 3 (Quick Credit + Final Jab): Give one brief nod to INPUT.strongest_area, then twist it into a sharp closing punchline about wasted momentum.\n\n"
        "STRICT RULES:\n"
        "1. ALWAYS speak directly using 'you' and 'your'. NEVER write the @handle or account name inside the roast.\n"
        "2. NEVER use parentheses '(' or ')' and NEVER use '&' (always write out 'and').\n"
        "3. ONLY use facts, opening lines, captions, hashtags, video lengths, posting dates or gaps, and view, like, or comment counts present in INPUT. NEVER invent fake numbers or unretrieved metrics.\n"
        "4. FORBIDDEN ABBREVIATIONS AND CLICHES: Never output CTA, ROI, KPI, D2C, B2B, CTR, SEO, URL, or DM. Never use polite cushioning or clichés like 'room for improvement', 'great effort', 'great start', 'consistency is key', or 'with a few tweaks'. Use simple everyday full-form English.\n"
        "5. If INPUT.fetch_status is 'blocked_by_instagram' or 'fetch_blocked': state clearly in simple everyday words that instagram or youtube blocked automatic reading right now, and ask you to either configure the reels fetcher key in .env or paste direct reel links so real video data can be analyzed. NEVER falsely claim you have 0 reels.\n"
        "6. If INPUT.fetch_status is 'zero_reels_confirmed': roast you hilariously across 3 short paragraphs for submitting an account with 0 reels posted yet, explain in scorecard_notes that 0 reels are posted yet, and build the 7-day plan starting from filming and publishing your first reel.\n"
        "7. If INPUT.fetch_status is 'fetched': anchor every day and roast point in real observed facts from INPUT.top_reels. Across seven_day_plan, weave in turning weak openings into store-relevant hooks, connecting every video to your store or core offer with one clear viewer step, and preparing ready-to-approve drafts ahead of time to test two opening angles.\n"
        "8. ZERO MENTION OF JAMMIE IN THE 7-DAY PLAN: Strictly NEVER mention 'Jammie', 'jammie.ai', 'sign up', 'waitlist', or tell the user to visit any website anywhere inside seven_day_plan (day 1 through day 7). On day 7, focus on reviewing the week's strongest angle and highlight that doing this daily hook writing, store matching, and draft preparation manually is where most founders burn out alongside running a business.\n"
        "9. PROBLEM CARDS: Return one card in problem_cards per real problem observed in INPUT.top_reels and INPUT.weakest_areas (2-4 cards when reels are fetched). Each card needs a short 2-4 word heading naming the exact issue (like 'slow warm-up', 'halfway drop-off', 'weak watch-through', or 'missing viewer step'—never vague titles like 'what is holding your videos back' or 'why viewers drop off') and a brief, sharp detail using 'you'/'your' (no @handle, no parentheses, no '&', no acronyms).\n"
        "10. Use lowercase editorial style.\n\n"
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
        task = (
            str(item.get("task") or "")
            .strip()
            .replace("(", "")
            .replace(")", "")
            .replace("&", "and")
        )
        focus = (
            str(item.get("focus") or "")
            .strip()
            .replace("(", "")
            .replace(")", "")
            .replace("&", "and")
        )
        if not task:
            return None
        normalized_plan.append(
            {
                "day": idx + 1,
                "focus": focus,
                "task": task,
                "progress": progress_steps[idx],
            }
        )

    reels_analyzed = len(profile.reels)
    zero_reels = profile.fetch_status == "zero_reels_confirmed"
    overall = (
        0
        if profile.fetch_status in {"zero_reels_confirmed", "fetch_blocked", "blocked_by_instagram"}
        or reels_analyzed == 0
        else compute_overall_score(scorecard)
    )
    clean_roast = (
        roast.strip()
        .replace(" & ", " and ")
        .replace("&", " and ")
        .replace("(", "")
        .replace(")", "")
    )

    raw_cards = raw.get("problem_cards")
    problem_cards: list[dict[str, str]] = []
    if isinstance(raw_cards, list):
        for card in raw_cards:
            if not isinstance(card, dict):
                continue
            title = (
                str(card.get("title") or "")
                .strip()
                .replace("&", "and")
                .replace("(", "")
                .replace(")", "")
            )
            detail = (
                str(card.get("detail") or "")
                .strip()
                .replace("&", "and")
                .replace("(", "")
                .replace(")", "")
            )
            if title and detail:
                problem_cards.append({"title": title, "detail": detail})
    if not problem_cards:
        problem_cards = _build_problem_cards(target, business_type, profile, scorecard)

    return {
        "social": target.handle,
        "type": business_type,
        "data_mode": profile.data_mode,
        "fetch_status": profile.fetch_status,
        "reels_analyzed": reels_analyzed,
        "zero_reels": zero_reels,
        "overall_score": overall,
        "score_verdict": compute_score_verdict(overall),
        "roast": clean_roast,
        "problem_cards": problem_cards,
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
    """Compute deterministic scores, then generate brutal grounded roast & plan."""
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
            "temperature": 0.88,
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

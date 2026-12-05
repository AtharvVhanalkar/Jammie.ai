"""Deterministic rubric scoring, plain-language evidence notes, roast, and 7-day plan."""

from __future__ import annotations

import hashlib
import re
from typing import Any

from backend.fetcher import FetchedProfile
from backend.normalizer import NormalizedTarget

JAMMIE_URL = "https://jammie.ai"

_HOOK_PATTERNS = re.compile(
    r"(\?|!|how to|why |stop |don't |never |secret|mistake|truth|wait until|pov:|3 |5 |7 |tested|unpopular|nobody talks)",
    re.IGNORECASE,
)
_NEXT_STEP_PATTERNS = re.compile(
    r"(comment|dm |message us|link in bio|save this|share|follow|shop|grab|drop|click|subscribe|waitlist|order|book|try |get yours)",
    re.IGNORECASE,
)

_NICHE_KEYWORDS: dict[str, tuple[str, ...]] = {
    "clothing brand": (
        "fit", "outfit", "drop", "fabric", "wear", "style", "collection",
        "hoodie", "tee", "denim", "lookbook", "sizing", "restock",
    ),
    "restaurant & cafe": (
        "menu", "chef", "coffee", "latte", "bite", "kitchen", "brunch",
        "recipe", "taste", "fresh", "dish", "drink", "spot",
    ),
    "beauty & skincare": (
        "skin", "glow", "routine", "serum", "spf", "makeup", "lip",
        "cleanser", "shade", "texture", "hydrated", "acne",
    ),
    "fitness & wellness": (
        "workout", "form", "protein", "reps", "mobility", "recovery",
        "coach", "gym", "habit", "strength", "run", "mindset",
    ),
    "saas & tech": (
        "workflow", "software", "automate", "demo", "feature", "founder",
        "build", "launch", "tool", "app", "productivity",
    ),
    "local business": (
        "local", "visit", "book", "appointment", "hours", "team",
        "client", "neighborhood", "community", "service", "open",
    ),
    "creator / personal brand": (
        "story", "day in", "lesson", "behind", "creator", "brand",
        "content", "camera", "edit", "tips", "journey",
    ),
}


def _clamp(value: float, low: int = 24, high: int = 95) -> int:
    return max(low, min(high, int(round(value))))


def _stable_offset(seed: str, salt: str, spread: int = 7) -> int:
    digest = hashlib.sha256(f"{seed}:{salt}".encode("utf-8")).hexdigest()
    num = int(digest[:8], 16)
    return (num % (2 * spread + 1)) - spread


def compute_score_verdict(overall_score: int) -> str:
    """Return a short, ridiculous verdict tag for overall_score."""
    if overall_score <= 39:
        return "certified scroll-past"
    if overall_score <= 59:
        return "pure background noise"
    if overall_score <= 74:
        return "barely surviving the feed"
    if overall_score <= 89:
        return "actually kinda dangerous"
    return "main character energy"


def compute_overall_score(scorecard: dict[str, int]) -> int:
    """Deterministic weighted overall score computed strictly from the 4 metrics."""
    if all(scorecard.get(k, 0) == 0 for k in (
        "hook_strength", "pacing_retention", "brand_niche_fit", "cta_conversion"
    )):
        return 0
    return _clamp(
        scorecard["hook_strength"] * 0.28
        + scorecard["pacing_retention"] * 0.26
        + scorecard["brand_niche_fit"] * 0.24
        + scorecard["cta_conversion"] * 0.22,
        low=25,
        high=96,
    )


def score_with_rubric(
    target: NormalizedTarget,
    business_type: str,
    profile: FetchedProfile,
) -> tuple[dict[str, int], dict[str, str]]:
    """Compute 4 metric scores (0-100) and plain-language evidence notes."""
    clean_type = (business_type or "other").strip().lower()
    seed = f"{target.cache_key}:{clean_type}"
    reels = profile.reels
    captions = [r.caption for r in reels if r.caption]
    combined_text = " ".join([profile.bio, *captions]).lower()
    niche_words = _NICHE_KEYWORDS.get(clean_type, ())

    if profile.fetch_status == "zero_reels_confirmed":
        return (
            {
                "hook_strength": 0,
                "pacing_retention": 0,
                "brand_niche_fit": 0,
                "cta_conversion": 0,
            },
            {
                "hook_strength": "0 reels posted yet—no opening 3 seconds exist to judge.",
                "pacing_retention": "0 reels posted yet—there is no video watch-through flow to measure.",
                "brand_niche_fit": f"0 reels posted yet—no video content shows your {clean_type} fit.",
                "cta_conversion": "0 reels posted yet—no posts exist to guide viewers to a next step.",
            },
        )

    if profile.fetch_status in {"fetch_blocked", "blocked_by_instagram"} or not reels:
        if target.platform == "instagram":
            blocked_note = (
                "instagram blocked automatic reading for this profile right now—configure the reels fetcher key in .env "
                "or paste a direct reel link (instagram.com/reel/...) so real video data can be analyzed."
            )
        else:
            blocked_note = (
                f"{target.platform} could not be read automatically for this link right now, "
                "so no real post score can be calculated."
            )
        return (
            {
                "hook_strength": 0,
                "pacing_retention": 0,
                "brand_niche_fit": 0,
                "cta_conversion": 0,
            },
            {
                "hook_strength": blocked_note,
                "pacing_retention": blocked_note,
                "brand_niche_fit": blocked_note,
                "cta_conversion": blocked_note,
            },
        )

    if profile.data_mode == "live":
        n_reels = len(reels)
        n_caps = max(len(captions), 1)
        hook_hits = sum(1 for c in captions if _HOOK_PATTERNS.search(c[:110]))
        short_openers = sum(
            1 for c in captions if c and len(c.splitlines()[0]) <= 72
        )
        hook_score = _clamp(
            44 + (hook_hits / n_caps) * 36 + (short_openers / n_caps) * 14
        )
        hook_note = (
            f"{hook_hits} of {n_caps} fetched reels open with an attention-grabbing line; "
            f"{short_openers} of {n_caps} keep the first line under 72 characters."
        )

        durations = [r.duration_sec for r in reels if r.duration_sec is not None]
        if durations:
            sweet = sum(1 for d in durations if 12 <= d <= 38)
            avg_dur = round(sum(durations) / len(durations))
            pacing_score = _clamp(46 + (sweet / len(durations)) * 38)
            pacing_note = (
                f"{sweet} of {len(durations)} fetched reels run between 12 and 38 seconds "
                f"(average length is {avg_dur} seconds)."
            )
        else:
            pacing_score = _clamp(52 + min(n_reels, 10) * 2.2)
            pacing_note = (
                f"checked {n_reels} fetched reels, though video length details were not exposed."
            )

        matched_kw = [kw for kw in niche_words if kw in combined_text]
        bio_bonus = 10 if len(profile.bio.strip()) >= 20 else 0
        fit_score = _clamp(46 + min(len(matched_kw), 6) * 6.5 + bio_bonus)
        if matched_kw:
            fit_note = (
                f"found {len(matched_kw)} {clean_type} words ({', '.join(matched_kw[:3])}) "
                f"in your bio and captions."
            )
        else:
            fit_note = (
                f"your bio and captions rarely mention {clean_type} topics that buyers look for."
            )

        next_step_hits = sum(1 for c in captions if _NEXT_STEP_PATTERNS.search(c))
        link_bonus = 12 if profile.external_url else 0
        cta_score = _clamp(40 + (next_step_hits / n_caps) * 36 + link_bonus)
        cta_note = (
            f"{next_step_hits} of {n_caps} fetched reels tell viewers what to do next; "
            f"{'a website link is in your bio.' if profile.external_url else 'no website link was found in your bio.'}"
        )
    else:
        hook_hits = len(_HOOK_PATTERNS.findall(combined_text))
        next_step_hits = len(_NEXT_STEP_PATTERNS.findall(combined_text))
        matched_kw = [kw for kw in niche_words if kw in combined_text]

        hook_score = _clamp(50 + min(hook_hits, 4) * 6 + _stable_offset(seed, "hook", 4))
        pacing_score = _clamp(54 + _stable_offset(seed, "pacing", 6))
        fit_score = _clamp(
            52 + min(len(matched_kw), 5) * 6 + _stable_offset(seed, "fit", 4)
        )
        cta_score = _clamp(
            46
            + min(next_step_hits, 4) * 7
            + (6 if profile.external_url else 0)
            + _stable_offset(seed, "cta", 4)
        )

        hook_note = f"found {hook_hits} attention-grabbing phrase(s) in your visible video details."
        pacing_note = "partial public video details were visible, without full video lengths."
        fit_note = (
            f"visible bio and video titles matched {len(matched_kw)} {clean_type} word(s)."
            if matched_kw
            else f"visible bio and video titles lack clear {clean_type} words for new visitors."
        )
        cta_note = f"found {next_step_hits} clear next-step instruction(s) in the visible text."

    scorecard = {
        "hook_strength": hook_score,
        "pacing_retention": pacing_score,
        "brand_niche_fit": fit_score,
        "cta_conversion": cta_score,
    }
    notes = {
        "hook_strength": hook_note,
        "pacing_retention": pacing_note,
        "brand_niche_fit": fit_note,
        "cta_conversion": cta_note,
    }
    return scorecard, notes


def _build_zero_reels_roast(target: NormalizedTarget, business_type: str) -> str:
    return (
        f"{target.handle} asked for a content roast with 0 reels posted yet—you basically handed us an empty stage "
        f"and asked how the show went. for a {business_type} page, 0% is the only honest score until you actually hit record and publish your first video."
    )


def _build_blocked_roast(
    target: NormalizedTarget, business_type: str, profile: FetchedProfile
) -> str:
    if target.platform == "instagram":
        if profile.source_note and "apify" in profile.source_note.lower():
            return (
                f"the instagram scraper could not load reels for {target.handle} ({profile.source_note}), "
                f"so we are not going to fake a score or claim they have 0 reels. "
                f"try pasting direct reel links (instagram.com/reel/...) so real {business_type} video data can be analyzed."
            )
        return (
            f"instagram blocked automatic reading for {target.handle} right now, so we are not going to fake a score or claim they have 0 reels. "
            f"configure the reels fetcher key in .env or paste direct reel links (instagram.com/reel/...) so real {business_type} video data can be analyzed."
        )
    return (
        f"{target.platform} could not be read automatically for {target.handle} right now, so we are not going to fake a score or pretend we watched posts we could not load. "
        f"try pasting a direct video link instead, or use the 7-day checklist below to tighten your {business_type} videos."
    )


def _build_zero_reels_plan(business_type: str) -> list[dict[str, Any]]:
    tasks = [
        f"write one simple 20-second script for your first reel introducing your {business_type} offer and why someone should care.",
        "film your very first reel in good natural light—start speaking or showing the product within the first 3 seconds.",
        "edit out every silent pause and add large, easy-to-read on-screen text for the opening line.",
        "write a short, clear caption that ends with one simple next step, like asking viewers to comment or check your bio link.",
        "publish your first reel and reply to every single comment or question it gets within the first hour.",
        f"film and post reel number two answering the most common question a {business_type} customer asks you.",
        f"review how your first two reels performed, lock in a weekly posting habit, and grow your reach faster on {JAMMIE_URL}.",
    ]
    progress_steps = [60, 65, 70, 75, 80, 85, 90]
    return [
        {"day": idx + 1, "task": task, "progress": progress_steps[idx]}
        for idx, task in enumerate(tasks)
    ]


def _build_blocked_plan(business_type: str) -> list[dict[str, Any]]:
    tasks = [
        f"open your last 5 {business_type} videos and check whether the first 3 seconds show a clear reason to keep watching.",
        "trim any slow intro or silent pause out of your next video draft before publishing.",
        f"check that your bio and recent captions clearly state who your {business_type} page helps.",
        "add one direct next step at the end of your next caption, such as asking viewers to comment or visit your bio link.",
        "test a direct reel or video link here once public access is available, or compare two opening lines on your next post.",
        f"reply to your most common {business_type} customer question with a focused 20-second video.",
        f"track your 7-day reach progress and streamline your weekly video workflow on {JAMMIE_URL}.",
    ]
    progress_steps = [60, 65, 70, 75, 80, 85, 90]
    return [
        {"day": idx + 1, "task": task, "progress": progress_steps[idx]}
        for idx, task in enumerate(tasks)
    ]


def _build_roast(
    target: NormalizedTarget,
    business_type: str,
    profile: FetchedProfile,
    scorecard: dict[str, int],
) -> str:
    if profile.fetch_status == "zero_reels_confirmed":
        return _build_zero_reels_roast(target, business_type)
    if profile.fetch_status in {"fetch_blocked", "blocked_by_instagram"} or not profile.reels:
        return _build_blocked_roast(target, business_type, profile)

    ordered = sorted(scorecard.items(), key=lambda kv: kv[1])
    weakest_key, weakest_val = ordered[0]
    second_key, second_val = ordered[1]

    labels = {
        "hook_strength": "first 3 seconds attention",
        "pacing_retention": "watch-through flow",
        "brand_niche_fit": "audience & store match",
        "cta_conversion": "clear next step for viewers",
    }

    sample_opener = ""
    if profile.reels and profile.reels[0].caption:
        first_line = profile.reels[0].caption.splitlines()[0][:55].strip()
        if first_line:
            sample_opener = f' (opening with "{first_line}..." is not stopping anyone mid-scroll)'

    roast_lines = {
        "hook_strength": (
            f"{target.handle} opens its {business_type} videos like a terms-of-service update{sample_opener}. "
            f"with {weakest_val}% on first 3 seconds attention, people swipe past before they even figure out what you offer."
        ),
        "pacing_retention": (
            f"{target.handle}'s {business_type} videos move like a waiting room ({weakest_val}% watch-through flow). "
            f"dragging out the setup is the fastest way to turn a decent idea into a two-second swipe-away."
        ),
        "brand_niche_fit": (
            f"for a {business_type} account, {target.handle} sits at {weakest_val}% on audience & store match—hide the account name "
            f"and this page could belong to almost any random business on the app."
        ),
        "cta_conversion": (
            f"{target.handle} does all the filming and then forgets to give viewers a clear next step ({weakest_val}%). "
            f"people watch, shrug, and leave without commenting, visiting your website link, or buying."
        ),
    }

    lead = roast_lines[weakest_key]
    if second_val - weakest_val <= 6:
        lead += (
            f" pair that with {labels[second_key]} at {second_val}% and the feed has no momentum to push your posts."
        )

    return lead


def _build_seven_day_plan(
    business_type: str,
    profile: FetchedProfile,
    scorecard: dict[str, int],
) -> list[dict[str, Any]]:
    if profile.fetch_status == "zero_reels_confirmed":
        return _build_zero_reels_plan(business_type)
    if profile.fetch_status in {"fetch_blocked", "blocked_by_instagram"} or not profile.reels:
        return _build_blocked_plan(business_type)

    ordered = sorted(scorecard.items(), key=lambda kv: kv[1])
    weakest = ordered[0][0]
    second_weakest = ordered[1][0]

    metric_tasks: dict[str, list[str]] = {
        "hook_strength": [
            f"rewrite the first 3 seconds of your next 3 {business_type} videos with a direct question or bold claim.",
            "reshoot 3 openings starting right in the middle of the action with large on-screen text and zero intro filler.",
        ],
        "pacing_retention": [
            "cut every silent pause and switch camera angles or shots every 2 seconds so viewers stay watching.",
            "trim one long draft down to a tight 22-second story: problem in 3 seconds, proof in 12 seconds, payoff in 7 seconds.",
        ],
        "brand_niche_fit": [
            f"pick 3 repeatable {business_type} video formats so a brand-new viewer recognizes what you sell in one glance.",
            f"rewrite your bio and video cover titles around one specific promise for your {business_type} customers.",
        ],
        "cta_conversion": [
            "add one clear next step at the end of every caption and video, like asking viewers to comment a word or save the post.",
            "pin your clearest product video at the top of your profile and send commenters straight to your website link.",
        ],
    }

    plan_tasks = [
        metric_tasks[weakest][0],
        metric_tasks[weakest][1],
        metric_tasks[second_weakest][0],
        metric_tasks[second_weakest][1],
        f"test two different 3-second openings on the same {business_type} video idea to see which keeps more people watching.",
        "turn your most common customer question or objection into a focused 20-second reply video.",
        f"review your 7-day reach lift and plan your next batch of posts on {JAMMIE_URL}.",
    ]

    progress_steps = [60, 65, 70, 75, 80, 85, 90]
    return [
        {"day": idx + 1, "task": task, "progress": progress_steps[idx]}
        for idx, task in enumerate(plan_tasks)
    ]


def build_analysis_response(
    target: NormalizedTarget,
    business_type: str,
    profile: FetchedProfile,
) -> dict[str, Any]:
    """Compute deterministic scorecard, plain-language notes, roast, and 7-day plan."""
    clean_type = (business_type or "other").strip().lower()
    reels_analyzed = len(profile.reels)
    zero_reels = profile.fetch_status == "zero_reels_confirmed"
    scorecard, notes = score_with_rubric(target, clean_type, profile)
    overall = (
        0
        if profile.fetch_status in {"zero_reels_confirmed", "fetch_blocked", "blocked_by_instagram"}
        or reels_analyzed == 0
        else compute_overall_score(scorecard)
    )

    return {
        "social": target.handle,
        "type": clean_type,
        "data_mode": profile.data_mode,
        "fetch_status": profile.fetch_status,
        "reels_analyzed": reels_analyzed,
        "zero_reels": zero_reels,
        "overall_score": overall,
        "score_verdict": compute_score_verdict(overall),
        "roast": _build_roast(target, clean_type, profile, scorecard),
        "scorecard": scorecard,
        "scorecard_notes": notes,
        "seven_day_plan": _build_seven_day_plan(clean_type, profile, scorecard),
        "jammie_url": JAMMIE_URL,
    }

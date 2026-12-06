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
    entries = [
        (
            "plan your first clear reel",
            f"write one simple 20-second script introducing your {business_type} offer so your very first post has a single clear message.",
        ),
        (
            "film the visual payoff first",
            "show the product or main result within the first 3 seconds so scrolling viewers immediately see why to stop.",
        ),
        (
            "tighten the edit and opening text",
            "cut silent pauses and place large readable text on screen so people follow along even with sound off.",
        ),
        (
            "give viewers one clear next step",
            "end your caption with one simple instruction like asking viewers to comment a question or visit your bio link.",
        ),
        (
            "publish and reply to early responses",
            "post your first reel and reply directly to early comments to learn what first-time viewers actually want to know.",
        ),
        (
            "test a second angle from zero",
            f"film a second reel answering a real {business_type} customer question so you can compare which opening holds attention better.",
        ),
        (
            "build a repeatable weekly draft rhythm",
            "review which of your first two reels held attention best and batch-write three ready-to-approve drafts for next week—though keeping up daily hook writing and store matching manually every week is where most founders burn out.",
        ),
    ]
    progress_steps = [60, 65, 70, 75, 80, 85, 90]
    return [
        {
            "day": idx + 1,
            "focus": focus,
            "task": task,
            "progress": progress_steps[idx],
        }
        for idx, (focus, task) in enumerate(entries)
    ]


def _build_blocked_plan(business_type: str) -> list[dict[str, Any]]:
    entries = [
        (
            "check your first 3 seconds",
            f"review your last 5 {business_type} videos and cut slow greetings so viewers see the main point within 3 seconds.",
        ),
        (
            "cut slow intros and dead pauses",
            "trim silent pauses out of your next draft so watch-through flow stays steady from start to finish.",
        ),
        (
            "sharpen your store and audience angle",
            f"make sure your bio and captions clearly state who your {business_type} page helps so visitors know why to follow.",
        ),
        (
            "add one clear viewer step",
            "end your next caption with one direct step like saving the post or visiting your bio link so viewers actually take action.",
        ),
        (
            "test two openings ahead of time",
            "prepare two different 3-second opening lines for your next video idea instead of guessing on the spot.",
        ),
        (
            "answer one real customer question",
            f"turn your most common {business_type} buyer question into a focused 20-second video linked cleanly to your offer.",
        ),
        (
            "set up a repeatable weekly draft rhythm",
            "review which opening and next step got the best response and prepare three ready-to-approve drafts ahead of time—though sustaining that daily pace manually alongside running a business is where most founders burn out.",
        ),
    ]
    progress_steps = [60, 65, 70, 75, 80, 85, 90]
    return [
        {
            "day": idx + 1,
            "focus": focus,
            "task": task,
            "progress": progress_steps[idx],
        }
        for idx, (focus, task) in enumerate(entries)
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
    strongest_key, strongest_val = ordered[-1]

    labels = {
        "hook_strength": "first 3 seconds attention",
        "pacing_retention": "watch-through flow",
        "brand_niche_fit": "audience and store match",
        "cta_conversion": "clear next step for viewers",
    }

    sample_opener = ""
    if profile.reels and profile.reels[0].caption:
        first_line = profile.reels[0].caption.splitlines()[0][:55].strip()
        if first_line:
            sample_opener = f' like "{first_line}"'

    n_reels = len(profile.reels)
    para1_map = {
        "hook_strength": (
            f"you are opening your {business_type} videos{sample_opener} with all the urgency of a waiting room magazine. "
            f"across {n_reels} fetched reels, your {labels[weakest_key]} sits at {weakest_val} percent, which means your best ideas are getting buried before anyone even hears your point."
        ),
        "pacing_retention": (
            f"your {business_type} videos move like a slow elevator stuck between floors, landing at {weakest_val} percent on {labels[weakest_key]}. "
            f"across {n_reels} fetched reels, you spend way too long warming up before getting to the part people actually came to see."
        ),
        "brand_niche_fit": (
            f"your {business_type} feed sits at {weakest_val} percent on {labels[weakest_key]}, and if someone covered your profile picture they could not tell what you sell. "
            f"across {n_reels} fetched reels, your captions and framing blend into every other random account on the feed."
        ),
        "cta_conversion": (
            f"you are doing all the filming work across {n_reels} fetched reels and then vanishing right at the finish line with {weakest_val} percent on {labels[weakest_key]}. "
            f"your videos end without telling viewers what to do next, and pairing that with {labels[second_key]} at {second_val} percent leaves easy attention sitting on the table."
        ),
    }

    why_it_hurts_map = {
        "hook_strength": (
            "on social feeds, viewers decide in the first three seconds whether to stay or swipe. "
            "when the opening feels slow or vague, people scroll past immediately, which signals to the app to stop showing your video to new audiences."
        ),
        "pacing_retention": (
            "every extra second of slow setup or dead air gives viewers an easy excuse to leave halfway through. "
            "when people drop off early, the feed stops pushing your post, no matter how good the ending might be."
        ),
        "brand_niche_fit": (
            "new visitors need to understand what your page is about in one glance. "
            "when your captions and topics feel scattered, even people who enjoy one video have no clear reason to follow or check out what you offer."
        ),
        "cta_conversion": (
            "people on social feeds rarely guess what you want them to do next unless you spell it out. "
            "when a video ends with zero direction, viewers watch passively, forget your page five seconds later, and never comment, save, or visit your website link."
        ),
    }

    para3 = (
        f"your {labels[strongest_key]} is holding steady at {strongest_val} percent so the raw effort is clearly there, "
        f"which honestly makes it even funnier that you are letting {labels[weakest_key]} kneecap your own reach."
    )

    return f"{para1_map[weakest_key]}\n\n{why_it_hurts_map[weakest_key]}\n\n{para3}"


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

    metric_entries: dict[str, list[tuple[str, str]]] = {
        "hook_strength": [
            (
                "lead with the visual payoff",
                f"rewrite the first 3 seconds of your next 3 {business_type} videos with a direct visual payoff and readable text so viewers stop swiping immediately.",
            ),
            (
                "cut slow intro warm-ups",
                "reshoot 3 openings starting mid-action with zero greeting so scrolling viewers get an instant reason to stay.",
            ),
        ],
        "pacing_retention": [
            (
                "shift framing when the point changes",
                "cut silent pauses and switch camera framing on every new point so mid-video attention never drops off.",
            ),
            (
                "trim slow setup into a tight arc",
                "compress one long draft down to 22 seconds—problem in 3 seconds, proof in 12, payoff in 7—so more viewers finish the video.",
            ),
        ],
        "brand_niche_fit": [
            (
                "lock in repeatable store formats",
                f"pick 3 repeatable {business_type} formats so first-time viewers recognize what you sell in one glance.",
            ),
            (
                "align bio and cover titles",
                f"rewrite your bio and cover titles around one clear promise for {business_type} buyers so profile visits turn into followers.",
            ),
        ],
        "cta_conversion": [
            (
                "give one clear viewer step",
                "end every caption and video with one simple next step like saving the post or visiting your store link so viewers act instead of scrolling.",
            ),
            (
                "route top-video traffic to your store",
                "pin your clearest product video at the top of your profile and guide commenters straight to your website link.",
            ),
        ],
    }

    n_reels = len(profile.reels)
    entries = [
        metric_entries[weakest][0],
        metric_entries[weakest][1],
        metric_entries[second_weakest][0],
        metric_entries[second_weakest][1],
        (
            "batch-test two opening angles ahead of time",
            f"prepare two ready-to-approve drafts for the same {business_type} video idea across your {n_reels} reel benchmark, testing two 3-second openings instead of guessing.",
        ),
        (
            "connect one buyer question to your offer",
            "turn a real customer question into a focused 20-second reply video ending with one clear next step for your store.",
        ),
        (
            "lock in your weekly draft rhythm",
            "review your strongest opening angle from this week and organize ready-to-approve drafts for next week—though sustaining daily hook writing and store matching manually alongside a business is where most founders burn out.",
        ),
    ]

    progress_steps = [60, 65, 70, 75, 80, 85, 90]
    return [
        {
            "day": idx + 1,
            "focus": focus,
            "task": task,
            "progress": progress_steps[idx],
        }
        for idx, (focus, task) in enumerate(entries)
    ]


def _build_problem_cards(
    target: NormalizedTarget,
    business_type: str,
    profile: FetchedProfile,
    scorecard: dict[str, int],
) -> list[dict[str, str]]:
    """Build one problem card per observed issue, grounded strictly in fetched data."""
    if profile.fetch_status == "zero_reels_confirmed":
        return [
            {
                "title": "zero reels posted yet",
                "detail": (
                    f"you asked for a reality check with 0 reels live on your {business_type} page, "
                    "so there is no opening, pacing, or viewer response to judge yet."
                ),
            },
            {
                "title": "empty stage for new visitors",
                "detail": (
                    "without a single video on your page, people who land on your profile have nothing to watch, trust, or follow."
                ),
            },
        ]

    if profile.fetch_status in {"fetch_blocked", "blocked_by_instagram"} or not profile.reels:
        return [
            {
                "title": "posts could not be read",
                "detail": (
                    f"{target.platform} blocked automatic reading for this link right now, so we are not going to invent problems we could not see. "
                    "configure your fetcher key or paste a direct reel link to inspect real videos."
                ),
            }
        ]

    n_reels = len(profile.reels)
    card_templates = {
        "hook_strength": (
            "weak opening grab",
            f"across {n_reels} fetched reels, your opening lines do not stop thumbs in the first 3 seconds, so viewers swipe away before your point even starts.",
        ),
        "pacing_retention": (
            "slow elevator pacing",
            f"across {n_reels} fetched reels, your videos linger too long in setup before reaching the payoff, which causes people to drop off halfway through.",
        ),
        "brand_niche_fit": (
            "blurry page focus",
            f"across {n_reels} fetched reels, your captions and framing rarely signal your {business_type} offer, leaving cold viewers unsure why to follow.",
        ),
        "cta_conversion": (
            "missing viewer next step",
            f"across {n_reels} fetched reels, your videos end without telling viewers what to do next, so people watch passively and leave without acting.",
        ),
    }

    ordered = sorted(scorecard.items(), key=lambda kv: kv[1])
    weak_items = [(k, v) for k, v in ordered if v < 75]
    if not weak_items:
        weak_items = ordered[:2]

    return [
        {"title": card_templates[k][0], "detail": card_templates[k][1]}
        for k, _ in weak_items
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
        "problem_cards": _build_problem_cards(target, clean_type, profile, scorecard),
        "scorecard": scorecard,
        "scorecard_notes": notes,
        "seven_day_plan": _build_seven_day_plan(clean_type, profile, scorecard),
        "jammie_url": JAMMIE_URL,
    }

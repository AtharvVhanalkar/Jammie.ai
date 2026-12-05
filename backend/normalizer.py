"""Input normalization for Instagram and YouTube URLs or handles."""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import urlparse


@dataclass(frozen=True)
class NormalizedTarget:
    platform: str  # "instagram" | "youtube"
    target_type: str  # "profile" | "reel" | "video" | "short"
    handle: str  # e.g. "@brandhandle" or "@youtube" / video label
    target_id: str  # username, reel shortcode, or youtube id
    canonical_url: str
    cache_key: str
    raw_input: str


_HANDLE_RE = re.compile(r"^@([a-zA-Z0-9._]{1,30})$")
_IG_RESERVED = {"p", "reel", "reels", "tv", "stories", "explore", "accounts", "direct"}


def _ensure_scheme(raw: str) -> str:
    if raw.startswith(("http://", "https://")):
        return raw
    return f"https://{raw}"


def normalize_input(raw_input: str) -> NormalizedTarget:
    """Parse @handle, Instagram URL, or YouTube URL into a normalized target."""
    cleaned = (raw_input or "").strip()
    if not cleaned:
        raise ValueError("URL or handle is required.")

    # Direct @handle input -> treat as Instagram profile
    handle_match = _HANDLE_RE.match(cleaned)
    if handle_match:
        username = handle_match.group(1).lower()
        return NormalizedTarget(
            platform="instagram",
            target_type="profile",
            handle=f"@{username}",
            target_id=username,
            canonical_url=f"https://www.instagram.com/{username}/",
            cache_key=f"ig:profile:{username}",
            raw_input=cleaned,
        )

    parsed = urlparse(_ensure_scheme(cleaned))
    host = (parsed.netloc or "").lower().removeprefix("www.").removeprefix("m.")
    segments = [seg for seg in parsed.path.split("/") if seg]

    if "instagram.com" in host or "instagr.am" in host:
        if len(segments) >= 2 and segments[0].lower() in {"reel", "reels", "p", "tv"}:
            kind = "reel" if segments[0].lower() in {"reel", "reels"} else "video"
            shortcode = segments[1]
            return NormalizedTarget(
                platform="instagram",
                target_type=kind,
                handle=f"reel/{shortcode}",
                target_id=shortcode,
                canonical_url=f"https://www.instagram.com/reel/{shortcode}/",
                cache_key=f"ig:{kind}:{shortcode}",
                raw_input=cleaned,
            )

        username = segments[0].lstrip("@").lower() if segments else "brand"
        if username in _IG_RESERVED or not username:
            username = "brand"
        return NormalizedTarget(
            platform="instagram",
            target_type="profile",
            handle=f"@{username}",
            target_id=username,
            canonical_url=f"https://www.instagram.com/{username}/",
            cache_key=f"ig:profile:{username}",
            raw_input=cleaned,
        )

    if "youtube.com" in host or "youtu.be" in host:
        if "youtu.be" in host and segments:
            vid = segments[0]
            return NormalizedTarget(
                platform="youtube",
                target_type="video",
                handle=f"yt/{vid}",
                target_id=vid,
                canonical_url=f"https://www.youtube.com/watch?v={vid}",
                cache_key=f"yt:video:{vid}",
                raw_input=cleaned,
            )

        if len(segments) >= 2 and segments[0].lower() == "shorts":
            vid = segments[1]
            return NormalizedTarget(
                platform="youtube",
                target_type="short",
                handle=f"shorts/{vid}",
                target_id=vid,
                canonical_url=f"https://www.youtube.com/shorts/{vid}",
                cache_key=f"yt:short:{vid}",
                raw_input=cleaned,
            )

        if segments and segments[0].startswith("@"):
            channel = segments[0].lower()
            return NormalizedTarget(
                platform="youtube",
                target_type="profile",
                handle=channel,
                target_id=channel.lstrip("@"),
                canonical_url=f"https://www.youtube.com/{channel}",
                cache_key=f"yt:profile:{channel}",
                raw_input=cleaned,
            )

        # Fallback YouTube URL (watch?v=... or channel path)
        target_id = segments[-1] if segments else "youtube"
        if "v=" in parsed.query:
            for part in parsed.query.split("&"):
                if part.startswith("v=") and len(part) > 2:
                    target_id = part[2:]
                    break
        return NormalizedTarget(
            platform="youtube",
            target_type="video" if "watch" in parsed.path else "profile",
            handle=f"@{target_id}" if not target_id.startswith("@") else target_id,
            target_id=target_id,
            canonical_url=f"https://www.youtube.com/{'/'.join(segments)}"
            if segments
            else "https://www.youtube.com/",
            cache_key=f"yt:generic:{target_id}",
            raw_input=cleaned,
        )

    raise ValueError("Unsupported URL. Paste an Instagram handle/URL or YouTube URL.")

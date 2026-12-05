"""Strict platform validation & input normalization for Instagram and YouTube."""

from __future__ import annotations

import re
from dataclasses import dataclass
from urllib.parse import parse_qs, urlparse

INVALID_LINK_MSG = (
    "Please enter a valid Instagram or YouTube profile, Reel, or video link."
)

_HANDLE_RE = re.compile(r"^@([a-zA-Z0-9](?:[a-zA-Z0-9._]{0,28}[a-zA-Z0-9])?)$")
_IG_HANDLE_SEG_RE = re.compile(r"^[a-zA-Z0-9](?:[a-zA-Z0-9._]{0,28}[a-zA-Z0-9])?$")
_REEL_CODE_RE = re.compile(r"^[a-zA-Z0-9_-]{3,64}$")
_YT_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{4,64}$")

_IG_HOSTS = {"instagram.com", "www.instagram.com", "m.instagram.com"}
_YT_HOSTS = {"youtube.com", "www.youtube.com", "m.youtube.com"}
_YOUTU_BE_HOSTS = {"youtu.be", "www.youtu.be"}

_IG_RESERVED = {
    "p",
    "reel",
    "reels",
    "tv",
    "stories",
    "explore",
    "accounts",
    "direct",
    "about",
    "legal",
    "developer",
}


@dataclass(frozen=True)
class NormalizedTarget:
    platform: str  # "instagram" | "youtube"
    target_type: str  # "profile" | "reel" | "video" | "short"
    handle: str  # e.g. "@brandhandle" or "reel/<code>"
    target_id: str  # username, reel shortcode, or youtube id
    canonical_url: str
    cache_key: str
    raw_input: str


def _parse_strict_url(raw: str):
    if any(ch.isspace() for ch in raw):
        raise ValueError(INVALID_LINK_MSG)
    if raw.startswith(("/", "\\", "file:", "javascript:", "data:")):
        raise ValueError(INVALID_LINK_MSG)

    candidate = raw if raw.startswith(("http://", "https://")) else f"https://{raw}"
    parsed = urlparse(candidate)
    if parsed.scheme not in {"http", "https"} or not parsed.netloc:
        raise ValueError(INVALID_LINK_MSG)
    if "@" in parsed.netloc or ":" in parsed.netloc.split(".")[-1]:
        raise ValueError(INVALID_LINK_MSG)
    return parsed


def normalize_input(raw_input: str) -> NormalizedTarget:
    """Validate and parse @handle, Instagram URL, or YouTube URL."""
    cleaned = (raw_input or "").strip()
    if not cleaned:
        raise ValueError(INVALID_LINK_MSG)

    # Explicit @handle for Instagram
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

    parsed = _parse_strict_url(cleaned)
    host = parsed.netloc.lower()
    segments = [seg for seg in parsed.path.split("/") if seg]

    # Strict Instagram validation
    if host in _IG_HOSTS:
        if (
            len(segments) == 2
            and segments[0].lower() in {"reel", "reels"}
            and _REEL_CODE_RE.match(segments[1])
        ):
            shortcode = segments[1]
            return NormalizedTarget(
                platform="instagram",
                target_type="reel",
                handle=f"reel/{shortcode}",
                target_id=shortcode,
                canonical_url=f"https://www.instagram.com/reel/{shortcode}/",
                cache_key=f"ig:reel:{shortcode}",
                raw_input=cleaned,
            )

        if len(segments) in {1, 2}:
            username_raw = segments[0].lstrip("@")
            if len(segments) == 2 and segments[1].lower() != "reels":
                raise ValueError(INVALID_LINK_MSG)
            if (
                username_raw.lower() in _IG_RESERVED
                or not _IG_HANDLE_SEG_RE.match(username_raw)
            ):
                raise ValueError(INVALID_LINK_MSG)
            username = username_raw.lower()
            return NormalizedTarget(
                platform="instagram",
                target_type="profile",
                handle=f"@{username}",
                target_id=username,
                canonical_url=f"https://www.instagram.com/{username}/",
                cache_key=f"ig:profile:{username}",
                raw_input=cleaned,
            )

        raise ValueError(INVALID_LINK_MSG)

    # Strict youtu.be validation
    if host in _YOUTU_BE_HOSTS:
        if len(segments) == 1 and _YT_ID_RE.match(segments[0]):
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
        raise ValueError(INVALID_LINK_MSG)

    # Strict youtube.com validation
    if host in _YT_HOSTS:
        if len(segments) == 1 and segments[0] == "watch":
            qs = parse_qs(parsed.query)
            vid = (qs.get("v") or [""])[0]
            if _YT_ID_RE.match(vid):
                return NormalizedTarget(
                    platform="youtube",
                    target_type="video",
                    handle=f"yt/{vid}",
                    target_id=vid,
                    canonical_url=f"https://www.youtube.com/watch?v={vid}",
                    cache_key=f"yt:video:{vid}",
                    raw_input=cleaned,
                )
            raise ValueError(INVALID_LINK_MSG)

        if len(segments) == 2 and segments[0].lower() == "shorts" and _YT_ID_RE.match(segments[1]):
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

        if segments and segments[0].startswith("@") and len(segments) in {1, 2}:
            if len(segments) == 2 and segments[1].lower() not in {"shorts", "videos", "streams"}:
                raise ValueError(INVALID_LINK_MSG)
            if _HANDLE_RE.match(segments[0]):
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
            raise ValueError(INVALID_LINK_MSG)

        if len(segments) in {2, 3} and segments[0].lower() in {"channel", "c", "user"}:
            if len(segments) == 3 and segments[2].lower() not in {"shorts", "videos", "streams"}:
                raise ValueError(INVALID_LINK_MSG)
            cid = segments[1]
            if _YT_ID_RE.match(cid):
                return NormalizedTarget(
                    platform="youtube",
                    target_type="profile",
                    handle=f"yt/{cid}",
                    target_id=cid,
                    canonical_url=f"https://www.youtube.com/{segments[0].lower()}/{cid}",
                    cache_key=f"yt:channel:{cid}",
                    raw_input=cleaned,
                )

        raise ValueError(INVALID_LINK_MSG)

    raise ValueError(INVALID_LINK_MSG)

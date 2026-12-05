"""Server-side top-10 Reels & social metadata fetcher with resilient fallback."""

from __future__ import annotations

import html
import re
from dataclasses import asdict, dataclass, field
from typing import Any, Optional

import httpx

from backend.cache import MetadataCache
from backend.normalizer import NormalizedTarget

MAX_TOP_REELS = 10

_USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
)

_META_TAG_RE = re.compile(
    r'<meta[^>]+(?:property|name)=["\']([^"\']+)["\'][^>]+content=["\']([^"\']*)["\']',
    re.IGNORECASE,
)
_META_TAG_REV_RE = re.compile(
    r'<meta[^>]+content=["\']([^"\']*)["\'][^>]+(?:property|name)=["\']([^"\']+)["\']',
    re.IGNORECASE,
)


@dataclass
class ReelItem:
    caption: str = ""
    duration_sec: Optional[float] = None
    timestamp: Optional[int] = None
    is_video: bool = True
    view_count: Optional[int] = None
    like_count: Optional[int] = None
    shortcode: str = ""


@dataclass
class FetchedProfile:
    data_mode: str = "fallback"  # "live" | "partial" | "fallback"
    display_name: str = ""
    bio: str = ""
    external_url: str = ""
    is_private: bool = False
    reels: list[ReelItem] = field(default_factory=list)
    source_note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "FetchedProfile":
        reels = [ReelItem(**r) for r in data.get("reels", [])]
        return cls(
            data_mode=data.get("data_mode", "fallback"),
            display_name=data.get("display_name", ""),
            bio=data.get("bio", ""),
            external_url=data.get("external_url", ""),
            is_private=bool(data.get("is_private", False)),
            reels=reels[:MAX_TOP_REELS],
            source_note=data.get("source_note", ""),
        )


def _extract_meta_tags(raw_html: str) -> dict[str, str]:
    tags: dict[str, str] = {}
    for key, val in _META_TAG_RE.findall(raw_html):
        tags[key.lower()] = html.unescape(val).strip()
    for val, key in _META_TAG_REV_RE.findall(raw_html):
        tags.setdefault(key.lower(), html.unescape(val).strip())
    return tags


def _extract_top_ig_reels(user: dict[str, Any]) -> list[ReelItem]:
    """Collect public video/Reel items and return up to the top 10."""
    items: list[ReelItem] = []
    timelines = [
        user.get("edge_felix_video_timeline", {}),
        user.get("edge_owner_to_timeline_media", {}),
    ]
    seen_keys: set[str] = set()

    for timeline in timelines:
        for edge in timeline.get("edges", [])[:24]:
            node = edge.get("node", {})
            is_video = bool(node.get("is_video", False))
            product_type = (node.get("product_type") or "").lower()
            # Prefer actual videos/reels when available
            if not is_video and product_type not in {"clips", "igtv"}:
                continue

            shortcode = node.get("shortcode") or ""
            caption_edges = node.get("edge_media_to_caption", {}).get("edges", [])
            caption = ""
            if caption_edges:
                caption = (caption_edges[0].get("node", {}).get("text", "") or "").strip()

            dedup_key = shortcode or caption[:80]
            if dedup_key and dedup_key in seen_keys:
                continue
            if dedup_key:
                seen_keys.add(dedup_key)

            duration = node.get("video_duration")
            views = node.get("video_view_count")
            likes = node.get("edge_liked_by", {}).get("count") or node.get(
                "edge_media_preview_like", {}
            ).get("count")

            items.append(
                ReelItem(
                    caption=caption,
                    duration_sec=float(duration) if duration is not None else None,
                    timestamp=node.get("taken_at_timestamp"),
                    is_video=True,
                    view_count=int(views) if views is not None else None,
                    like_count=int(likes) if likes is not None else None,
                    shortcode=shortcode,
                )
            )

    # Rank by public views/likes if available, otherwise recency
    items.sort(
        key=lambda r: (
            r.view_count or 0,
            r.like_count or 0,
            r.timestamp or 0,
        ),
        reverse=True,
    )
    return items[:MAX_TOP_REELS]


async def _fetch_instagram(
    client: httpx.AsyncClient, target: NormalizedTarget
) -> FetchedProfile:
    if target.target_type == "profile":
        api_url = (
            f"https://www.instagram.com/api/v1/users/web_profile_info/"
            f"?username={target.target_id}"
        )
        headers = {
            "User-Agent": _USER_AGENT,
            "x-ig-app-id": "936619743392459",
            "Accept": "application/json",
            "Referer": "https://www.instagram.com/",
        }
        try:
            resp = await client.get(api_url, headers=headers)
            if resp.status_code == 200 and "application/json" in resp.headers.get(
                "content-type", ""
            ):
                user = resp.json().get("data", {}).get("user")
                if user:
                    reels = _extract_top_ig_reels(user)
                    is_private = bool(user.get("is_private", False))
                    mode = "live" if reels else "partial"
                    return FetchedProfile(
                        data_mode=mode,
                        display_name=user.get("full_name", "") or target.handle,
                        bio=user.get("biography", "") or "",
                        external_url=user.get("external_url", "") or "",
                        is_private=is_private,
                        reels=reels,
                        source_note=f"instagram public profile api ({len(reels)} top reels)",
                    )
        except Exception:
            pass

    try:
        resp = await client.get(
            target.canonical_url,
            headers={
                "User-Agent": _USER_AGENT,
                "Accept": "text/html,application/xhtml+xml",
                "Accept-Language": "en-US,en;q=0.9",
            },
        )
        if resp.status_code == 200 and resp.text:
            tags = _extract_meta_tags(resp.text)
            og_title = tags.get("og:title", "")
            og_desc = tags.get("og:description") or tags.get("description", "")
            if og_desc and "login" not in og_title.lower():
                reels = []
                if target.target_type == "reel":
                    reels.append(
                        ReelItem(caption=og_desc, is_video=True, shortcode=target.target_id)
                    )
                return FetchedProfile(
                    data_mode="partial",
                    display_name=og_title or target.handle,
                    bio=og_desc,
                    reels=reels[:MAX_TOP_REELS],
                    source_note="instagram public og metadata",
                )
    except Exception:
        pass

    return FetchedProfile(
        data_mode="fallback",
        display_name=target.handle,
        source_note="instagram rate-limited or login-walled; using niche benchmarks",
    )


async def _fetch_youtube(
    client: httpx.AsyncClient, target: NormalizedTarget
) -> FetchedProfile:
    if target.target_type in {"video", "short"}:
        try:
            resp = await client.get(
                "https://www.youtube.com/oembed",
                params={"url": target.canonical_url, "format": "json"},
                headers={"User-Agent": _USER_AGENT},
            )
            if resp.status_code == 200:
                data = resp.json()
                title = (data.get("title") or "").strip()
                author = (data.get("author_name") or "").strip()
                if title:
                    return FetchedProfile(
                        data_mode="partial",
                        display_name=author or target.handle,
                        bio=title,
                        reels=[ReelItem(caption=title, is_video=True)],
                        source_note="youtube public oembed",
                    )
        except Exception:
            pass

    try:
        resp = await client.get(
            target.canonical_url,
            headers={"User-Agent": _USER_AGENT, "Accept-Language": "en-US,en;q=0.9"},
        )
        if resp.status_code == 200 and resp.text:
            tags = _extract_meta_tags(resp.text)
            title = tags.get("og:title", "")
            desc = tags.get("og:description") or tags.get("description", "")
            if title or desc:
                reels = [ReelItem(caption=f"{title} — {desc}".strip(" —"), is_video=True)]
                return FetchedProfile(
                    data_mode="partial",
                    display_name=title or target.handle,
                    bio=desc,
                    reels=reels[:MAX_TOP_REELS],
                    source_note="youtube public metadata",
                )
    except Exception:
        pass

    return FetchedProfile(
        data_mode="fallback",
        display_name=target.handle,
        source_note="youtube metadata unavailable; using niche benchmarks",
    )


async def fetch_target_metadata(
    target: NormalizedTarget, cache: MetadataCache
) -> FetchedProfile:
    """Fetch up to top 10 public Reels/metadata for target with cache + fallback."""
    cached = cache.get(target.cache_key)
    if cached is not None:
        return FetchedProfile.from_dict(cached)

    async with httpx.AsyncClient(timeout=5.5, follow_redirects=True) as client:
        if target.platform == "instagram":
            profile = await _fetch_instagram(client, target)
        else:
            profile = await _fetch_youtube(client, target)

    cache.set(target.cache_key, profile.to_dict())
    return profile

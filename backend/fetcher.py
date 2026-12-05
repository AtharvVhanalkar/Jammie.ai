"""Server-side top-10 Reels & social metadata fetcher with Apify, curl_cffi, and block detection."""

from __future__ import annotations

import asyncio
import html
import logging
import re
from dataclasses import asdict, dataclass, field
from datetime import datetime
from typing import Any, Optional

import httpx
from apify_client import ApifyClient

from backend.cache import MetadataCache
from backend.config import (
    get_ig_session_cookies,
    get_reels_fetcher_api_key,
)
from backend.normalizer import NormalizedTarget

logger = logging.getLogger(__name__)

try:
    from curl_cffi import requests as cffi_requests  # type: ignore
except ImportError:  # pragma: no cover - optional runtime dependency
    cffi_requests = None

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
    comment_count: Optional[int] = None
    shortcode: str = ""
    url: str = ""


@dataclass
class FetchedProfile:
    data_mode: str = "fallback"  # "live" | "partial" | "fallback"
    fetch_status: str = "blocked_by_instagram"  # "fetched" | "blocked_by_instagram" | "fetch_blocked" | "zero_reels_confirmed"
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
        default_status = "fetched" if reels else "blocked_by_instagram"
        return cls(
            data_mode=data.get("data_mode", "fallback"),
            fetch_status=data.get("fetch_status", default_status),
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


def _is_ig_login_wall(status_code: int, final_url: str = "", body_text: str = "") -> bool:
    if status_code in {400, 401, 403, 429}:
        return True
    lower_url = (final_url or "").lower()
    if "/accounts/login" in lower_url or "challenge" in lower_url:
        return True
    lower_body = (body_text or "")[:4000].lower()
    return (
        '"require_login":true' in lower_body
        or '"require_login": true' in lower_body
        or "login • instagram" in lower_body
    )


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
            comments = node.get("edge_media_to_comment", {}).get("count")

            items.append(
                ReelItem(
                    caption=caption,
                    duration_sec=float(duration) if duration is not None else None,
                    timestamp=node.get("taken_at_timestamp"),
                    is_video=True,
                    view_count=int(views) if views is not None else None,
                    like_count=int(likes) if likes is not None else None,
                    comment_count=int(comments) if comments is not None else None,
                    shortcode=shortcode,
                    url=f"https://www.instagram.com/reel/{shortcode}/" if shortcode else "",
                )
            )

    items.sort(
        key=lambda r: (
            r.view_count or 0,
            r.like_count or 0,
            r.timestamp or 0,
        ),
        reverse=True,
    )
    return items[:MAX_TOP_REELS]


def _parse_external_reels(raw_items: list[dict[str, Any]]) -> list[ReelItem]:
    """Normalize items from external Reels API (e.g. Apify instagram-reel-scraper)."""
    items: list[ReelItem] = []
    for row in raw_items:
        if not isinstance(row, dict) or row.get("error"):
            continue
        shortcode = str(row.get("shortCode") or row.get("shortcode") or "").strip()
        url = str(row.get("url") or "").strip()
        caption = str(row.get("caption") or "").strip()
        duration = row.get("videoDuration") or row.get("duration")
        views = row.get("videoViewCount") or row.get("videoPlayCount") or row.get("views")
        likes = row.get("likesCount") or row.get("likes")
        comments = row.get("commentsCount") or row.get("comments")
        ts = row.get("timestamp")
        ts_int: Optional[int] = None
        if isinstance(ts, (int, float)):
            ts_int = int(ts)
        elif isinstance(ts, str) and ts.strip():
            try:
                ts_int = int(datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp())
            except ValueError:
                ts_int = None

        items.append(
            ReelItem(
                caption=caption,
                duration_sec=float(duration) if duration is not None else None,
                timestamp=ts_int,
                is_video=True,
                view_count=int(views) if views is not None else None,
                like_count=int(likes) if likes is not None else None,
                comment_count=int(comments) if comments is not None else None,
                shortcode=shortcode,
                url=url or (f"https://www.instagram.com/reel/{shortcode}/" if shortcode else ""),
            )
        )

    items.sort(
        key=lambda r: (r.view_count or 0, r.like_count or 0, r.timestamp or 0),
        reverse=True,
    )
    return items[:MAX_TOP_REELS]


async def _fetch_instagram_via_apify(
    target: NormalizedTarget,
) -> Optional[FetchedProfile]:
    """Fetch up to top 10 Reels via apify/instagram-reel-scraper, then apify/instagram-scraper."""
    api_key = get_reels_fetcher_api_key()
    if not api_key:
        return None

    reel_scraper_input = {
        "username": [
            target.canonical_url if target.target_type == "reel" else target.target_id
        ],
        "resultsLimit": MAX_TOP_REELS,
    }
    fallback_direct_url = (
        target.canonical_url
        if target.target_type == "reel"
        else f"https://www.instagram.com/{target.target_id}/reels/"
    )
    ig_scraper_input = {
        "resultsType": "reels",
        "directUrls": [fallback_direct_url],
        "resultsLimit": MAX_TOP_REELS,
        "addParentData": False,
    }

    actors_to_try: list[tuple[str, dict[str, Any]]] = [
        ("apify/instagram-reel-scraper", reel_scraper_input),
        ("apify/instagram-scraper", ig_scraper_input),
    ]

    last_error = ""
    for actor_id, run_input in actors_to_try:
        def _run_actor() -> tuple[str, list[dict[str, Any]]]:
            client = ApifyClient(api_key)
            run = client.actor(actor_id).call(run_input=run_input)
            if isinstance(run, dict):
                status = str(run.get("status") or "UNKNOWN")
                dataset_id = run.get("defaultDatasetId")
            else:
                status = str(getattr(run, "status", None) or "UNKNOWN")
                dataset_id = getattr(run, "default_dataset_id", None)
            items = list(client.dataset(dataset_id).iterate_items()) if dataset_id else []
            return status, items

        try:
            run_status, raw_items = await asyncio.to_thread(_run_actor)
        except Exception as exc:
            last_error = f"{actor_id} failed: {exc}"
            logger.warning("Apify %s exception for %s: %s", actor_id, target.handle, exc)
            continue

        if run_status not in {"SUCCEEDED", "UNKNOWN"} and not raw_items:
            last_error = f"{actor_id} ended with status {run_status}"
            logger.warning("Apify %s status %s for %s", actor_id, run_status, target.handle)
            continue

        reels = _parse_external_reels(raw_items)
        if reels:
            return FetchedProfile(
                data_mode="live",
                fetch_status="fetched",
                display_name=target.handle,
                reels=reels,
                source_note=f"{actor_id} ({len(reels)} top reels)",
            )

        error_rows = [
            r for r in raw_items if isinstance(r, dict) and (r.get("error") or r.get("errorDescription"))
        ]
        if error_rows:
            err_detail = str(
                error_rows[0].get("errorDescription") or error_rows[0].get("error")
            )
            last_error = f"{actor_id}: {err_detail}"
            logger.warning("Apify %s returned error for %s: %s", actor_id, target.handle, err_detail)
            continue

        if isinstance(raw_items, list) and len(raw_items) == 0 and actor_id == "apify/instagram-scraper":
            return FetchedProfile(
                data_mode="live",
                fetch_status="zero_reels_confirmed",
                display_name=target.handle,
                reels=[],
                source_note=f"{actor_id} confirmed 0 reels",
            )

    if last_error:
        return FetchedProfile(
            data_mode="fallback",
            fetch_status="blocked_by_instagram",
            display_name=target.handle,
            source_note=last_error,
        )
    return None


async def _ig_http_get(
    client: httpx.AsyncClient,
    url: str,
    headers: dict[str, str],
) -> tuple[int, str, str, str]:
    """Perform GET using curl_cffi Chrome impersonation when available, else httpx."""
    cookies_header = get_ig_session_cookies()
    req_headers = dict(headers)
    if cookies_header:
        req_headers["Cookie"] = cookies_header

    if cffi_requests is not None:
        def _run_cffi() -> tuple[int, str, str, str]:
            r = cffi_requests.get(
                url,
                headers=req_headers,
                impersonate="chrome",
                timeout=7,
                allow_redirects=True,
            )
            return r.status_code, str(r.url), r.headers.get("content-type", ""), r.text

        return await asyncio.to_thread(_run_cffi)

    resp = await client.get(url, headers=req_headers)
    return resp.status_code, str(resp.url), resp.headers.get("content-type", ""), resp.text


async def _fetch_instagram(
    client: httpx.AsyncClient, target: NormalizedTarget
) -> FetchedProfile:
    # 1. Primary path: Apify instagram-scraper when REELS_FETCHER_API_KEY is configured
    apify_profile = await _fetch_instagram_via_apify(target)
    if apify_profile is not None:
        return apify_profile

    # 2. Secondary path: curl_cffi Chrome impersonation + optional IG_SESSION_COOKIES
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
            status_code, final_url, content_type, body_text = await _ig_http_get(
                client, api_url, headers
            )
            if _is_ig_login_wall(status_code, final_url, body_text):
                return FetchedProfile(
                    data_mode="fallback",
                    fetch_status="blocked_by_instagram",
                    display_name=target.handle,
                    source_note="blocked by instagram login wall or rate limit",
                )
            if status_code == 200 and "application/json" in content_type.lower():
                import json

                user = json.loads(body_text).get("data", {}).get("user")
                if user:
                    reels = _extract_top_ig_reels(user)
                    is_private = bool(user.get("is_private", False))
                    if reels:
                        status = "fetched"
                        mode = "live"
                    elif not is_private:
                        status = "zero_reels_confirmed"
                        mode = "live"
                    else:
                        status = "blocked_by_instagram"
                        mode = "partial"
                    return FetchedProfile(
                        data_mode=mode,
                        fetch_status=status,
                        display_name=user.get("full_name", "") or target.handle,
                        bio=user.get("biography", "") or "",
                        external_url=user.get("external_url", "") or "",
                        is_private=is_private,
                        reels=reels,
                        source_note=f"instagram public profile api ({len(reels)} top reels)",
                    )
        except Exception:
            pass

    # 3. Direct Reel/profile OpenGraph fallback
    try:
        status_code, final_url, _, body_text = await _ig_http_get(
            client,
            target.canonical_url,
            {
                "User-Agent": _USER_AGENT,
                "Accept": "text/html,application/xhtml+xml",
                "Accept-Language": "en-US,en;q=0.9",
            },
        )
        if _is_ig_login_wall(status_code, final_url, body_text):
            return FetchedProfile(
                data_mode="fallback",
                fetch_status="blocked_by_instagram",
                display_name=target.handle,
                source_note="blocked by instagram login wall or rate limit",
            )
        if status_code == 200 and body_text:
            tags = _extract_meta_tags(body_text)
            og_title = tags.get("og:title", "")
            og_desc = tags.get("og:description") or tags.get("description", "")
            if og_desc and "login" not in og_title.lower():
                reels = []
                if target.target_type == "reel":
                    reels.append(
                        ReelItem(
                            caption=og_desc,
                            is_video=True,
                            shortcode=target.target_id,
                            url=target.canonical_url,
                        )
                    )
                return FetchedProfile(
                    data_mode="partial",
                    fetch_status="fetched" if reels else "blocked_by_instagram",
                    display_name=og_title or target.handle,
                    bio=og_desc,
                    reels=reels[:MAX_TOP_REELS],
                    source_note="instagram public og metadata",
                )
    except Exception:
        pass

    return FetchedProfile(
        data_mode="fallback",
        fetch_status="blocked_by_instagram",
        display_name=target.handle,
        source_note="instagram blocked unauthenticated profile/reels request",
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
                        fetch_status="fetched",
                        display_name=author or target.handle,
                        bio=title,
                        reels=[ReelItem(caption=title, is_video=True, url=target.canonical_url)],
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
                reels = [
                    ReelItem(
                        caption=f"{title} — {desc}".strip(" —"),
                        is_video=True,
                        url=target.canonical_url,
                    )
                ]
                return FetchedProfile(
                    data_mode="partial",
                    fetch_status="fetched",
                    display_name=title or target.handle,
                    bio=desc,
                    reels=reels[:MAX_TOP_REELS],
                    source_note="youtube public metadata",
                )
    except Exception:
        pass

    return FetchedProfile(
        data_mode="fallback",
        fetch_status="fetch_blocked",
        display_name=target.handle,
        source_note="youtube metadata could not be read automatically right now",
    )


async def fetch_target_metadata(
    target: NormalizedTarget, cache: MetadataCache
) -> FetchedProfile:
    """Fetch up to top 10 public Reels/metadata for target with cache + explicit status."""
    fetch_cache_key = f"fetch_v5:{target.cache_key}"
    cached = cache.get(fetch_cache_key)
    if cached is not None:
        return FetchedProfile.from_dict(cached)

    async with httpx.AsyncClient(timeout=5.5, follow_redirects=True) as client:
        if target.platform == "instagram":
            profile = await _fetch_instagram(client, target)
        else:
            profile = await _fetch_youtube(client, target)

    cache.set(fetch_cache_key, profile.to_dict())
    return profile

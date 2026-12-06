"""Tests for strict platform validation, top-10 Reels extraction, AI pipeline, and API."""

from __future__ import annotations

import asyncio
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient

from backend.ai_analyzer import _merge_ai_output
from backend.cache import MetadataCache
from backend.fetcher import (
    FetchedProfile,
    MAX_TOP_REELS,
    ReelItem,
    _extract_top_ig_reels,
    _fetch_instagram_via_apify,
    _is_ig_login_wall,
    _parse_external_reels,
)
from backend.main import app
from backend.normalizer import INVALID_LINK_MSG, normalize_input
from backend.scorer import (
    JAMMIE_URL,
    build_analysis_response,
    compute_overall_score,
    compute_score_verdict,
    score_with_rubric,
)


class StrictValidatorTests(unittest.TestCase):
    def test_valid_instagram_inputs(self) -> None:
        self.assertEqual(normalize_input("@GymShark").handle, "@gymshark")
        self.assertEqual(
            normalize_input("https://www.instagram.com/nike/reels/").handle, "@nike"
        )
        t_reel = normalize_input("https://instagram.com/reels/CxYz123/")
        self.assertEqual(t_reel.target_type, "reel")
        self.assertEqual(t_reel.target_id, "CxYz123")

    def test_valid_youtube_inputs(self) -> None:
        self.assertEqual(
            normalize_input("https://youtu.be/dQw4w9WgXcQ?si=xyz").target_id,
            "dQw4w9WgXcQ",
        )
        self.assertEqual(
            normalize_input("https://www.youtube.com/shorts/abc12345").target_type,
            "short",
        )
        self.assertEqual(
            normalize_input("https://m.youtube.com/@mkbhd/shorts").handle, "@mkbhd"
        )
        self.assertEqual(
            normalize_input("https://www.youtube.com/channel/UCBJycsmduvYEL83R_U4JriQ").platform,
            "youtube",
        )

    def test_rejects_spoofed_and_non_social_inputs(self) -> None:
        bad_inputs = [
            "",
            "hello world",
            "https://notinstagram.com/brand",
            "https://youtube.com.evil.example/@brand",
            "https://evil.com/?next=instagram.com/brand",
            "file:///etc/passwd",
            "/Users/someone/video.mp4",
            "https://www.instagram.com/explore/",
            "https://www.youtube.com/watch",
        ]
        for bad in bad_inputs:
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError) as ctx:
                    normalize_input(bad)
                self.assertEqual(str(ctx.exception), INVALID_LINK_MSG)


class TopTenReelsAndAITests(unittest.TestCase):
    def test_extracts_at_most_top_10_reels_sorted_by_views(self) -> None:
        edges = [
            {
                "node": {
                    "is_video": True,
                    "shortcode": f"sc_{i}",
                    "video_view_count": i * 100,
                    "video_duration": 22.0,
                    "edge_media_to_caption": {"edges": [{"node": {"text": f"reel {i}"}}]},
                }
            }
            for i in range(15)
        ]
        user = {"edge_felix_video_timeline": {"edges": edges}}
        reels = _extract_top_ig_reels(user)
        self.assertEqual(len(reels), MAX_TOP_REELS)
        self.assertEqual(reels[0].view_count, 1400)
        self.assertEqual(reels[-1].view_count, 500)

    def test_score_verdict_ranges(self) -> None:
        self.assertEqual(compute_score_verdict(0), "certified scroll-past")
        self.assertEqual(compute_score_verdict(39), "certified scroll-past")
        self.assertEqual(compute_score_verdict(40), "pure background noise")
        self.assertEqual(compute_score_verdict(59), "pure background noise")
        self.assertEqual(compute_score_verdict(60), "barely surviving the feed")
        self.assertEqual(compute_score_verdict(74), "barely surviving the feed")
        self.assertEqual(compute_score_verdict(75), "actually kinda dangerous")
        self.assertEqual(compute_score_verdict(89), "actually kinda dangerous")
        self.assertEqual(compute_score_verdict(90), "main character energy")
        self.assertEqual(compute_score_verdict(100), "main character energy")

    def test_ai_merge_preserves_deterministic_scores_and_notes(self) -> None:
        target = normalize_input("@glowlab")
        profile = FetchedProfile(
            data_mode="live",
            bio="clean skincare for sensitive skin",
            reels=[ReelItem(caption="serum routine", duration_sec=22.0)],
        )
        scorecard, default_notes = score_with_rubric(target, "beauty & skincare", profile)
        raw_ai = {
            "roast": "your opener reads like an ingredient label, not a hook.",
            "scorecard_notes": {
                "hook_strength": "0/1 fetched reels opened with a hook cue.",
                "pacing_retention": "1/1 reel sits in the 12-38s sweet spot (22s).",
            },
            "seven_day_plan": [{"day": i + 1, "task": f"task {i + 1}"} for i in range(7)],
        }
        merged = _merge_ai_output(
            raw_ai, target, "beauty & skincare", profile, scorecard, default_notes
        )
        self.assertIsNotNone(merged)
        self.assertEqual(merged["scorecard"], scorecard)
        self.assertEqual(merged["overall_score"], compute_overall_score(scorecard))
        self.assertIn("score_verdict", merged)
        self.assertIn("problem_cards", merged)
        self.assertGreaterEqual(len(merged["problem_cards"]), 1)
        self.assertEqual(merged["jammie_url"], JAMMIE_URL)
        self.assertEqual(len(merged["seven_day_plan"]), 7)
        self.assertEqual(
            merged["scorecard_notes"]["hook_strength"],
            "0/1 fetched reels opened with a hook cue.",
        )

    def test_external_reels_parser_and_login_wall_detection(self) -> None:
        self.assertTrue(_is_ig_login_wall(429))
        self.assertTrue(_is_ig_login_wall(200, "https://www.instagram.com/accounts/login/"))
        self.assertTrue(_is_ig_login_wall(200, "", '{"require_login":true}'))
        self.assertFalse(_is_ig_login_wall(200, "https://www.instagram.com/nike/", '{"data":{}}'))

        raw_apify = [
            {
                "shortCode": f"ap_{i}",
                "caption": f"apify reel {i}",
                "videoDuration": 18.0,
                "videoViewCount": i * 500,
                "likesCount": i * 20,
                "timestamp": "2026-10-01T12:00:00.000Z" if i == 11 else 1700000000 + i,
            }
            for i in range(12)
        ]
        parsed = _parse_external_reels(raw_apify)
        self.assertEqual(len(parsed), MAX_TOP_REELS)
        self.assertEqual(parsed[0].view_count, 5500)
        self.assertEqual(parsed[0].shortcode, "ap_11")
        self.assertIsNotNone(parsed[0].timestamp)

    def test_apify_client_actor_call_uses_expected_run_input(self) -> None:
        target = normalize_input("https://www.instagram.com/jaid_bagwan0707/reels/")
        mock_client = MagicMock()
        mock_client.actor.return_value.call.return_value = {
            "status": "SUCCEEDED",
            "defaultDatasetId": "ds_123",
        }
        mock_client.dataset.return_value.iterate_items.return_value = [
            {
                "shortCode": "reel1",
                "url": "https://www.instagram.com/reel/reel1/",
                "caption": "first 3 seconds hook!",
                "videoDuration": 21.5,
                "videoViewCount": 1200,
                "likesCount": 80,
                "timestamp": "2026-10-01T12:00:00.000Z",
            }
        ]

        with (
            patch("backend.fetcher.get_reels_fetcher_api_key", return_value="apify_test_tok"),
            patch("backend.fetcher.ApifyClient", return_value=mock_client),
        ):
            profile = asyncio.run(_fetch_instagram_via_apify(target))

        self.assertIsNotNone(profile)
        self.assertEqual(profile.fetch_status, "fetched")
        self.assertEqual(len(profile.reels), 1)
        mock_client.actor.assert_called_once_with("apify/instagram-reel-scraper")
        mock_client.actor.return_value.call.assert_called_once_with(
            run_input={
                "username": ["jaid_bagwan0707"],
                "resultsLimit": 10,
            }
        )

    def test_sqlite_cache_and_fetch_status_states(self) -> None:
        with TemporaryDirectory() as tmp:
            cache = MetadataCache(db_path=Path(tmp) / "test.db", ttl_seconds=60)
            cache.set("ig:profile:test", {"data_mode": "partial", "bio": "hello"})
            self.assertEqual(cache.get("ig:profile:test")["bio"], "hello")

        target = normalize_input("@glowlab")

        # 1. blocked_by_instagram must NEVER claim 0 reels posted yet
        blocked = build_analysis_response(
            target,
            "beauty & skincare",
            FetchedProfile(data_mode="fallback", fetch_status="blocked_by_instagram"),
        )
        self.assertEqual(blocked["fetch_status"], "blocked_by_instagram")
        self.assertFalse(blocked["zero_reels"])
        self.assertEqual(blocked["reels_analyzed"], 0)
        self.assertEqual(blocked["overall_score"], 0)
        self.assertIn("blocked automatic reading", blocked["roast"].lower())
        self.assertIn("instagram.com/reel/", blocked["roast"].lower())
        self.assertNotIn("0 reels posted yet", blocked["roast"].lower())

        # 2. zero_reels_confirmed must set zero_reels=True and 0%
        zero_confirmed = build_analysis_response(
            target,
            "beauty & skincare",
            FetchedProfile(data_mode="live", fetch_status="zero_reels_confirmed"),
        )
        self.assertEqual(zero_confirmed["fetch_status"], "zero_reels_confirmed")
        self.assertTrue(zero_confirmed["zero_reels"])
        self.assertEqual(zero_confirmed["overall_score"], 0)
        for note in zero_confirmed["scorecard_notes"].values():
            self.assertIn("0 reels posted yet", note.lower())
        self.assertIn("first", zero_confirmed["seven_day_plan"][0]["task"].lower())
        self.assertNotIn("jammie", zero_confirmed["seven_day_plan"][-1]["task"].lower())
        self.assertIn("burn out", zero_confirmed["seven_day_plan"][-1]["task"].lower())

        # 3. fetched with reels computes non-zero rubric scores
        fetched = build_analysis_response(
            target,
            "beauty & skincare",
            FetchedProfile(
                data_mode="live",
                fetch_status="fetched",
                bio="clean skincare serum routine",
                reels=[ReelItem(caption="stop scrolling! try this serum", duration_sec=22.0)],
            ),
        )
        self.assertEqual(fetched["fetch_status"], "fetched")
        self.assertFalse(fetched["zero_reels"])
        self.assertEqual(fetched["reels_analyzed"], 1)
        self.assertGreater(fetched["overall_score"], 0)

        for res in (blocked, zero_confirmed, fetched):
            plan_text = " ".join(
                f"{item.get('focus', '')} {item['task']} {item.get('reason', '')}"
                for item in res["seven_day_plan"]
            ).lower()
            for forbidden in ("jammie", "jammie.ai", "waitlist", "sign up"):
                self.assertNotIn(forbidden, plan_text)

            combined_text = " ".join(
                [
                    res["roast"],
                    *res["scorecard_notes"].values(),
                    plan_text,
                ]
            ).lower()
            for jargon in ("cta", "roi", "kpi", "d2c", "b2b", "ctr", "seo", "url", "dm"):
                self.assertNotRegex(combined_text, rf"\b{jargon}\b")


class ApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def test_health_and_static_routes(self) -> None:
        self.assertEqual(self.client.get("/api/health").json(), {"status": "ok"})
        for path in ("/", "/results.html", "/styles.css", "/app.js", "/results.js"):
            self.assertEqual(self.client.get(path).status_code, 200)

    def test_analyze_valid_and_spoofed_urls(self) -> None:
        with patch(
            "backend.main.fetch_target_metadata",
            return_value=FetchedProfile(
                data_mode="live",
                fetch_status="fetched",
                reels=[ReelItem(caption="stop scrolling! test reel", duration_sec=20.0)],
            ),
        ):
            ok = self.client.post(
                "/api/analyze",
                json={"url": "https://www.instagram.com/jammie.test/", "business_type": "saas & tech"},
            )
        self.assertEqual(ok.status_code, 200)
        data = ok.json()
        self.assertEqual(data["social"], "@jammie.test")
        self.assertEqual(len(data["seven_day_plan"]), 7)

        bad = self.client.post(
            "/api/analyze",
            json={"url": "https://youtube.com.evil.example/@jammie", "business_type": "other"},
        )
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(bad.json()["detail"], INVALID_LINK_MSG)


if __name__ == "__main__":
    unittest.main()

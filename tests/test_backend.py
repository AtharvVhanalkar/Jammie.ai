"""Tests for strict platform validation, top-10 Reels extraction, AI pipeline, and API."""

from __future__ import annotations

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from backend.ai_analyzer import _merge_ai_output
from backend.cache import MetadataCache
from backend.fetcher import FetchedProfile, MAX_TOP_REELS, ReelItem, _extract_top_ig_reels
from backend.main import app
from backend.normalizer import INVALID_LINK_MSG, normalize_input
from backend.scorer import (
    JAMMIE_URL,
    build_analysis_response,
    compute_overall_score,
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
        self.assertEqual(merged["jammie_url"], JAMMIE_URL)
        self.assertEqual(len(merged["seven_day_plan"]), 7)
        self.assertEqual(
            merged["scorecard_notes"]["hook_strength"],
            "0/1 fetched reels opened with a hook cue.",
        )

    def test_sqlite_cache_and_fallback_scorer(self) -> None:
        with TemporaryDirectory() as tmp:
            cache = MetadataCache(db_path=Path(tmp) / "test.db", ttl_seconds=60)
            cache.set("ig:profile:test", {"data_mode": "partial", "bio": "hello"})
            self.assertEqual(cache.get("ig:profile:test")["bio"], "hello")

        target = normalize_input("@glowlab")
        res = build_analysis_response(target, "beauty & skincare", FetchedProfile())
        self.assertEqual(res["data_mode"], "fallback")
        self.assertIn("scorecard_notes", res)
        self.assertEqual(len(res["scorecard_notes"]), 4)
        self.assertEqual(len(res["seven_day_plan"]), 7)

        combined_text = " ".join(
            [
                res["roast"],
                *res["scorecard_notes"].values(),
                *[item["task"] for item in res["seven_day_plan"]],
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

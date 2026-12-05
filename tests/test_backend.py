"""Tests for Jammie rate-rost backend API, normalizer, cache, and scorer."""

from __future__ import annotations

import asyncio
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi.testclient import TestClient

from backend.cache import MetadataCache
from backend.fetcher import FetchedProfile, ReelItem
from backend.main import app
from backend.normalizer import normalize_input
from backend.scorer import JAMMIE_URL, build_analysis_response


class NormalizerTests(unittest.TestCase):
    def test_instagram_handle_and_urls(self) -> None:
        t1 = normalize_input("@GymShark")
        self.assertEqual(t1.platform, "instagram")
        self.assertEqual(t1.target_type, "profile")
        self.assertEqual(t1.handle, "@gymshark")

        t2 = normalize_input("https://www.instagram.com/nike/?igsh=abc")
        self.assertEqual(t2.platform, "instagram")
        self.assertEqual(t2.handle, "@nike")

        t3 = normalize_input("https://instagram.com/reel/CxYz123/?utm_source=ig")
        self.assertEqual(t3.platform, "instagram")
        self.assertEqual(t3.target_type, "reel")
        self.assertEqual(t3.target_id, "CxYz123")

    def test_youtube_urls(self) -> None:
        t1 = normalize_input("https://youtu.be/dQw4w9WgXcQ?si=xyz")
        self.assertEqual(t1.platform, "youtube")
        self.assertEqual(t1.target_type, "video")
        self.assertEqual(t1.target_id, "dQw4w9WgXcQ")

        t2 = normalize_input("https://www.youtube.com/shorts/abc12345")
        self.assertEqual(t2.platform, "youtube")
        self.assertEqual(t2.target_type, "short")
        self.assertEqual(t2.target_id, "abc12345")

        t3 = normalize_input("https://www.youtube.com/@mkbhd")
        self.assertEqual(t3.platform, "youtube")
        self.assertEqual(t3.handle, "@mkbhd")

    def test_invalid_input_raises(self) -> None:
        with self.assertRaises(ValueError):
            normalize_input("https://example.com/foo")


class CacheAndScorerTests(unittest.TestCase):
    def test_sqlite_cache_roundtrip(self) -> None:
        with TemporaryDirectory() as tmp:
            cache = MetadataCache(db_path=Path(tmp) / "test.db", ttl_seconds=60)
            cache.set("ig:profile:test", {"data_mode": "partial", "bio": "hello"})
            loaded = cache.get("ig:profile:test")
            self.assertIsNotNone(loaded)
            self.assertEqual(loaded["bio"], "hello")

    def test_scorer_contract_and_targeted_roast(self) -> None:
        target = normalize_input("@glowlab")
        profile = FetchedProfile(
            data_mode="live",
            bio="clean skincare for sensitive skin",
            external_url="",
            reels=[
                ReelItem(caption="our new serum just launched today", duration_sec=24.0),
                ReelItem(caption="morning glow routine with vitamin c", duration_sec=20.0),
            ],
        )
        res = build_analysis_response(target, "beauty & skincare", profile)
        self.assertEqual(res["social"], "@glowlab")
        self.assertEqual(res["type"], "beauty & skincare")
        self.assertEqual(res["data_mode"], "live")
        self.assertEqual(res["jammie_url"], JAMMIE_URL)
        self.assertTrue(0 <= res["overall_score"] <= 100)
        self.assertEqual(len(res["seven_day_plan"]), 7)
        for key in ("hook_strength", "pacing_retention", "brand_niche_fit", "cta_conversion"):
            self.assertIn(key, res["scorecard"])
            self.assertTrue(0 <= res["scorecard"][key] <= 100)
        self.assertIn("jammie.ai", res["seven_day_plan"][-1]["task"])


class ApiTests(unittest.TestCase):
    def setUp(self) -> None:
        self.client = TestClient(app)

    def test_health_and_static_routes(self) -> None:
        r = self.client.get("/api/health")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json(), {"status": "ok"})

        for path in ("/", "/results.html", "/styles.css", "/app.js", "/results.js"):
            resp = self.client.get(path)
            self.assertEqual(resp.status_code, 200, f"Failed static route {path}")

    def test_analyze_endpoint_contract(self) -> None:
        resp = self.client.post(
            "/api/analyze",
            json={"url": "https://www.instagram.com/jammie.test/", "business_type": "saas & tech"},
        )
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["social"], "@jammie.test")
        self.assertEqual(data["type"], "saas & tech")
        self.assertIn(data["data_mode"], {"live", "partial", "fallback"})
        self.assertIsInstance(data["overall_score"], int)
        self.assertIsInstance(data["roast"], str)
        self.assertTrue(len(data["roast"]) > 20)
        self.assertEqual(len(data["seven_day_plan"]), 7)
        self.assertEqual(data["jammie_url"], "https://jammie.ai")

    def test_analyze_invalid_url_returns_400(self) -> None:
        resp = self.client.post(
            "/api/analyze",
            json={"url": "https://not-social.example.org/page", "business_type": "other"},
        )
        self.assertEqual(resp.status_code, 400)


if __name__ == "__main__":
    unittest.main()

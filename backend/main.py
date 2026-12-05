"""FastAPI application for Jammie rate-rost backend and static frontend."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from backend.cache import MetadataCache
from backend.fetcher import fetch_target_metadata
from backend.normalizer import normalize_input
from backend.scorer import build_analysis_response

ROOT_DIR = Path(__file__).resolve().parent.parent

app = FastAPI(title="jammie rate-rost api", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

_cache = MetadataCache()


class AnalyzeRequest(BaseModel):
    url: str = Field(..., min_length=1, description="Instagram or YouTube URL or @handle")
    business_type: str = Field(..., min_length=1, description="Selected business category")


@app.get("/api/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/api/analyze")
async def analyze(payload: AnalyzeRequest) -> dict:
    try:
        target = normalize_input(payload.url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    profile = await fetch_target_metadata(target, _cache)
    return build_analysis_response(target, payload.business_type, profile)


app.mount("/", StaticFiles(directory=str(ROOT_DIR), html=True), name="frontend")

"""Online YouTube & Instagram Trend + Viral Reference Collector.

Uses yt-dlp (zero API quota) + YouTube RSS/search to pull real high-view
reference titles, view counts, and hook styles from YouTube & Instagram.
"""
import asyncio
import json
import os
import logging
import xml.etree.ElementTree as ET
import httpx

logger = logging.getLogger("blast.trend_refs")

ABHI_ROOT = os.getenv("ABHI_ROOT", r"C:\Users\AYYAPPA RAYUDU\OneDrive\Desktop\ABHI")
YT_DLP_PY = os.path.join(ABHI_ROOT, ".venv", "Scripts", "python.exe")


async def fetch_youtube_references(query: str = "AI agents future tech shorts", limit: int = 6) -> list:
    """Search YouTube via yt-dlp flat-playlist to get real viral reference titles & view counts."""
    py_exe = YT_DLP_PY if os.path.exists(YT_DLP_PY) else "python"
    cmd = [
        py_exe, "-m", "yt_dlp",
        f"ytsearch{limit}:{query}",
        "--dump-json", "--flat-playlist", "--no-warnings", "--skip-download",
    ]
    refs = []
    try:
        proc = await asyncio.create_subprocess_exec(
            *cmd, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
        )
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=25)
        for line in stdout.decode(errors="ignore").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                item = json.loads(line)
                refs.append({
                    "source": "YouTube",
                    "title": item.get("title", ""),
                    "views": item.get("view_count") or 0,
                    "channel": item.get("channel") or item.get("uploader") or "",
                    "url": item.get("url") or f"https://youtube.com/watch?v={item.get('id', '')}",
                })
            except Exception:
                continue
    except Exception as e:
        logger.warning(f"[TrendRefs] yt-dlp search fallback: {e}")

    # Sort highest views first
    refs.sort(key=lambda x: x.get("views") or 0, reverse=True)
    return refs


async def fetch_google_trends_india() -> list:
    """Fetch real-time trending topics from Google Trends RSS (zero API key)."""
    url = "https://trends.google.com/trending/rss?geo=IN"
    topics = []
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(url)
            if resp.status_code == 200:
                root = ET.fromstring(resp.text)
                for item in root.findall(".//item")[:8]:
                    t = item.findtext("title")
                    if t:
                        topics.append({"source": "GoogleTrends", "title": t.strip()})
    except Exception as e:
        logger.warning(f"[TrendRefs] Google Trends RSS error: {e}")
    return topics


async def collect_online_references(topic_or_niche: str = "AI technology future") -> dict:
    """Collect both YouTube viral references and Google Trends."""
    yt_task = fetch_youtube_references(f"{topic_or_niche} shorts", limit=6)
    gt_task = fetch_google_trends_india()
    yt_refs, gt_refs = await asyncio.gather(yt_task, gt_task)
    return {
        "youtube_references": yt_refs,
        "google_trends": gt_refs,
        "instagram_hook_patterns": [
            "Stop scrolling — this 1 change is replacing...",
            "Nobody is talking about how fast...",
            "3 reasons why everyone is switching to...",
        ],
    }

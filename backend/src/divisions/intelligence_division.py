from typing import List, Dict, Any
import concurrent.futures
from src.state_schema import VideoState, RenderStatus
from src.core.observability import logger
from src.extractors.rss_extractor import RSSExtractor
from src.extractors.youtube_extractor import YouTubeExtractor

def collect_trends(state: VideoState) -> VideoState:
    """Collects raw trends — parallel RSS + YouTube with timeout."""
    state["render_status"] = RenderStatus.EXTRACTING
    state["active_division"] = "Intelligence"
    logger.info("Intelligence Division gathering trends...", extra={"division": "Intelligence", "agent": "TrendCollector"})
    
    all_raw_trends = []
    
    def fetch_rss():
        try:
            rss = RSSExtractor()
            return rss.extract_all()
        except Exception as e:
            logger.warning(f"RSS extraction failed: {e}")
            return []
    
    def fetch_youtube():
        try:
            youtube = YouTubeExtractor()
            if youtube.competitors:
                return youtube.fetch_competitor(youtube.competitors[0])
        except Exception as e:
            logger.warning(f"YouTube extractor skipped: {e}")
        return []
    
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as executor:
        rss_future = executor.submit(fetch_rss)
        yt_future = executor.submit(fetch_youtube)
        try:
            for future in concurrent.futures.as_completed([rss_future, yt_future], timeout=60):
                try:
                    all_raw_trends.extend(future.result())
                except Exception as e:
                    logger.warning(f"Trend source failed: {e}")
        except concurrent.futures.TimeoutError:
            logger.warning("Trend collection timed out before all sources completed.")
    
    logger.info(f"Collected {len(all_raw_trends)} raw trends.")
    state["_raw_trends"] = all_raw_trends
    return state

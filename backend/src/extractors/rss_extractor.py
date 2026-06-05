import yaml
import feedparser
from typing import List, Dict, Any
import socket
socket.setdefaulttimeout(10)
from src.core.observability import logger

class RSSExtractor:
    def __init__(self, config_path: str = "config/rss_feeds.yaml"):
        self.config_path = config_path
        self.feeds = self._load_config()

    def _load_config(self) -> List[Dict[str, str]]:
        try:
            with open(self.config_path, 'r') as f:
                data = yaml.safe_load(f)
                return data.get("feeds", [])
        except Exception as e:
            logger.error(f"Failed to load rss feeds config: {e}")
            return []

    def fetch_feed(self, feed_info: Dict[str, str]) -> List[Dict[str, Any]]:
        name = feed_info.get("name", "unknown")
        url = feed_info.get("url")
        if not url:
            return []
            
        logger.info(f"Fetching RSS feed: {name}")
        try:
            feed = feedparser.parse(url)
            results = []
            for entry in feed.entries[:10]:
                results.append({
                    "source": f"rss_{name}",
                    "title": entry.title,
                    "content": getattr(entry, "summary", ""),
                    "score": 0,
                    "url": entry.link,
                    "published_at": getattr(entry, "published", "")
                })
            return results
        except Exception as e:
            logger.error(f"RSS extraction failed for {name}: {e}")
            return []

    def extract_all(self) -> List[Dict[str, Any]]:
        all_trends = []
        for feed in self.feeds:
            all_trends.extend(self.fetch_feed(feed))
        return all_trends

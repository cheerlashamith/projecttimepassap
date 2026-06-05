import yaml
import requests
import feedparser
import time
from typing import List, Dict, Any
from src.core.observability import logger

class RedditExtractor:
    def __init__(self, config_path: str = "config/subreddits.yaml"):
        self.config_path = config_path
        self.subreddits = self._load_config()
        self.headers = {"User-Agent": "AVPMAS-Trend-Intelligence/1.0 (Local; +https://github.com/yourrepo)"}

    def _load_config(self) -> List[str]:
        try:
            with open(self.config_path, 'r') as f:
                data = yaml.safe_load(f)
                return data.get("subreddits", [])
        except Exception as e:
            logger.error(f"Failed to load subreddits config: {e}")
            return []

    def fetch_subreddit(self, subreddit: str) -> List[Dict[str, Any]]:
        logger.info(f"Fetching Reddit trends for r/{subreddit}")
        url = f"https://www.reddit.com/r/{subreddit}/hot.json?limit=10"
        
        try:
            # 1 req/sec strict rate limit
            time.sleep(1.5)
            response = requests.get(url, headers=self.headers, timeout=10)
            
            if response.status_code == 200:
                data = response.json()
                return self._parse_json(data, subreddit)
            elif response.status_code == 429:
                logger.warning(f"Rate limited by Reddit for r/{subreddit}. Falling back to RSS.")
                return self._fetch_rss(subreddit)
            else:
                logger.error(f"Reddit API returned {response.status_code}. Falling back to RSS.")
                return self._fetch_rss(subreddit)
                
        except Exception as e:
            logger.error(f"Reddit extraction failed for r/{subreddit}: {e}. Falling back to RSS.")
            return self._fetch_rss(subreddit)

    def _fetch_rss(self, subreddit: str) -> List[Dict[str, Any]]:
        url = f"https://www.reddit.com/r/{subreddit}/hot.rss"
        try:
            time.sleep(1.5)
            feed = feedparser.parse(url)
            results = []
            for entry in feed.entries[:10]:
                results.append({
                    "source": f"reddit_r_{subreddit}",
                    "title": entry.title,
                    "content": getattr(entry, "summary", ""),
                    "score": 0, # RSS doesn't provide upvotes
                    "url": entry.link,
                    "published_at": getattr(entry, "published", "")
                })
            return results
        except Exception as e:
            logger.error(f"Reddit RSS fallback failed for r/{subreddit}: {e}")
            return []

    def _parse_json(self, data: dict, subreddit: str) -> List[Dict[str, Any]]:
        results = []
        children = data.get("data", {}).get("children", [])
        for child in children:
            post = child.get("data", {})
            if post.get("stickied"):
                continue
                
            results.append({
                "source": f"reddit_r_{subreddit}",
                "title": post.get("title", ""),
                "content": post.get("selftext", ""),
                "score": post.get("score", 0),
                "url": f"https://reddit.com{post.get('permalink', '')}",
                "published_at": str(post.get("created_utc", ""))
            })
        return results

    def extract_all(self) -> List[Dict[str, Any]]:
        all_trends = []
        for sub in self.subreddits:
            all_trends.extend(self.fetch_subreddit(sub))
        return all_trends

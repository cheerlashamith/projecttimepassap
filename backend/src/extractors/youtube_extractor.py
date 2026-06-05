import yaml
import json
import subprocess
from typing import List, Dict, Any
from src.core.observability import logger

class YouTubeExtractor:
    def __init__(self, config_path: str = "config/competitors.yaml"):
        self.config_path = config_path
        self.competitors = self._load_config()

    def _load_config(self) -> List[str]:
        try:
            with open(self.config_path, 'r') as f:
                data = yaml.safe_load(f)
                return data.get("competitors", [])
        except Exception as e:
            logger.error(f"Failed to load competitors config: {e}")
            return []

    def _run_ytdlp(self, query: str, max_results: int = 1) -> List[Dict[str, Any]]:
        """Runs yt-dlp to extract metadata as JSON without downloading."""
        import sys
        cmd = [
            sys.executable, "-m", "yt_dlp",
            "--dump-json",
            "--flat-playlist",
            "--playlist-end", str(max_results),
            "--ignore-errors",
            query
        ]
        
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=5)
            if result.returncode != 0 and not result.stdout:
                logger.error(f"yt-dlp failed for query {query}: {result.stderr}")
                return []
                
            videos = []
            for line in result.stdout.splitlines():
                if not line.strip():
                    continue
                try:
                    data = json.loads(line)
                    videos.append({
                        "source": "youtube",
                        "title": data.get("title", ""),
                        "content": data.get("description", ""),
                        "score": data.get("view_count", 0),
                        "url": data.get("url", data.get("webpage_url", "")),
                        "published_at": str(data.get("upload_date", ""))
                    })
                except json.JSONDecodeError:
                    continue
            return videos
            
        except subprocess.TimeoutExpired:
            logger.error(f"yt-dlp timed out for query {query}")
            return []
        except Exception as e:
            logger.error(f"yt-dlp execution error: {e}")
            return []

    def fetch_competitor(self, url: str) -> List[Dict[str, Any]]:
        logger.info(f"Scraping competitor channel: {url}")
        # Append /videos if it's a channel root to get latest uploads
        if not url.endswith("/videos"):
            url = url.rstrip("/") + "/videos"
        return self._run_ytdlp(url, max_results=1)
        
    def fetch_keyword(self, keyword: str) -> List[Dict[str, Any]]:
        logger.info(f"Searching YouTube for keyword: {keyword}")
        return self._run_ytdlp(f"ytsearch1:{keyword}", max_results=1)

    def extract_all(self, keywords: List[str] = None) -> List[Dict[str, Any]]:
        all_trends = []
        for comp in self.competitors:
            all_trends.extend(self.fetch_competitor(comp))
            
        if keywords:
            for kw in keywords:
                all_trends.extend(self.fetch_keyword(kw))
                
        return all_trends

import re
from typing import Optional, Dict, Any
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api.formatters import TextFormatter
from src.core.observability import logger

def extract_video_id(youtube_url: str) -> Optional[str]:
    """Extracts the video ID from a typical YouTube URL."""
    # Match standard youtube.com/watch?v=, youtu.be/, and youtube.com/shorts/
    patterns = [
        r"(?:v=|\/)([0-9A-Za-z_-]{11}).*",
        r"youtu\.be\/([0-9A-Za-z_-]{11})",
        r"youtube\.com\/shorts\/([0-9A-Za-z_-]{11})"
    ]
    for pattern in patterns:
        match = re.search(pattern, youtube_url)
        if match:
            return match.group(1)
    return None

def fetch_transcript(youtube_url: str) -> Optional[str]:
    """
    Fetches the transcript for a YouTube video.
    Returns plain text transcript or None if extraction fails.
    """
    video_id = extract_video_id(youtube_url)
    if not video_id:
        logger.error(f"Could not extract video ID from URL: {youtube_url}", extra={"component": "transcript_extractor"})
        return None
        
    try:
        logger.info(f"Fetching transcript for video ID: {video_id}", extra={"component": "transcript_extractor"})
        api = YouTubeTranscriptApi()
        fetched = api.fetch(video_id)
        # Assuming fetched is a list of dictionaries like the old get_transcript
        formatter = TextFormatter()
        return formatter.format_transcript(fetched)
    except Exception as e:
        logger.error(f"Failed to fetch transcript: {str(e)}", extra={"component": "transcript_extractor"})
        return None

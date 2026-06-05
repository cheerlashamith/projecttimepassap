"""
Research Division — Multi-URL Extractor Node

Handles 1 to 20 YouTube URLs. Extracts transcripts for each URL independently.
Per-URL failures are logged and stored as status="failed"; the pipeline continues
as long as at least 1 transcript succeeds. If zero succeed, an error is logged
and the pipeline halts at this node.
"""
from typing import List, Dict, Any
from src.state_schema import VideoState
from src.core.observability import logger
from src.extractors.transcript_extractor import fetch_transcript, extract_video_id


def multi_url_extractor_node(state: VideoState) -> VideoState:
    """
    Extracts transcripts from all provided youtube_urls.
    Stores results in state["transcripts"] as a list of per-URL records.
    """
    urls: List[str] = state.get("youtube_urls", [])
    logger.info(
        f"Multi-URL Extractor starting: {len(urls)} URL(s) to process.",
        extra={"division": "Research", "agent": "MultiURLExtractor"}
    )

    transcript_records: List[Dict[str, Any]] = []
    success_count = 0

    for url in urls:
        video_id = extract_video_id(url)
        record: Dict[str, Any] = {
            "url": url,
            "video_id": video_id,
            "raw_text": None,
            "word_count": 0,
            "status": "failed",
            "error": None
        }

        try:
            raw_text = fetch_transcript(url)
            if raw_text:
                record["raw_text"] = raw_text
                record["word_count"] = len(raw_text.split())
                record["status"] = "success"
                success_count += 1
                logger.info(
                    f"Transcript extracted: {url} ({record['word_count']} words)",
                    extra={"division": "Research", "agent": "MultiURLExtractor"}
                )
            else:
                record["error"] = "fetch_transcript returned None"
                logger.warning(
                    f"No transcript returned for {url}",
                    extra={"division": "Research", "agent": "MultiURLExtractor"}
                )
        except Exception as e:
            record["error"] = str(e)
            logger.error(
                f"Transcript extraction failed for {url}: {e}",
                extra={"division": "Research", "agent": "MultiURLExtractor"}
            )

        transcript_records.append(record)

    state["transcripts"] = transcript_records

    if success_count == 0:
        msg = f"All {len(urls)} transcript extractions failed. Cannot continue Research Mode."
        logger.error(msg, extra={"division": "Research", "agent": "MultiURLExtractor"})
        state["error_logs"].append(msg)
    else:
        logger.info(
            f"Extraction complete: {success_count}/{len(urls)} transcripts succeeded.",
            extra={"division": "Research", "agent": "MultiURLExtractor"}
        )

    return state

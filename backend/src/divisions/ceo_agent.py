from src.state_schema import VideoState, RenderStatus
from src.core.observability import logger


def ceo_agent_node(state: VideoState) -> VideoState:
    """
    CEO Agent — binary mode routing.
    Research Mode:   youtube_urls is non-empty
    Autonomous Mode: youtube_urls is empty
    """
    logger.info(
        "CEO Agent determining next workflow step...",
        extra={"division": "CEO", "agent": "CEO"}
    )

    if state["render_status"] == RenderStatus.PENDING:
        if state.get("youtube_urls"):
            url_count = len(state["youtube_urls"])
            logger.info(
                f"Research Mode selected. {url_count} URL(s) detected.",
                extra={"division": "CEO", "agent": "CEO"}
            )
            state["active_division"] = "Research"
            state["render_status"] = RenderStatus.EXTRACTING
        else:
            logger.info(
                "Autonomous Mode selected. No URLs detected — routing to Trend Intelligence.",
                extra={"division": "CEO", "agent": "CEO"}
            )
            state["active_division"] = "Intelligence"
            state["render_status"] = RenderStatus.EXTRACTING

    elif state["render_status"] == RenderStatus.FAILED:
        logger.warning("Failure detected. Initiating recovery protocol.")
        state["active_division"] = "CEO"
        state["retry_count"] += 1
        state["render_status"] = RenderStatus.RECOVERING

    return state

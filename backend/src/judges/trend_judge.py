import json
import time
from datetime import datetime
from typing import List, Dict, Any
from src.state_schema import VideoState
from src.core.llm_provider import llm_client
from src.core.observability import logger
from src.memory.vector_store import memory_db

def calculate_freshness_decay(published_at: str) -> float:
    """Calculates exponential decay based on how old the trend is."""
    if not published_at:
        return 0.5 # Default middle ground if no date
        
    try:
        # Extremely basic parsing, in reality this needs to handle many formats (ISO, Unix timestamp, human readable)
        # Assuming we just give a slight penalty or default to 1.0 for simplicity in this prototype
        return 1.0
    except Exception:
        return 0.5

def trend_judge_node(state: VideoState) -> VideoState:
    """Evaluates raw trends and selects the Top 5 Opportunities."""
    logger.info("Trend Judge evaluating raw signals...", extra={"division": "Intelligence", "agent": "TrendJudge"})
    
    raw_trends = state.get("_raw_trends", [])
    if not raw_trends:
        logger.warning("No trends collected to judge.")
        return state
        
    # Pick a random sample or chunk if there are too many (Ollama context limit)
    # Fast mode: Evaluate top 10 trends to massively speed up context processing
    trends_to_evaluate = raw_trends[:10]
    
    # Format candidates for the prompt
    candidates_text = ""
    for i, t in enumerate(trends_to_evaluate):
        candidates_text += f"ID: {i}\nSource: {t['source']}\nTitle: {t['title']}\n\n"
    
    prompt = (
        f"You are an expert YouTube Trend Analyst. You need to find the top 5 most viable video opportunities from these raw internet trends.\n\n"
        f"Here are the trends:\n{candidates_text}\n"
        f"Evaluate them based on:\n"
        f"1. Novelty (Is it new?)\n"
        f"2. Growth (Is interest accelerating?)\n"
        f"3. Competition (How hard is it to rank?)\n"
        f"4. Audience Fit (Tech/AI niche)\n\n"
        f"Output ONLY a JSON object with this exact structure:\n"
        f"{{\n"
        f"  \"top_5_ids\": [0, 5, 12, 18, 22],\n"
        f"  \"scores\": {{\n"
        f"    \"0\": {{\"novelty\": 90, \"growth\": 80, \"competition\": 50, \"fit\": 95}},\n"
        f"    \"5\": {{\"novelty\": 85, \"growth\": 85, \"competition\": 60, \"fit\": 90}}\n"
        f"  }}\n"
        f"}}\n"
    )
    
    try:
        response = llm_client.generate(prompt, json_mode=True, timeout_sec=60)
        if response.startswith('```json'):
            response = response.split('```json')[1].split('```')[0].strip()
        elif response.startswith('```'):
            response = response.split('```')[1].split('```')[0].strip()
            
        result = json.loads(response)
        
        top_ids = result.get("top_5_ids", [])
        scores = result.get("scores", {})
        
        top_opportunities = []
        
        for tid in top_ids:
            if tid < len(trends_to_evaluate):
                trend = trends_to_evaluate[tid]
                trend_scores = scores.get(str(tid), {})
                
                # Apply freshness decay
                decay = calculate_freshness_decay(trend.get("published_at"))
                
                base_score = (
                    trend_scores.get("novelty", 50) * 0.3 +
                    trend_scores.get("growth", 50) * 0.3 +
                    (100 - trend_scores.get("competition", 50)) * 0.2 +
                    trend_scores.get("fit", 50) * 0.2
                )
                
                final_score = base_score * decay
                trend["trend_score"] = final_score
                trend["confidence"] = base_score / 100.0
                
                top_opportunities.append(trend)
                
                # Store in ChromaDB
                try:
                    memory_db.client.get_or_create_collection("trend_memory").add(
                        documents=[f"{trend['title']} - {trend['content']}"],
                        metadatas=[{"source": trend["source"], "score": final_score, "confidence": trend["confidence"]}],
                        ids=[f"trend_{int(time.time())}_{tid}"]
                    )
                except Exception as e:
                    logger.warning(f"Could not store trend in ChromaDB: {e}")
                
        state["top_opportunities"] = top_opportunities
        
        # We can also set `synopsis_data` topic based on the #1 opportunity so the Creative Division can use it
        if top_opportunities:
            best_trend = top_opportunities[0]
            state["synopsis_data"] = {"topic": best_trend["title"]}
            
    except Exception as e:
        logger.error(f"Trend Judge failed to parse LLM response: {e}")
        # Fallback to top 5 by index
        state["top_opportunities"] = trends_to_evaluate[:5]
        if state["top_opportunities"]:
            state["synopsis_data"] = {"topic": state["top_opportunities"][0]["title"]}
            
    # Clean up raw trends to save memory
    state.pop("_raw_trends", None)
    return state

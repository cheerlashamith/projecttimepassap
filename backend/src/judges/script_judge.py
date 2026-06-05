import json
from src.state_schema import VideoState
from src.core.llm_provider import llm_client
from src.core.observability import logger
from src.memory.vector_store import memory_db

def script_judge_node(state: VideoState) -> VideoState:
    """Evaluates script variants and selects the winner."""
    logger.info("Script Judge evaluating candidates...", extra={"division": "Creative", "agent": "ScriptJudge"})
    
    candidates = state.get("candidate_scripts", [])
    if not candidates:
        logger.warning("No scripts to judge.")
        return state
        
    topic = (state.get("synopsis_data") or {}).get("topic", state.get("mode"))
    
    # Format candidates for the prompt
    candidates_text = "\n".join([f"ID: {c['id']}\nScript:\n{c['content'][:1000]}...\n" for c in candidates])
    
    prompt = (
        f"You are an expert YouTube Script Consultant. You are evaluating scripts for a video about: '{topic}'.\n\n"
        f"Here are the candidates (truncated):\n{candidates_text}\n"
        f"Evaluate them based on pacing, retention potential, and narrative arc. "
        f"Output ONLY a JSON object with this exact structure:\n"
        f"{{\n"
        f"  \"winning_id\": \"id_of_best_script\",\n"
        f"  \"scores\": {{\n"
        f"    \"id_1\": 85,\n"
        f"    \"id_2\": 92\n"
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
        
        winning_id = result.get("winning_id")
        scores = result.get("scores", {})
        
        selected = None
        
        # Apply scores and find winner
        for c in candidates:
            cid = c["id"]
            raw_score = scores.get(cid, 50)
            score_data = {"virality_score": raw_score / 100.0, "retention_score": raw_score / 100.0, "ctr_score": 0.0, "composite_score": raw_score / 100.0}
            c["score"] = score_data
            
            metadata = {
                "source": "autonomous", 
                "score": raw_score,
                "virality": score_data.get("virality_score"),
                "retention": score_data.get("retention_score"),
                "ctr": score_data.get("ctr_score")
            }
            # Remove any None values from metadata
            metadata = {k: v for k, v in metadata.items() if v is not None}
            
            # Store in ChromaDB
            memory_db.client.get_or_create_collection("performance_memory").add(
                documents=[str(c["content"][:200])],
                metadatas=[metadata],
                ids=[f"perf_{c['id']}"]
            )
            
            if cid == winning_id:
                selected = c
                
        if not selected:
            selected = candidates[0]
            
        state["selected_script"] = selected
        logger.info(f"Script Judge selected winner: {selected['id']} with score {scores.get(selected['id'])}")
        
    except Exception as e:
        logger.error(f"Script Judge failed to parse LLM response: {e}")
        state["selected_script"] = candidates[0]
        
    return state

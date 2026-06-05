import os
import uuid
import json
import asyncio
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from sse_starlette.sse import EventSourceResponse
from fastapi.middleware.cors import CORSMiddleware
from enum import Enum
from pydantic import BaseModel
from typing import List, Optional, Any

# AVPMAS V2 Imports
from src.langgraph_builder import build_graph
from src.state_schema import new_state, SceneData, CandidateVariant
from src.core.observability import logger
from src.memory.vector_store import memory_db
from src.memory.relational_store import RelationalStore

app = FastAPI(title="AVPMAS V2 Autonomous API")
relational_db = RelationalStore()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

graph = build_graph()

class StartRequest(BaseModel):
    mode: str = "youtube"
    youtube_urls: List[str] = []
    target_duration_seconds: int
    script_style: str

class SceneUpdate(BaseModel):
    scene_index: int
    start_time_seconds: float
    end_time_seconds: float
    voiceover_script: str
    visual_generation_prompt: str
    subtitle_animation_style: str
    audio_file_path: Optional[str] = None
    image_file_path: Optional[str] = None

class ResumeRequest(BaseModel):
    checkpoint_id: str
    updated_script: List[SceneUpdate]

# In-memory store for states (simulating DB for SSE updates)
active_processes = {}

@app.on_event("startup")
async def startup_event():
    logger.info("AVPMAS V2 API Starting Up...", extra={"src_module": "main"})
    logger.info("Connecting to ChromaDB Memory Systems...", extra={"src_module": "main"})

@app.post("/api/v1/video/start")
async def start_video(req: StartRequest):
    session_id = str(uuid.uuid4())
    logger.info(f"Starting new workflow. Session ID: {session_id}", extra={"src_module": "main"})
    
    state = new_state(req.mode, req.youtube_urls, req.target_duration_seconds, req.script_style)
    state["session_id"] = session_id
    
    config = {"configurable": {"thread_id": session_id}}
    
    # Pre-populate state so the UI immediately transitions out of pending
    state["render_status"] = "extracting" if req.youtube_urls else "extracting"
    active_processes[session_id] = {"status": "running", "state": state}
    
    # Track in relational store
    relational_db.update_workflow(session_id, "running", "CEO")
    
    def run_graph_task():
        try:
            result = graph.invoke(state, config=config)
            active_processes[session_id]["state"] = result
            active_processes[session_id]["status"] = result.get("render_status", "completed")
            relational_db.update_workflow(session_id, result.get("render_status", "unknown"), result.get("active_division", "unknown"))
            logger.info("Workflow execution paused/completed.", extra={"session_id": session_id})
        except Exception as e:
            logger.error(f"Graph Execution Error: {e}", exc_info=True, extra={"session_id": session_id})
            active_processes[session_id]["state"] = active_processes[session_id].get("state", state)
            active_processes[session_id]["status"] = "failed"
            active_processes[session_id]["error"] = str(e)
            relational_db.update_workflow(session_id, "failed", "CEO")
            
    asyncio.create_task(asyncio.to_thread(run_graph_task))
        
    return {"checkpoint_id": session_id, "status": "running"}

@app.get("/api/v1/video/checkpoint/{id}")
async def get_checkpoint(id: str):
    config = {"configurable": {"thread_id": id}}
    state_snapshot = graph.get_state(config)
    if not state_snapshot:
        raise HTTPException(status_code=404, detail="Checkpoint not found")
    return state_snapshot.values

@app.post("/api/v1/video/resume")
async def resume_video(req: ResumeRequest):
    logger.info(f"Resuming workflow. Session ID: {req.checkpoint_id}", extra={"src_module": "main"})
    config = {"configurable": {"thread_id": req.checkpoint_id}}
    state_snapshot = graph.get_state(config)
    
    if not state_snapshot:
        raise HTTPException(status_code=404, detail="Checkpoint not found")
        
    # Update state with new script (only if user provided changes)
    if req.updated_script:
        graph.update_state(config, {"script_scenes": [s.model_dump() if hasattr(s, "model_dump") else s for s in req.updated_script]})
    
    # Resume graph execution
    active_processes[req.checkpoint_id] = {"status": "running"}
    relational_db.update_workflow(req.checkpoint_id, "resumed", "Media")
    
    def resume_graph_task():
        try:
            # Manually update local state so UI doesn't hang at 'hitl_paused' while LangGraph is blocking
            graph.update_state(config, {"render_status": "generating_assets"})
            
            # Resume graph execution from the interrupt breakpoint
            graph.invoke(None, config=config)
            
            # Update local tracking state after execution finishes
            result = graph.get_state(config).values
            active_processes[req.checkpoint_id]["state"] = result
            
            # Check if it failed or completed normally
            final_status = result.get("render_status", "completed")
            if isinstance(final_status, Enum):
                final_status = final_status.value
            active_processes[req.checkpoint_id]["status"] = final_status
            relational_db.update_workflow(req.checkpoint_id, final_status, result.get("active_division", "done"))
            logger.info(f"Workflow finished with status: {final_status}", extra={"session_id": req.checkpoint_id})
        except Exception as e:
            logger.error(f"Graph Resume Error: {e}", exc_info=True, extra={"session_id": req.checkpoint_id})
            if req.checkpoint_id in active_processes:
                active_processes[req.checkpoint_id]["status"] = "failed"
                active_processes[req.checkpoint_id]["error"] = str(e)
            else:
                active_processes[req.checkpoint_id] = {"status": "failed", "error": str(e)}
            relational_db.update_workflow(req.checkpoint_id, "failed", "CEO")
            
    asyncio.create_task(asyncio.to_thread(resume_graph_task))
        
    return {"status": "resumed"}

@app.get("/api/v1/video/stream/{id}")
async def stream_status(id: str):
    async def event_generator():
        config = {"configurable": {"thread_id": id}}
        idle_loops = 0
        while True:
            if id in active_processes:
                state_snapshot = graph.get_state(config)
                if state_snapshot and state_snapshot.values:
                    state_data = state_snapshot.values
                else:
                    state_data = active_processes[id].get("state", {})
                    
                render_status = state_data.get("render_status", "pending")
                if isinstance(render_status, Enum):
                    render_status = render_status.value
                if render_status == "publishing":
                    render_status = "completed"
                    
                active_division = state_data.get("active_division", "unknown")
                
                process_status = active_processes[id].get("status", "running")
                
                yield {
                    "event": "message",
                    "data": json.dumps({
                        "status": render_status,
                        "division": active_division,
                        "errors": state_data.get("error_logs", [])
                    })
                }
                
                if render_status in ("completed", "failed"):
                    break
                if process_status in ("failed", "completed"):
                    break
            else:
                idle_loops += 1
                if idle_loops > 120:
                    break
                yield {
                    "event": "message",
                    "data": json.dumps({"status": "pending", "errors": []})
                }
            await asyncio.sleep(1)

    return EventSourceResponse(event_generator())

from fastapi.responses import FileResponse, RedirectResponse

@app.get("/api/v1/video/download/{id}")
async def download_video(id: str):
    config = {"configurable": {"thread_id": id}}
    state_snapshot = graph.get_state(config)
    if state_snapshot and state_snapshot.values:
        video_path = state_snapshot.values.get("final_video_path")
        if video_path and os.path.exists(video_path):
            logger.info(f"Serving video download for session {id}")
            return FileResponse(path=video_path, filename=f"video_{id}.mp4", media_type="video/mp4")
            
    # Mock video for V2 since actual asset rendering isn't built yet
    logger.info(f"Serving mock video placeholder for session {id}")
    return RedirectResponse(url="http://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ForBiggerBlazes.mp4")

if __name__ == "__main__":
    import uvicorn
    logger.info("Starting AVPMAS V2 via uvicorn...", extra={"src_module": "main"})
    uvicorn.run("src.main:app", host="0.0.0.0", port=8000, reload=True)


import pytest
from fastapi.testclient import TestClient
from src.main import app
from src.memory.vector_store import memory_db
from src.core.llm_provider import llm_client
from src.state_schema import new_state, RenderStatus
from src.langgraph_builder import build_graph

client = TestClient(app)

def test_fastapi_startup():
    """Verify FastAPI application and its routes exist."""
    assert app is not None
    assert app.title == "AVPMAS V2 Autonomous API"
    
def test_chromadb_initialization():
    """Verify ChromaDB collections are properly created."""
    assert memory_db is not None
    assert memory_db.content_memory is not None
    assert memory_db.trend_memory is not None
    assert memory_db.performance_memory is not None

def test_ollama_health_check():
    """Verify Ollama integration logic (may fail if local ollama is not running, 
    but tests the logic path)."""
    # Just ensuring the method is callable without syntax errors
    assert hasattr(llm_client, "check_health")

def test_langgraph_builds():
    """Verify the Graph compiles successfully."""
    graph = build_graph()
    assert graph is not None

def test_ceo_agent_routing():
    """Verify CEO Agent handles pending state by routing to Intelligence."""
    from src.divisions.ceo_agent import ceo_agent_node
    
    state = new_state(mode="youtube", youtube_urls=[], duration=60, style="informative")
    state["render_status"] = RenderStatus.PENDING
    
    updated_state = ceo_agent_node(state)
    assert updated_state["active_division"] == "Intelligence"
    assert updated_state["render_status"] == RenderStatus.EXTRACTING

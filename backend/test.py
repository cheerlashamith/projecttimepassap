from src.main import graph, new_state
state = new_state("autonomous", [], 60, "comedic")
state["session_id"] = "test"
print(graph.invoke(state, config={"configurable": {"thread_id": "test"}}))

import os
from typing import List, Dict, Any, Optional
import chromadb
from chromadb.config import Settings

# Disable ChromaDB telemetry
os.environ["ANONYMIZED_TELEMETRY"] = "False"

class MemorySystem:
    """
    AVPMAS V2 ChromaDB Memory System.
    Handles storing and querying for trends, content, performance, and failures.
    """
    def __init__(self, persist_directory: str = "./memory_db"):
        self.client = chromadb.PersistentClient(path=persist_directory, settings=Settings(allow_reset=True))
        
        # Initialize memory layers
        self.content_memory = self.client.get_or_create_collection(name="content_memory")
        self.trend_memory = self.client.get_or_create_collection(name="trend_memory")
        self.performance_memory = self.client.get_or_create_collection(name="performance_memory")
        self.failure_memory = self.client.get_or_create_collection(name="failure_memory")
        self.prompt_memory = self.client.get_or_create_collection(name="prompt_memory")
        # Research Mode: stores pattern abstractions (never raw transcript content)
        self.research_memory = self.client.get_or_create_collection(name="research_memory")
        self.quality_benchmarks = self.client.get_or_create_collection(name="quality_benchmarks")

    def store_performance(self, video_id: str, prompt_used: str, score: float, metrics: Dict[str, Any]):
        """Stores published video performance to feedback into future generations."""
        self.performance_memory.add(
            documents=[prompt_used],
            metadatas=[{"video_id": video_id, "score": score, **metrics}],
            ids=[f"perf_{video_id}"]
        )

    def query_best_hooks(self, topic: str, n_results: int = 3) -> List[str]:
        """Retrieves top performing hooks related to a topic."""
        results = self.content_memory.query(
            query_texts=[topic],
            n_results=n_results
        )
        return results.get("documents", [[]])[0] if results else []

    def query_research_patterns(
        self,
        topic: str,
        pattern_type: Optional[str] = None,
        n_results: int = 5,
        min_score: float = 0.0
    ) -> List[Dict]:
        """
        Retrieves research pattern abstractions by topic similarity.
        Optionally filters by pattern_type (hook, storytelling, trigger, etc.).
        Returns results sorted by composite_score descending.
        """
        try:
            where_filter = {"pattern_type": pattern_type} if pattern_type else None
            kwargs = {
                "query_texts": [topic],
                "n_results": n_results,
            }
            if where_filter:
                kwargs["where"] = where_filter

            results = self.research_memory.query(**kwargs)
            if not results or not results.get("documents") or not results["documents"][0]:
                return []

            docs = results["documents"][0]
            metas = results.get("metadatas", [[]])[0]
            combined = [
                {"pattern": doc, **meta}
                for doc, meta in zip(docs, metas)
                if meta.get("composite_score", 0) >= min_score
            ]
            return sorted(combined, key=lambda x: x.get("composite_score", 0), reverse=True)
        except Exception:
            return []


# Global memory instance
memory_db = MemorySystem()

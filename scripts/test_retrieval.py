"""
Step 2 verification script: tests FAISS/numpy + BM25 indexing and parallel
multi-source retrieval across Scenarios A, B, and C.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from backend.ingestion import KnowledgeRepository
from backend.models import ExtractedSignals
from backend.retriever import MultiSourceRetriever


def main() -> None:
    t0 = time.perf_counter()
    repo = KnowledgeRepository()
    retriever = MultiSourceRetriever(repo)
    print(f"Indexed {len(repo.id_lookup)} records with backend={retriever.embedder.name} in {(time.perf_counter() - t0)*1000:.1f}ms")

    tests = [
        (
            "Scenario A (Vocabulary Gap: reports freeze on download)",
            "Since yesterday's update on v4.1, my reports just freeze when I click download.",
            ExtractedSignals(
                component="Reporting",
                product_version="v4.1",
                symptoms=["reports freeze on download", "export hangs"],
                normalized_technical_query="Reporting CSV export hangs or blocks during download serialization thread-pool",
            ),
        ),
        (
            "Scenario B (Concurrent Incident: v4.2 batch sync stalls at 80%)",
            "After upgrading gateway nodes to v4.2 last night, nightly batch syncs stall at 80% with ERR_SYNC_TIMEOUT_804.",
            ExtractedSignals(
                component="Batch Sync",
                product_version="v4.2",
                symptoms=["nightly batch sync stalls at 80%", "timeout warning"],
                error_signatures=["ERR_SYNC_TIMEOUT_804"],
                normalized_technical_query="v4.2 gateway batch sync worker stalls at 80% with ERR_SYNC_TIMEOUT_804 connection pool exhaustion",
            ),
        ),
        (
            "Scenario C1 (Version Drift: v4.3 ERR_JWT_CLOCK_SKEW_401)",
            "Running Gateway v4.3. Auth token validation throws ERR_JWT_CLOCK_SKEW_401.",
            ExtractedSignals(
                component="Auth",
                product_version="v4.3",
                symptoms=["auth token validation fails after restart"],
                error_signatures=["ERR_JWT_CLOCK_SKEW_401"],
                normalized_technical_query="JWT token validation ERR_JWT_CLOCK_SKEW_401 after edge node restart",
            ),
        ),
    ]

    for label, raw, sig in tests:
        print(f"\n=== {label} ===")
        q0 = time.perf_counter()
        results, scanned = retriever.retrieve_all_sync(raw, sig)
        dt = (time.perf_counter() - q0) * 1000
        print(f"Candidates scanned: {scanned} in {dt:.1f}ms")
        for source, cands in results.items():
            top_ids = [f"{c.doc.id}(sem={c.semantic_score:.2f},lex={c.lexical_score:.2f})" for c in cands[:3]]
            print(f"  {source}: {', '.join(top_ids)}")


if __name__ == "__main__":
    main()

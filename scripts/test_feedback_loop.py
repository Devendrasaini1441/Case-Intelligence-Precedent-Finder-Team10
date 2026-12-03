"""
Step 8 verification script: tests the TSR feedback persistence and transparent
validity score boost loop using a temporary feedback file (keeps repo data clean).
"""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from backend.feedback_store import FeedbackStore
from backend.models import FeedbackRequest, TicketMetadata
from backend.orchestrator import TriageOrchestrator


def main() -> None:
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp_fb = Path(tmpdir) / "feedback.json"
        orch = TriageOrchestrator()
        orch.feedback_store = FeedbackStore(path=tmp_fb)
        orch.ranker.feedback_store = orch.feedback_store

        ticket = "Nightly incremental S3 checkpointing on v4.1 deadlocks with ERR_CHKPT_LOCK_502."
        meta = TicketMetadata(case_id="CASE-9125", version="v4.1", component="Batch Sync")

        before = orch.run_triage_sync(ticket, meta)
        pb_before = next(p for p in before.results.playbooks if p.id == "PB-122")
        print(f"Before feedback -> PB-122 final_score={pb_before.score_breakdown.final_score:.4f}, boost={pb_before.score_breakdown.feedback_boost:.4f}")

        # Record 2 confirmed_fix votes from TSRs
        orch.feedback_store.record(FeedbackRequest(ticket_id="CASE-9125", item_id="PB-122", action="confirmed_fix", component="Batch Sync"))
        orch.feedback_store.record(FeedbackRequest(ticket_id="CASE-9126", item_id="PB-122", action="confirmed_fix", component="Batch Sync"))

        after = orch.run_triage_sync(ticket, meta)
        pb_after = next(p for p in after.results.playbooks if p.id == "PB-122")
        print(f"After 2x confirmed_fix -> PB-122 final_score={pb_after.score_breakdown.final_score:.4f}, boost={pb_after.score_breakdown.feedback_boost:.4f}")
        assert pb_after.score_breakdown.feedback_boost > pb_before.score_breakdown.feedback_boost
        assert pb_after.score_breakdown.final_score > pb_before.score_breakdown.final_score
        print("Feedback boost loop verified PASS.")


if __name__ == "__main__":
    main()

"""
FastAPI application exposing the Case & Precedent Finder Assistant API
and optionally serving the compiled frontend SPA from frontend/dist.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.enrichment import append_audit_event
from backend.models import (
    DraftReplyRequest,
    ExtractSignalsRequest,
    FeedbackRequest,
    SourceType,
    TicketMetadata,
    TriageRequest,
    TriageResponse,
)
from backend.orchestrator import TriageOrchestrator

ROOT_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"

SOURCE_ALIASES: dict[str, SourceType] = {
    "resolved_cases": "resolved_cases",
    "resolved_case": "resolved_cases",
    "open_cases": "open_cases",
    "open_case": "open_cases",
    "bugs": "bugs",
    "bug": "bugs",
    "playbooks": "playbooks",
    "playbook": "playbooks",
}

app = FastAPI(
    title="Case & Precedent Finder Assistant API",
    version="1.0.0",
    description="AI-assisted TSR triage companion for multi-source precedent retrieval and grounded synthesis.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize singleton orchestrator on startup
orchestrator = TriageOrchestrator()


@app.get("/api/health")
def health() -> dict[str, Any]:
    counts = {
        src: len(docs)
        for src, docs in orchestrator.repository.docs_by_source.items()
    }
    return {
        "status": "ok",
        "llm_mode": orchestrator.llm_client.active_mode,
        "embedding_backend": orchestrator.retriever.embedder.name,
        "record_counts": counts,
    }


@app.get("/api/demo-tickets")
def get_demo_tickets() -> dict[str, Any]:
    return {"tickets": orchestrator.repository.load_demo_tickets()}


@app.post("/api/extract-signals")
def extract_signals(req: ExtractSignalsRequest) -> dict[str, Any]:
    signals, mode_used = orchestrator.signal_extractor.extract(req.ticket, req.metadata)
    return {"signals": signals, "llm_mode": mode_used}


@app.post("/api/enrich")
def enrich_context(meta: TicketMetadata) -> dict[str, Any]:
    return orchestrator.enrichment_service.enrich({
        "customer_code": meta.customer_code,
        "customer_id": meta.customer_id,
        "region": meta.region,
        "source_version": meta.source_version or meta.version,
        "source_url": meta.source_url,
        "project_id": meta.project_id,
    })


@app.post("/api/triage", response_model=TriageResponse)
async def triage(req: TriageRequest) -> TriageResponse:
    return await orchestrator.run_triage(
        ticket=req.ticket,
        metadata=req.metadata,
        signals_override=req.signals_override,
        region_filter=req.region_filter,
        same_region_only=req.same_region_only,
    )


@app.post("/api/feedback")
def submit_feedback(req: FeedbackRequest) -> dict[str, Any]:
    event = orchestrator.feedback_store.record(req)
    append_audit_event({
        "type": "tsr_feedback",
        "ticket_id": req.ticket_id,
        "item_id": req.item_id,
        "action": req.action,
    })
    if req.action == "confirmed_fix" and req.query_text:
        orchestrator.query_expander.learned_store.record_association(
            req.query_text, req.item_id, req.component
        )
    new_boost = orchestrator.feedback_store.get_validity_boost(
        req.item_id, req.component
    )
    return {
        "status": "recorded",
        "event": event,
        "new_validity_boost": new_boost,
    }


@app.get("/api/feedback")
def list_feedback() -> dict[str, Any]:
    return {"events": orchestrator.feedback_store.list_events()}


@app.get("/api/records/{record_type}/{record_id}")
def get_record(record_type: str, record_id: str) -> dict[str, Any]:
    normalized_type = SOURCE_ALIASES.get(record_type.lower())
    if not normalized_type:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported record type '{record_type}'. Expected one of {sorted(set(SOURCE_ALIASES.values()))}.",
        )
    record = orchestrator.repository.get_record(normalized_type, record_id)
    if record is None:
        raise HTTPException(
            status_code=404,
            detail=f"Record {record_id} not found in {normalized_type}.",
        )
    return {"source_type": normalized_type, "record": record}


@app.post("/api/draft-reply")
def draft_reply(req: DraftReplyRequest) -> dict[str, Any]:
    return orchestrator.synthesizer.draft_customer_reply(req.signals, req.precedents)


if FRONTEND_DIST.exists():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIST), html=True), name="spa")

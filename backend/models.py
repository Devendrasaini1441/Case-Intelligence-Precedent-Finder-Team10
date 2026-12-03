"""
Pydantic domain models for tickets, extracted signals, retrieved precedents,
ranking score breakdowns, guardrails, citations, and feedback events.
"""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field

SourceType = Literal["open_cases", "bugs", "playbooks", "resolved_cases"]
FeedbackAction = Literal["helpful", "confirmed_fix", "duplicate", "gap"]


class TicketMetadata(BaseModel):
    case_id: str | None = None
    severity: str | None = None
    product: str | None = "NexusCore Platform"
    version: str | None = None
    component: str | None = None
    region: str | None = None
    sub_region: str | None = None
    customer_id: str | None = None
    customer_code: str | None = None
    project_id: str | None = None
    source_url: str | None = None
    source_version: str | None = None
    created_at: str | None = None


class ExtractedSignals(BaseModel):
    component: str = "Unknown"
    product_version: str = ""
    region: str = ""
    sub_region: str = ""
    symptoms: list[str] = Field(default_factory=list)
    error_signatures: list[str] = Field(default_factory=list)
    environment: dict[str, str] = Field(default_factory=dict)
    recent_changes: list[str] = Field(default_factory=list)
    resource_state: str = "unknown"
    severity: str = "Sev-3"
    missing_info: list[str] = Field(default_factory=list)
    normalized_technical_query: str = ""
    issue_started_at_utc: str = ""
    issue_ended_at_utc: str | None = None
    timezone_assumed: bool = False
    timestamp_confidence: float = 0.5
    timestamp_raw_phrase: str = ""
    log_search_window_utc: dict[str, Any] = Field(default_factory=dict)
    issue_categories: list[dict[str, Any]] = Field(default_factory=list)
    primary_category: str = "OTHER"


class TriageRequest(BaseModel):
    ticket: str = Field(..., min_length=1, description="Raw customer problem statement")
    metadata: TicketMetadata = Field(default_factory=TicketMetadata)
    signals_override: ExtractedSignals | None = None
    region_filter: str | None = None
    same_region_only: bool = False


class ExtractSignalsRequest(BaseModel):
    ticket: str = Field(..., min_length=1)
    metadata: TicketMetadata = Field(default_factory=TicketMetadata)


class Citation(BaseModel):
    source_id: str
    source_type: SourceType
    field: str
    snippet: str


class ScoreBreakdown(BaseModel):
    semantic: float
    lexical: float
    version_alignment: float
    resolution_validity: float
    resolution_quality: float = 0.0
    region_alignment: float = 0.0
    recency: float
    component_boost: float = 0.0
    category_boost: float = 0.0
    log_signature_boost: float = 0.0
    feedback_boost: float = 0.0
    bridge_boost: float = 0.0
    learned_boost: float = 0.0
    version_penalty: float = 0.0
    final_score: float


class PrecedentCard(BaseModel):
    id: str
    source_type: SourceType
    title: str
    component: str
    region: str = "GLOBAL"
    sub_region: str | None = None
    region_match: Literal["same", "adjacent", "global", "different", "unknown"] = "unknown"
    status: str
    applicable_versions: list[str] = Field(default_factory=list)
    fixed_in_version: str | None = None
    version_compatibility: Literal["exact", "compatible", "mismatch", "unknown"]
    version_warning: str | None = None
    resolution_validity_label: str
    unverified_warning: str | None = None
    customer_rating: float | None = None
    rating_count: int = 0
    fix_reused_count: int = 0
    reopened: bool = False
    quality_badge: str | None = None
    confidence: float
    confidence_label: Literal["High", "Medium", "Low"]
    why_matched: str
    matched_terms: list[str] = Field(default_factory=list)
    key_differences_to_watch: list[str] = Field(default_factory=list)
    next_steps: list[str] = Field(default_factory=list)
    citations: list[Citation] = Field(default_factory=list)
    safety_flags: list[str] = Field(default_factory=list)
    grounding_verified: bool = True
    grounding_warnings: list[str] = Field(default_factory=list)
    score_breakdown: ScoreBreakdown
    metadata: dict[str, Any] = Field(default_factory=dict)


class AlertBanner(BaseModel):
    type: Literal["ACTIVE_INCIDENT", "EMERGING_CLUSTER", "REGIONAL_INCIDENT", "VERSION_MISMATCH", "NOVEL_ISSUE"]
    severity: Literal["critical", "warning", "info"]
    title: str
    message: str
    related_ids: list[str] = Field(default_factory=list)
    details: dict[str, Any] = Field(default_factory=dict)


class TriageResults(BaseModel):
    active_cases: list[PrecedentCard] = Field(default_factory=list)
    bugs: list[PrecedentCard] = Field(default_factory=list)
    playbooks: list[PrecedentCard] = Field(default_factory=list)
    resolved_cases: list[PrecedentCard] = Field(default_factory=list)


class TriageTimings(BaseModel):
    signal_extraction_ms: float
    retrieval_ms: float
    ranking_ms: float
    synthesis_ms: float
    total_ms: float


class TriageResponse(BaseModel):
    ticket_id: str | None = None
    signals: ExtractedSignals
    results: TriageResults
    alerts: list[AlertBanner] = Field(default_factory=list)
    overall_confidence: float
    overall_confidence_label: Literal["High", "Medium", "Low"]
    is_novel_issue: bool = False
    candidates_scanned: int
    sources_searched: int = 4
    est_triage_time_saved_minutes: int
    region_hotspots: dict[str, Any] = Field(default_factory=dict)
    query_expansion_debug: list[dict[str, Any]] = Field(default_factory=list)
    enrichment: dict[str, Any] = Field(default_factory=dict)
    log_correlation: dict[str, Any] = Field(default_factory=dict)
    triage_summary: dict[str, str] = Field(default_factory=dict)
    escalation_draft: dict[str, Any] | None = None
    info_gap_checklist: list[dict[str, str]] = Field(default_factory=list)
    timeline_utc: list[dict[str, str]] = Field(default_factory=list)
    cluster_groups: list[dict[str, Any]] = Field(default_factory=list)
    confidence_explanation: dict[str, Any] = Field(default_factory=dict)
    recurring_gap_alert: dict[str, Any] | None = None
    timings: TriageTimings
    llm_mode: str


class FeedbackRequest(BaseModel):
    ticket_id: str = "ADHOC"
    item_id: str
    action: FeedbackAction
    query_text: str = ""
    component: str = ""
    notes: str = ""


class DraftReplyRequest(BaseModel):
    ticket: str
    signals: ExtractedSignals
    precedents: list[PrecedentCard]

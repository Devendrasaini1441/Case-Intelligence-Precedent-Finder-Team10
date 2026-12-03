"""
Triage Orchestration Service coordinating Stages 1, 2, and 3 end-to-end.
"""

from __future__ import annotations

import time

from backend.config import get_ranking_config
from backend.enrichment import EnrichmentService, append_audit_event, mask_sensitive_fields
from backend.feedback_store import FeedbackStore
from backend.ingestion import KnowledgeRepository
from backend.llm_client import LLMClient
from backend.log_connector import LogCorrelationService
from backend.models import (
    ExtractedSignals,
    TicketMetadata,
    TriageResponse,
    TriageResults,
    TriageTimings,
)
from backend.productivity import (
    build_cluster_groups,
    build_confidence_factors,
    build_escalation_draft,
    build_info_gap_checklist,
    build_triage_summary,
    build_utc_timeline,
    track_unmatched_gap,
)
from backend.query_expander import QueryExpander
from backend.ranker import HybridRanker
from backend.retriever import MultiSourceRetriever
from backend.signal_extractor import SignalExtractor
from backend.synthesizer import GroundedSynthesizer
from backend.time_category import extract_issue_timestamps


class TriageOrchestrator:
    """Coordinates Signal Extraction -> Query Expansion -> Parallel Retrieval -> Ranking & Guardrails -> Synthesis."""

    def __init__(self) -> None:
        self.repository = KnowledgeRepository()
        self.llm_client = LLMClient()
        self.feedback_store = FeedbackStore()
        self.signal_extractor = SignalExtractor(self.llm_client)
        self.enrichment_service = EnrichmentService()
        self.log_service = LogCorrelationService()
        self.query_expander = QueryExpander(self.llm_client)
        self.retriever = MultiSourceRetriever(self.repository)
        self.ranker = HybridRanker(self.repository, self.feedback_store)
        self.synthesizer = GroundedSynthesizer(self.llm_client)

    def _build_response(
        self,
        ticket_id: str | None,
        signals: ExtractedSignals,
        ranked_by_source: dict,
        alerts: list,
        overall_confidence: float,
        is_novel_issue: bool,
        candidates_scanned: int,
        t_extract: float,
        t_retrieve: float,
        t_rank: float,
        mode_used: str,
        t_start: float,
        expansion_debug: list[dict] | None = None,
        enrichment_data: dict | None = None,
        log_correlation: dict | None = None,
        ticket_text: str = "",
        track_gaps: bool = False,
    ) -> TriageResponse:
        t3 = time.perf_counter()
        cards_by_source = self.synthesizer.synthesize_cards(ranked_by_source, signals)
        t_synth = (time.perf_counter() - t3) * 1000.0
        t_total = (time.perf_counter() - t_start) * 1000.0

        conf_label = "High" if overall_confidence >= 0.68 else ("Medium" if overall_confidence >= 0.45 else "Low")
        cfg = get_ranking_config()
        saved_mins = int(cfg.get("triage_time_saved_assumption_minutes", 18))

        triage_results = TriageResults(
            active_cases=cards_by_source["open_cases"],
            bugs=cards_by_source["bugs"],
            playbooks=cards_by_source["playbooks"],
            resolved_cases=cards_by_source["resolved_cases"],
        )
        log_corr = log_correlation or {}
        enr = enrichment_data or {}

        triage_summary = build_triage_summary(
            signals, triage_results, alerts, overall_confidence, is_novel_issue
        )
        esc_draft = build_escalation_draft(
            ticket_id, signals, triage_results, alerts, log_corr, enr
        )
        info_gaps = build_info_gap_checklist(signals, log_corr)
        timeline = build_utc_timeline(signals, triage_results, log_corr)
        clusters = build_cluster_groups(triage_results)
        conf_exp = build_confidence_factors(
            triage_results, log_corr, overall_confidence, is_novel_issue
        )
        recurring_gap = (
            track_unmatched_gap(is_novel_issue, signals, ticket_text)
            if track_gaps
            else None
        )

        # Enhancement 6.12: Audit trail of shown precedents
        append_audit_event({
            "type": "triage_completed",
            "ticket_id": ticket_id or "ADHOC",
            "category": signals.primary_category,
            "is_novel_issue": is_novel_issue,
            "overall_confidence": overall_confidence,
            "shown_ids": [
                c.id
                for c in (
                    *triage_results.active_cases[:2],
                    *triage_results.bugs[:2],
                    *triage_results.playbooks[:2],
                    *triage_results.resolved_cases[:2],
                )
            ],
        })

        return TriageResponse(
            ticket_id=ticket_id,
            signals=signals,
            results=triage_results,
            alerts=alerts,
            overall_confidence=overall_confidence,
            overall_confidence_label=conf_label,  # type: ignore[arg-type]
            is_novel_issue=is_novel_issue,
            candidates_scanned=candidates_scanned,
            sources_searched=4,
            est_triage_time_saved_minutes=saved_mins,
            region_hotspots=self.ranker.compute_region_hotspots(signals.region),
            query_expansion_debug=expansion_debug or [],
            enrichment=enr,
            log_correlation=log_corr,
            triage_summary=triage_summary,
            escalation_draft=esc_draft,
            info_gap_checklist=info_gaps,
            timeline_utc=timeline,
            cluster_groups=clusters,
            confidence_explanation=conf_exp,
            recurring_gap_alert=recurring_gap,
            timings=TriageTimings(
                signal_extraction_ms=round(t_extract, 2),
                retrieval_ms=round(t_retrieve, 2),
                ranking_ms=round(t_rank, 2),
                synthesis_ms=round(t_synth, 2),
                total_ms=round(t_total, 2),
            ),
            llm_mode=mode_used,
        )

    def _prepare_signals_with_enrichment(
        self,
        ticket: str,
        metadata: TicketMetadata,
        signals_override: ExtractedSignals | None,
    ) -> tuple[ExtractedSignals, str, dict, dict]:
        """
        Run Case Context Enrichment BEFORE retrieval so auto-filled region/version
        feed directly into ranking, while masking customer identifiers before LLM prompts.
        """
        provided_identity = {
            "customer_code": metadata.customer_code,
            "customer_id": metadata.customer_id,
            "region": metadata.region,
            "source_version": metadata.source_version or metadata.version,
            "source_url": metadata.source_url,
            "project_id": metadata.project_id,
        }
        enrichment_data = self.enrichment_service.enrich(provided_identity)
        resolved = enrichment_data["resolved_values"]

        enriched_meta = metadata.model_copy(
            update={
                "region": metadata.region or resolved.get("region") or None,
                "version": metadata.version or metadata.source_version or resolved.get("source_version") or None,
                "customer_id": metadata.customer_id or resolved.get("customer_id") or None,
                "customer_code": metadata.customer_code or resolved.get("customer_code") or None,
                "project_id": metadata.project_id or resolved.get("project_id") or None,
                "source_url": metadata.source_url or resolved.get("source_url") or None,
                "source_version": metadata.source_version or resolved.get("source_version") or None,
            }
        )

        # Privacy guard: mask customer_id/customer_code before LLM signal extraction
        masked_ticket = mask_sensitive_fields(ticket, resolved)

        if signals_override is not None:
            signals = signals_override
            mode_used = self.llm_client.active_mode
            if signals.issue_started_at_utc:
                ts_info = extract_issue_timestamps(
                    ticket,
                    ticket_created_at=metadata.created_at,
                    explicit_start_utc=signals.issue_started_at_utc,
                )
                signals.log_search_window_utc = ts_info["log_search_window_utc"]
        else:
            signals, mode_used = self.signal_extractor.extract(masked_ticket, enriched_meta)

        # Propagate auto-filled region/version if still empty
        if not signals.region and resolved.get("region"):
            signals.region = resolved["region"]
        if not signals.product_version and resolved.get("source_version"):
            signals.product_version = resolved["source_version"]

        # Append unresolved/conflicting enrichment prompts to missing_info
        for q in enrichment_data.get("missing_questions", []):
            if q not in signals.missing_info:
                signals.missing_info.append(q)

        # Enhancement 5C: Retrieve & correlate logs within UTC window
        log_correlation = self.log_service.correlate(
            primary_category=signals.primary_category,
            issue_started_at_utc=signals.issue_started_at_utc,
            log_search_window_utc=signals.log_search_window_utc,
            customer_id=None,  # mock logs keyed by region/component/timestamp
            project_id=None,
            region=signals.region or None,
        )

        # Feed extracted log signatures/messages back into query expansion
        exp = self.query_expander.expand(ticket, signals)
        if log_correlation.get("found"):
            log_sigs = log_correlation.get("extracted_error_signatures", [])
            log_msgs = " ".join(s.get("sample_message", "") for s in log_correlation.get("signatures", [])[:2])
            exp["expanded_query"] = f"{exp['expanded_query']} {' '.join(log_sigs)} {log_msgs}".strip()

        return signals, mode_used, exp, enrichment_data, log_correlation

    async def run_triage(
        self,
        ticket: str,
        metadata: TicketMetadata,
        signals_override: ExtractedSignals | None = None,
        region_filter: str | None = None,
        same_region_only: bool = False,
    ) -> TriageResponse:
        """Async 3-stage pipeline used by FastAPI endpoints."""
        t_start = time.perf_counter()

        t0 = time.perf_counter()
        signals, mode_used, exp, enrichment_data, log_correlation = self._prepare_signals_with_enrichment(
            ticket, metadata, signals_override
        )
        t_extract = (time.perf_counter() - t0) * 1000.0

        t1 = time.perf_counter()
        retrieved, scanned = await self.retriever.retrieve_all(
            ticket, signals, expanded_terms=exp["expanded_query"]
        )
        t_retrieve = (time.perf_counter() - t1) * 1000.0

        t2 = time.perf_counter()
        ranked, alerts, overall_conf, is_novel, bridge_notes = self.ranker.rank_and_guard(
            retrieved,
            signals,
            region_filter=region_filter,
            same_region_only=same_region_only,
            learned_boosts=exp["learned_boosts"],
            log_correlation=log_correlation,
        )
        t_rank = (time.perf_counter() - t2) * 1000.0

        debug_trace = [
            *exp["layers_trace"],
            {
                "layer": "3. Index Symptom Enrichment",
                "enabled": True,
                "contributed": ["customer_symptom_phrases[] indexed on bugs & playbooks"],
            },
            {
                "layer": "4. Case -> Bug/Playbook Bridge",
                "enabled": True,
                "contributed": bridge_notes[:6],
            },
            {
                "layer": "7. Embedding Backend",
                "enabled": True,
                "contributed": [self.retriever.embedder.name],
            },
        ]

        return self._build_response(
            ticket_id=metadata.case_id,
            signals=signals,
            ranked_by_source=ranked,
            alerts=alerts,
            overall_confidence=overall_conf,
            is_novel_issue=is_novel,
            candidates_scanned=scanned,
            t_extract=t_extract,
            t_retrieve=t_retrieve,
            t_rank=t_rank,
            mode_used=mode_used,
            t_start=t_start,
            expansion_debug=debug_trace,
            enrichment_data=enrichment_data,
            log_correlation=log_correlation,
            ticket_text=ticket,
            track_gaps=True,
        )

    def run_triage_sync(
        self,
        ticket: str,
        metadata: TicketMetadata,
        signals_override: ExtractedSignals | None = None,
        region_filter: str | None = None,
        same_region_only: bool = False,
    ) -> TriageResponse:
        """Synchronous 3-stage pipeline used by CLI/evaluation runner."""
        t_start = time.perf_counter()

        t0 = time.perf_counter()
        signals, mode_used, exp, enrichment_data, log_correlation = self._prepare_signals_with_enrichment(
            ticket, metadata, signals_override
        )
        t_extract = (time.perf_counter() - t0) * 1000.0

        t1 = time.perf_counter()
        retrieved, scanned = self.retriever.retrieve_all_sync(
            ticket, signals, expanded_terms=exp["expanded_query"]
        )
        t_retrieve = (time.perf_counter() - t1) * 1000.0

        t2 = time.perf_counter()
        ranked, alerts, overall_conf, is_novel, bridge_notes = self.ranker.rank_and_guard(
            retrieved,
            signals,
            region_filter=region_filter,
            same_region_only=same_region_only,
            learned_boosts=exp["learned_boosts"],
            log_correlation=log_correlation,
        )
        t_rank = (time.perf_counter() - t2) * 1000.0

        debug_trace = [
            *exp["layers_trace"],
            {
                "layer": "3. Index Symptom Enrichment",
                "enabled": True,
                "contributed": ["customer_symptom_phrases[] indexed on bugs & playbooks"],
            },
            {
                "layer": "4. Case -> Bug/Playbook Bridge",
                "enabled": True,
                "contributed": bridge_notes[:6],
            },
            {
                "layer": "7. Embedding Backend",
                "enabled": True,
                "contributed": [self.retriever.embedder.name],
            },
        ]

        return self._build_response(
            ticket_id=metadata.case_id,
            signals=signals,
            ranked_by_source=ranked,
            alerts=alerts,
            overall_confidence=overall_conf,
            is_novel_issue=is_novel,
            candidates_scanned=scanned,
            t_extract=t_extract,
            t_retrieve=t_retrieve,
            t_rank=t_rank,
            mode_used=mode_used,
            t_start=t_start,
            expansion_debug=debug_trace,
            enrichment_data=enrichment_data,
            log_correlation=log_correlation,
            ticket_text=ticket,
            track_gaps=True,
        )

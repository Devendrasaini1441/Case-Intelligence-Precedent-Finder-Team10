"""
Stage 3a: Hybrid Relevance Ranking, Version Compatibility Analysis, and Guardrail Logic.

Combines:
  - semantic similarity
  - lexical / exact error-signature overlap
  - version alignment & drift penalty
  - resolution validity (confirmed_fix / approved playbook >> unverified / closed_no_response)
  - recency (for active/open cases)
  - component match boost + TSR confirmed feedback boost

Explicitly enforces guardrails:
  1. Concurrent / Emerging Incident detection (ACTIVE_INCIDENT, EMERGING_CLUSTER)
  2. Version mismatch flagging with unsafe-workaround warnings
  3. Unverified / speculative / closed_no_response down-ranking & labelling
  4. Novel-issue low-confidence fallback (diagnostic playbooks only, zero root-cause claim)
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from backend.config import get_ranking_config
from backend.feedback_store import FeedbackStore
from backend.ingestion import KnowledgeRepository
from backend.models import (
    AlertBanner,
    ExtractedSignals,
    ScoreBreakdown,
    SourceType,
)
from backend.retriever import RetrievedCandidate

# Reference "now" anchored to dataset current time when evaluating synthetic timestamps
REFERENCE_NOW = datetime(2026, 12, 3, 11, 20, 0, tzinfo=timezone.utc)


def _parse_version(v: str) -> tuple[int, int] | None:
    if not v:
        return None
    cleaned = v.strip().lower().lstrip("v")
    parts = cleaned.split(".")
    try:
        major = int(parts[0])
        minor = int(parts[1]) if len(parts) > 1 else 0
        return major, minor
    except ValueError:
        return None


def assess_version_compatibility(
    ticket_version: str,
    candidate: RetrievedCandidate,
) -> tuple[str, float, str | None]:
    """
    Compare ticket_version against record's applicable/affected versions & fixed_in_version.
    Returns (compatibility_status, alignment_score, version_warning_or_none).
    """
    cfg = get_ranking_config()
    v_scores = cfg["version_scores"]
    raw = candidate.doc.raw
    doc_versions = candidate.doc.versions
    fixed_in = candidate.doc.fixed_in_version

    t_ver = _parse_version(ticket_version)
    if t_ver is None:
        return "unknown", float(v_scores["unknown"]), None

    parsed_doc_vers = [(v, _parse_version(v)) for v in doc_versions if _parse_version(v) is not None]
    f_ver = _parse_version(fixed_in) if fixed_in else None

    # 1. Fixed in an earlier or equal version -> customer is on a version where this bug is fixed / workaround obsolete
    if f_ver is not None and t_ver >= f_ver:
        ver_list = ", ".join(doc_versions) if doc_versions else "older versions"
        warning = (
            f"Version mismatch: ticket is on {ticket_version}, but {candidate.doc.id} affects "
            f"{ver_list} and was fixed in {fixed_in}. Older workarounds may be obsolete or unsafe on {ticket_version}."
        )
        return "mismatch", float(v_scores["mismatch"]), warning

    # 2. Exact version match
    if any(pv == t_ver for _, pv in parsed_doc_vers):
        return "exact", float(v_scores["exact"]), None

    # 3. Check major/minor drift when not an exact match
    if parsed_doc_vers:
        max_doc_ver = max(pv for _, pv in parsed_doc_vers if pv is not None)
        # Major version jump (e.g., v3.x record vs v4.x ticket) -> strong mismatch!
        if t_ver[0] > max_doc_ver[0]:
            ver_list = ", ".join(doc_versions)
            warning = (
                f"Version mismatch: {candidate.doc.id} applies to {ver_list} (major v{max_doc_ver[0]}.x), "
                f"whereas the customer is running {ticket_version}. Legacy flags/workarounds from v{max_doc_ver[0]}.x "
                f"are deprecated or unsafe on {ticket_version}."
            )
            return "mismatch", float(v_scores["mismatch"]), warning

        # Same major version, older minor (e.g. v4.1 record vs v4.3 ticket)
        if t_ver[0] == max_doc_ver[0] and t_ver[1] > max_doc_ver[1]:
            # Diagnostic playbooks or unfixed v4.x records remain compatible unless deprecated
            if candidate.doc.source_type == "playbooks" and raw.get("type") == "diagnostic":
                return "compatible", float(v_scores["compatible"]), None
            if candidate.doc.status in ("deprecated", "fixed"):
                ver_list = ", ".join(doc_versions)
                warning = (
                    f"Version drift: {candidate.doc.id} targets {ver_list}; verify compatibility on {ticket_version} before applying."
                )
                return "mismatch", float(v_scores["mismatch"]), warning
            return "compatible", float(v_scores["compatible"]), None

        # Same major, newer record version vs older ticket
        if t_ver[0] == max_doc_ver[0]:
            return "compatible", float(v_scores["compatible"]), None

    return "unknown", float(v_scores["unknown"]), None


def assess_resolution_validity(candidate: RetrievedCandidate) -> tuple[float, str, str | None]:
    """
    Determine resolution validity score [0, 1], human label, and optional unverified warning.
    """
    cfg = get_ranking_config()["resolution_validity_scores"]
    src = candidate.doc.source_type
    raw = candidate.doc.raw

    if src == "playbooks":
        if raw.get("status") == "deprecated":
            return float(cfg["wont_fix_bug"]), "Deprecated Playbook", "Deprecated for newer versions — check version compatibility."
        if raw.get("approved"):
            label = "Approved Diagnostic" if raw.get("type") == "diagnostic" else "Approved Playbook"
            return float(cfg["approved_playbook"]), label, None
        return (
            float(cfg["unverified_playbook"]),
            "Unverified Draft",
            "Unverified, do not recommend to customer without staging validation.",
        )

    if src == "resolved_cases":
        rs = raw.get("resolution_status", "speculative")
        if rs == "confirmed_fix":
            return float(cfg["confirmed_fix"]), "Confirmed Fix", None
        if rs == "unverified_workaround":
            return (
                float(cfg["unverified_workaround"]),
                "Unverified Workaround",
                "Unverified, do not recommend to customer without validation.",
            )
        if rs == "closed_no_response":
            return (
                float(cfg["closed_no_response"]),
                "Closed - No Response",
                "Unverified, do not recommend to customer (closed without customer confirmation).",
            )
        return (
            float(cfg["speculative"]),
            "Speculative",
            "Unverified, do not recommend to customer (speculative hypothesis only).",
        )

    if src == "bugs":
        st = raw.get("status", "open")
        mapping = {
            "fixed": (float(cfg["fixed_bug"]), "Fixed in Newer Release", None),
            "fix_in_progress": (float(cfg["fix_in_progress_bug"]), "Fix in Progress", None),
            "open": (float(cfg["open_bug"]), "Open Bug", None),
            "wont_fix": (float(cfg["wont_fix_bug"]), "Won't Fix", "Engineering marked Won't Fix; review workaround carefully."),
        }
        return mapping.get(st, (float(cfg["open_bug"]), st.title(), None))

    # open_cases
    st = raw.get("status", "open")
    label = "Investigating" if st == "investigating" else "Open Case"
    return float(cfg["active_case"]), label, None


def compute_recency_score(candidate: RetrievedCandidate) -> float:
    """Recency signal primarily distinguishing newly opened concurrent incidents."""
    if candidate.doc.source_type != "open_cases":
        return 0.5
    ts_str = candidate.doc.raw.get("opened_at") or candidate.doc.raw.get("created_at")
    if not ts_str:
        return 0.5
    try:
        dt = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
        hours_old = max(0.0, (REFERENCE_NOW - dt).total_seconds() / 3600.0)
        return round(math.exp(-hours_old / 36.0), 4)
    except Exception:
        return 0.5


def assess_region_alignment(
    ticket_region: str,
    doc_region: str,
    cfg: dict[str, Any],
) -> tuple[str, float]:
    """
    Evaluate region proximity as a ranking signal (never a silent hard filter):
    same > global > adjacent > unknown > different.
    """
    r_scores = cfg.get("region_scores", {})
    t_reg = (ticket_region or "").strip().upper()
    d_reg = (doc_region or "GLOBAL").strip().upper()

    if d_reg == "GLOBAL":
        return "global", float(r_scores.get("global", 0.65))
    if not t_reg:
        return "unknown", float(r_scores.get("unknown", 0.40))
    if t_reg == d_reg:
        return "same", float(r_scores.get("same", 1.0))
    adj = cfg.get("adjacent_regions", {}).get(t_reg, [])
    if d_reg in adj:
        return "adjacent", float(r_scores.get("adjacent", 0.45))
    return "different", float(r_scores.get("different", 0.0))


@dataclass
class RankedCandidate:
    """Scored candidate with full explainability & guardrail flags ready for synthesis."""

    candidate: RetrievedCandidate
    version_compatibility: str
    version_warning: str | None
    region_match: str
    resolution_validity_label: str
    unverified_warning: str | None
    customer_rating: float | None
    rating_count: int
    fix_reused_count: int
    reopened: bool
    quality_badge: str | None
    bridge_sources: list[str]
    log_matched_note: str | None
    confidence: float
    confidence_label: str
    score_breakdown: ScoreBreakdown
    is_diagnostic_playbook: bool


def _confidence_label(score: float) -> str:
    if score >= 0.68:
        return "High"
    if score >= 0.45:
        return "Medium"
    return "Low"


class HybridRanker:
    """Stage 3a ranker applying hybrid weights, feedback boost, and guardrails."""

    def __init__(self, repository: KnowledgeRepository, feedback_store: FeedbackStore) -> None:
        self.repository = repository
        self.feedback_store = feedback_store
        self._linked_ratings_by_bug, self._linked_ratings_by_pb = self._aggregate_linked_ratings()

    def _aggregate_linked_ratings(
        self,
    ) -> tuple[dict[str, list[dict[str, Any]]], dict[str, list[dict[str, Any]]]]:
        by_bug: dict[str, list[dict[str, Any]]] = {}
        by_pb: dict[str, list[dict[str, Any]]] = {}
        for doc in self.repository.docs_by_source.get("resolved_cases", []):
            raw = doc.raw
            lb = raw.get("linked_bug")
            lp = raw.get("linked_playbook")
            if lb:
                by_bug.setdefault(lb, []).append(raw)
            if lp:
                by_pb.setdefault(lp, []).append(raw)
        return by_bug, by_pb

    def _assess_resolution_quality(
        self,
        cand: RetrievedCandidate,
        ver_compat: str,
        unver_warning: str | None,
        cfg: dict[str, Any],
    ) -> tuple[float, float | None, int, int, bool, str | None]:
        """
        Compute Bayesian-smoothed CSAT quality sub-score [0, 1].
        Hard rule: NEVER overrides version_mismatch or unverified status.
        """
        qcfg = cfg.get("quality_config", {})
        prior_mean = float(qcfg.get("prior_mean", 3.6))
        prior_k = float(qcfg.get("prior_weight_k", 4))
        proven_reused = int(qcfg.get("proven_min_reused", 5))
        proven_rating = float(qcfg.get("proven_min_rating", 4.3))
        low_thresh = float(qcfg.get("low_rating_threshold", 3.0))

        src = cand.doc.source_type
        raw = cand.doc.raw

        rating: float | None = None
        rating_count = 0
        reused = 0
        reopened = False

        if src == "resolved_cases":
            rating = raw.get("customer_rating")
            rating_count = int(raw.get("rating_count") or 0)
            reused = int(raw.get("fix_reused_count") or 0)
            reopened = bool(raw.get("reopened", False))
        elif src in ("bugs", "playbooks"):
            linked = (
                self._linked_ratings_by_bug.get(cand.doc.id, [])
                if src == "bugs"
                else self._linked_ratings_by_pb.get(cand.doc.id, [])
            )
            rated_rows = [r for r in linked if r.get("customer_rating") is not None]
            if rated_rows:
                total_n = sum(max(1, int(r.get("rating_count") or 1)) for r in rated_rows)
                weighted_sum = sum(
                    float(r["customer_rating"]) * max(1, int(r.get("rating_count") or 1))
                    for r in rated_rows
                )
                rating = round(weighted_sum / total_n, 2)
                rating_count = total_n
            reused = sum(int(r.get("fix_reused_count") or 0) for r in linked)
            reopened = any(bool(r.get("reopened", False)) and r.get("resolution_status") == "confirmed_fix" for r in linked)
        else:
            # open_cases have no CSAT resolution yet; neutral prior
            return 0.5, None, 0, 0, False, None

        eff_rating = float(rating) if rating is not None else prior_mean
        bayes = (eff_rating * rating_count + prior_mean * prior_k) / (rating_count + prior_k)
        norm_bayes = max(0.0, min(1.0, (bayes - 1.0) / 4.0))
        reuse_bonus = min(0.18, 0.012 * reused)
        no_reopen_bonus = 0.08 if (not reopened and rating is not None and eff_rating >= 4.0) else 0.0

        penalty = 0.0
        if reopened:
            penalty += float(qcfg.get("reopened_penalty", 0.22))
        if rating is not None and rating < low_thresh:
            penalty += float(qcfg.get("low_rating_penalty", 0.18))

        quality_score = max(0.0, min(1.0, norm_bayes + reuse_bonus + no_reopen_bonus - penalty))

        badge: str | None = None
        # Hard rule: rating never promotes version-mismatched or unverified records
        if ver_compat == "mismatch" or unver_warning is not None:
            quality_score = min(quality_score, 0.25)
            if rating is not None and (rating < low_thresh or reopened):
                badge = "Low customer satisfaction, verify before use"
        else:
            if rating is not None and (rating < low_thresh or reopened):
                badge = "Low customer satisfaction, verify before use"
            elif rating is not None and rating >= proven_rating and reused >= proven_reused and not reopened:
                badge = "Proven fix"

        return round(quality_score, 4), rating, rating_count, reused, reopened, badge

    def _score_candidate(
        self,
        cand: RetrievedCandidate,
        signals: ExtractedSignals,
        cfg: dict[str, Any],
        bridge_map: dict[str, tuple[float, list[str]]] | None = None,
        learned_boosts: dict[str, float] | None = None,
        log_correlation: dict[str, Any] | None = None,
    ) -> RankedCandidate:
        w = cfg["weights"]
        comp_boost = (
            float(cfg.get("component_match_boost", 0.08))
            if signals.component != "Unknown"
            and cand.doc.component.lower() == signals.component.lower()
            else 0.0
        )

        # Category boost (Enhancement 5B)
        cat_boost = 0.0
        p_cat = signals.primary_category
        if p_cat and p_cat != "OTHER":
            cat_comp_map = {
                "PARSING_ERROR": ("Reporting", "Batch Sync"),
                "PERMISSION_ERROR": ("Auth", "Gateway"),
                "UI_BROKEN": ("Reporting", "Gateway"),
                "AUTHENTICATION_ISSUE": ("Auth",),
                "PLAYBOOK_FAILURE": ("Reporting", "Batch Sync", "Gateway", "Auth"),
                "REMOTE_AGENT_NOT_WORKING": ("Gateway",),
            }
            if cand.doc.component in cat_comp_map.get(p_cat, ()):
                cat_boost = float(cfg.get("category_match_boost", 0.05))

        # Log signature boost (Enhancement 5C)
        log_boost = 0.0
        log_note: str | None = None
        if log_correlation and log_correlation.get("found"):
            doc_lex_low = cand.doc.lexical_text.lower()
            for sig_entry in log_correlation.get("signatures", []):
                sig_txt = str(sig_entry.get("signature", "")).lower()
                sig_parts = [p for p in sig_txt.split("_") if len(p) >= 4]
                if sig_txt and (
                    sig_txt in doc_lex_low
                    or (len(sig_parts) >= 2 and sum(1 for p in sig_parts if p in doc_lex_low) >= 2)
                ):
                    log_boost = float(cfg.get("log_signature_boost", 0.14))
                    ts_short = str(sig_entry.get("first_seen_utc", ""))[11:16]
                    log_note = f"matched via log signature {sig_entry['signature']} at {ts_short} UTC"
                    break

        ver_compat, ver_align, ver_warning = assess_version_compatibility(
            signals.product_version, cand
        )
        reg_match, reg_score = assess_region_alignment(
            signals.region, cand.doc.region, cfg
        )
        res_val, res_label, unver_warning = assess_resolution_validity(cand)
        res_quality, c_rating, r_count, reused_cnt, is_reopened, q_badge = self._assess_resolution_quality(
            cand, ver_compat, unver_warning, cfg
        )
        recency = compute_recency_score(cand)
        fb_boost = self.feedback_store.get_validity_boost(cand.doc.id, signals.component)
        bridge_val, bridge_srcs = (bridge_map or {}).get(cand.doc.id, (0.0, []))
        learned_val = (learned_boosts or {}).get(cand.doc.id, 0.0)

        ver_penalty = (
            float(cfg.get("version_mismatch_penalty", 0.35))
            if ver_compat == "mismatch"
            else 0.0
        )

        # Relevance floor: ensures pure metadata/validity cannot float an irrelevant record high
        base_relevance = 0.60 * cand.semantic_score + 0.40 * cand.lexical_score

        raw_score = (
            float(w["semantic"]) * cand.semantic_score
            + float(w["lexical"]) * cand.lexical_score
            + float(w["version_alignment"]) * ver_align
            + float(w["resolution_validity"]) * res_val
            + float(w.get("quality", 0.08)) * res_quality
            + float(w.get("region", 0.07)) * reg_score
            + float(w["recency"]) * recency
            + comp_boost
            + cat_boost
            + log_boost
            + fb_boost
            + bridge_val
            + learned_val
            - ver_penalty
        )

        # If ticket had explicit error signatures and NONE matched while text match isn't strong, damp raw_score
        if signals.error_signatures:
            doc_lex = cand.doc.lexical_text.lower()
            has_sig = any(sig.lower() in doc_lex for sig in signals.error_signatures)
            if not has_sig and (0.5 * cand.semantic_score + 0.5 * cand.lexical_score) < 0.65:
                raw_score *= 0.48

        # Cap low-relevance noise
        if base_relevance < 0.22:
            raw_score = min(raw_score, 0.34)

        final_score = round(max(0.0, min(1.0, raw_score)), 4)

        breakdown = ScoreBreakdown(
            semantic=round(cand.semantic_score, 4),
            lexical=round(cand.lexical_score, 4),
            version_alignment=round(ver_align, 4),
            resolution_validity=round(res_val, 4),
            resolution_quality=round(res_quality, 4),
            region_alignment=round(reg_score, 4),
            recency=round(recency, 4),
            component_boost=round(comp_boost, 4),
            category_boost=round(cat_boost, 4),
            log_signature_boost=round(log_boost, 4),
            feedback_boost=round(fb_boost, 4),
            bridge_boost=round(bridge_val, 4),
            learned_boost=round(learned_val, 4),
            version_penalty=round(ver_penalty, 4),
            final_score=final_score,
        )

        # Confidence reflects match strength before version penalty for warning visibility,
        # while final_score drives ranking order
        confidence = round(max(0.0, min(1.0, final_score)), 4)
        is_diag = (
            cand.doc.source_type == "playbooks"
            and cand.doc.raw.get("type") == "diagnostic"
        )

        return RankedCandidate(
            candidate=cand,
            version_compatibility=ver_compat,
            version_warning=ver_warning,
            region_match=reg_match,
            resolution_validity_label=res_label,
            unverified_warning=unver_warning,
            customer_rating=c_rating,
            rating_count=r_count,
            fix_reused_count=reused_cnt,
            reopened=is_reopened,
            quality_badge=q_badge,
            bridge_sources=bridge_srcs,
            log_matched_note=log_note,
            confidence=confidence,
            confidence_label=_confidence_label(confidence),
            score_breakdown=breakdown,
            is_diagnostic_playbook=is_diag,
        )

    def compute_region_hotspots(self, region: str) -> dict[str, Any]:
        """Compute 7-day component and bug hotspots for the target region."""
        target = (region or "").strip().upper()
        comp_counts: dict[str, int] = {}
        bug_counts: dict[str, int] = {}
        case_ids: list[str] = []

        for src in ("open_cases", "resolved_cases"):
            for doc in self.repository.docs_by_source.get(src, []):
                if target and doc.region.upper() != target:
                    continue
                ts_str = doc.raw.get("opened_at") or doc.raw.get("created_at")
                if ts_str:
                    try:
                        dt = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
                        hours_old = (REFERENCE_NOW - dt).total_seconds() / 3600.0
                        if hours_old > 168:  # > 7 days
                            continue
                    except Exception:
                        pass
                case_ids.append(doc.id)
                comp_counts[doc.component] = comp_counts.get(doc.component, 0) + 1
                lb = doc.raw.get("linked_bug")
                if lb:
                    bug_counts[lb] = bug_counts.get(lb, 0) + 1

        top_components = [
            {"component": k, "cases": v}
            for k, v in sorted(comp_counts.items(), key=lambda kv: -kv[1])[:4]
        ]
        top_bugs = [
            {"bug_id": k, "cases": v}
            for k, v in sorted(bug_counts.items(), key=lambda kv: -kv[1])[:4]
        ]
        return {
            "region": target or "ALL",
            "window_days": 7,
            "total_recent_cases": len(case_ids),
            "top_components": top_components,
            "top_bugs": top_bugs,
        }

    def _build_case_bridge(
        self,
        retrieved: dict[SourceType, list[RetrievedCandidate]],
        cfg: dict[str, Any],
    ) -> dict[str, tuple[float, list[str]]]:
        """
        Enhancement 2 Layer 4: Propagate similarity from strong resolved_cases to their
        linked bugs and playbooks so plain-language customer symptoms bridge to engineering IDs.
        """
        if not cfg.get("query_expansion_layers", {}).get("case_to_bug_bridge", True):
            return {}
        bridge: dict[str, tuple[float, list[str]]] = {}
        for cand in retrieved.get("resolved_cases", [])[:5]:
            raw = cand.doc.raw
            if raw.get("resolution_status") not in ("confirmed_fix", "unverified_workaround"):
                continue
            sim = 0.6 * cand.semantic_score + 0.4 * cand.lexical_score
            if sim < 0.35:
                continue
            prop = round(min(0.14, 0.18 * sim), 4)
            for target_key in ("linked_bug", "linked_playbook"):
                tid = raw.get(target_key)
                if not tid:
                    continue
                prev_val, prev_srcs = bridge.get(tid, (0.0, []))
                new_srcs = list(dict.fromkeys([*prev_srcs, cand.doc.id]))
                bridge[tid] = (max(prev_val, prop), new_srcs)
        return bridge

    def rank_and_guard(
        self,
        retrieved: dict[SourceType, list[RetrievedCandidate]],
        signals: ExtractedSignals,
        region_filter: str | None = None,
        same_region_only: bool = False,
        learned_boosts: dict[str, float] | None = None,
        log_correlation: dict[str, Any] | None = None,
    ) -> tuple[dict[SourceType, list[RankedCandidate]], list[AlertBanner], float, bool, list[str]]:
        """
        Rank candidates per source and evaluate all guardrail conditions.
        Returns (ranked_by_source, alerts, overall_confidence, is_novel_issue, bridge_links).
        """
        cfg = get_ranking_config()
        guard = cfg["guardrails"]
        top_n = int(cfg.get("top_n_returned", 5))
        min_disp = float(guard.get("minimum_display_relevance", 0.28))
        active_thresh = float(guard.get("active_incident_threshold", 0.52))
        novel_thresh = float(guard.get("novel_issue_confidence_threshold", 0.44))

        bridge_map = self._build_case_bridge(retrieved, cfg)
        bridge_notes = [
            f"{tid} via {', '.join(srcs)}"
            for tid, (_, srcs) in bridge_map.items()
        ]

        ranked: dict[SourceType, list[RankedCandidate]] = {}
        eff_region = (region_filter or "").strip().upper()
        if eff_region == "ALL":
            eff_region = ""
        target_reg = eff_region or (signals.region or "").strip().upper()

        for src, cands in retrieved.items():
            scored = [
                self._score_candidate(
                    c,
                    signals,
                    cfg,
                    bridge_map=bridge_map,
                    learned_boosts=learned_boosts,
                    log_correlation=log_correlation,
                )
                for c in cands
            ]
            # Filter out totally irrelevant noise (except keep top diagnostic playbooks available)
            filtered = [
                sc
                for sc in scored
                if sc.confidence >= min_disp
                or sc.version_compatibility == "mismatch"
                and (0.5 * sc.candidate.semantic_score + 0.5 * sc.candidate.lexical_score) >= 0.42
                or sc.is_diagnostic_playbook
            ]
            # Optional user-requested region filter / same-region-only toggle
            if eff_region:
                filtered = [
                    sc
                    for sc in filtered
                    if sc.candidate.doc.region.upper() in (eff_region, "GLOBAL")
                ]
            elif same_region_only and target_reg:
                filtered = [
                    sc
                    for sc in filtered
                    if sc.region_match in ("same", "global")
                ]
            filtered.sort(key=lambda s: s.score_breakdown.final_score, reverse=True)
            ranked[src] = filtered[:top_n]

        # Determine overall confidence across resolution-bearing matches (excluding purely generic diagnostic playbooks)
        non_diag_scores: list[float] = []
        for src in ("open_cases", "bugs", "resolved_cases", "playbooks"):
            for item in ranked[src]:
                if item.is_diagnostic_playbook:
                    continue
                text_sim = 0.5 * item.candidate.semantic_score + 0.5 * item.candidate.lexical_score
                if text_sim < 0.28:
                    continue
                if item.version_compatibility == "mismatch":
                    non_diag_scores.append(text_sim)
                else:
                    non_diag_scores.append(item.confidence)

        overall_confidence = round(max(non_diag_scores) if non_diag_scores else 0.25, 4)

        # If ticket carries explicit error signatures and NONE appear in top candidates, cap confidence as novel
        if signals.error_signatures:
            any_sig_hit = any(
                any(sig.lower() in item.candidate.doc.lexical_text.lower() for sig in signals.error_signatures)
                for src in ("open_cases", "bugs", "resolved_cases", "playbooks")
                for item in ranked[src]
                if not item.is_diagnostic_playbook
            )
            if not any_sig_hit:
                overall_confidence = min(overall_confidence, round(novel_thresh - 0.08, 4))

        alerts: list[AlertBanner] = []
        is_novel_issue = overall_confidence < novel_thresh

        if is_novel_issue:
            # Guardrail 4: Novel Issue fallback — show ONLY diagnostic playbooks, drop speculative root-cause matches
            diag_playbooks = [
                rc
                for rc in ranked["playbooks"]
                if rc.is_diagnostic_playbook
            ]
            # Ensure top component-matched diagnostic playbooks are included from repository
            seen_diag = {p.candidate.doc.id for p in diag_playbooks}
            if len(diag_playbooks) < 3:
                for doc in self.repository.docs_by_source["playbooks"]:
                    if doc.id in seen_diag:
                        continue
                    if doc.raw.get("type") == "diagnostic" and (
                        signals.component == "Unknown"
                        or doc.component.lower() == signals.component.lower()
                    ):
                        dummy = RetrievedCandidate(
                            doc=doc,
                            semantic_score=0.35,
                            lexical_score=0.25,
                            rrf_score=0.01,
                            matched_terms=[doc.component.lower(), "diagnostic"],
                        )
                        diag_playbooks.append(self._score_candidate(dummy, signals, cfg))
                        seen_diag.add(doc.id)

            diag_playbooks.sort(key=lambda s: s.score_breakdown.final_score, reverse=True)
            ranked["playbooks"] = diag_playbooks[:3]
            ranked["bugs"] = []
            ranked["resolved_cases"] = []
            ranked["open_cases"] = []

            alerts.append(
                AlertBanner(
                    type="NOVEL_ISSUE",
                    severity="warning",
                    title="No confident match — possible novel issue",
                    message=(
                        "No existing bug, active incident, or verified resolution matched above the "
                        f"confidence threshold ({novel_thresh:.2f}). Showing diagnostic data-collection "
                        "playbooks only. Do NOT assume a root cause; gather missing info and flag a knowledge gap if confirmed new."
                    ),
                    related_ids=[p.candidate.doc.id for p in ranked["playbooks"]],
                    details={"missing_info": signals.missing_info},
                )
            )
            return ranked, alerts, overall_confidence, True, bridge_notes

        # Guardrail 1: Concurrent / Emerging Incident detection
        matching_open = [
            item
            for item in ranked["open_cases"]
            if item.confidence >= active_thresh
            and item.candidate.semantic_score >= 0.38
            and (0.5 * item.candidate.semantic_score + 0.5 * item.candidate.lexical_score) >= 0.35
        ]
        if matching_open:
            primary = matching_open[0]
            raw_open = primary.candidate.doc.raw
            linked_bug_id = raw_open.get("linked_bug")
            linked_bug_status = None
            if linked_bug_id:
                found = self.repository.get_record("bugs", linked_bug_id)
                if found:
                    linked_bug_status = found.get("status")

            alerts.append(
                AlertBanner(
                    type="ACTIVE_INCIDENT",
                    severity="critical",
                    title=f"ACTIVE INCIDENT — Peer case {primary.candidate.doc.id} in progress",
                    message=(
                        f"TSR {raw_open.get('assigned_tsr')} is actively investigating {primary.candidate.doc.id} "
                        f"(opened {raw_open.get('opened_at')}) with matching symptoms"
                        + (
                            f" — linked to {linked_bug_id} ({linked_bug_status})."
                            if linked_bug_id
                            else "."
                        )
                    ),
                    related_ids=[m.candidate.doc.id for m in matching_open]
                    + ([linked_bug_id] if linked_bug_id else []),
                    details={
                        "primary_case_id": primary.candidate.doc.id,
                        "assigned_tsr": raw_open.get("assigned_tsr"),
                        "opened_at": raw_open.get("opened_at"),
                        "linked_bug": linked_bug_id,
                        "linked_bug_status": linked_bug_status,
                    },
                )
            )
            if len(matching_open) >= 2:
                alerts.append(
                    AlertBanner(
                        type="EMERGING_CLUSTER",
                        severity="critical",
                        title=f"Emerging cluster ({len(matching_open)} active cases)",
                        message=(
                            f"{len(matching_open)} concurrent open cases share this pattern "
                            f"({', '.join(m.candidate.doc.id for m in matching_open)}). "
                            "Coordinate with peer TSRs before starting duplicate troubleshooting."
                        ),
                        related_ids=[m.candidate.doc.id for m in matching_open],
                        details={"cluster_size": len(matching_open)},
                    )
                )

        # Regional incident detection: >=2 open or recent cases in the SAME region within window
        if target_reg:
            win_hours = int(guard.get("regional_incident_window_hours", 24))
            min_reg_cases = int(guard.get("regional_incident_min_cases", 2))
            reg_matches: list[RankedCandidate] = []
            for item in ranked["open_cases"]:
                text_sim = 0.5 * item.candidate.semantic_score + 0.5 * item.candidate.lexical_score
                if (
                    item.region_match == "same"
                    and item.confidence >= 0.58
                    and item.candidate.semantic_score >= 0.38
                    and text_sim >= 0.35
                ):
                    ts_str = item.candidate.doc.raw.get("opened_at") or item.candidate.doc.raw.get("created_at")
                    within = True
                    if ts_str:
                        try:
                            dt = datetime.fromisoformat(ts_str.replace("Z", "+00:00"))
                            within = (REFERENCE_NOW - dt).total_seconds() / 3600.0 <= win_hours
                        except Exception:
                            within = True
                    if within:
                        reg_matches.append(item)
            if len(reg_matches) >= min_reg_cases:
                alerts.append(
                    AlertBanner(
                        type="REGIONAL_INCIDENT",
                        severity="warning",
                        title=f"Possible regional incident: {len(reg_matches)} cases in {target_reg} in the last {win_hours}h",
                        message=(
                            f"{len(reg_matches)} matching cases in {target_reg} "
                            f"({', '.join(m.candidate.doc.id for m in reg_matches)}) affecting {signals.component}. "
                            "Check regional deployment/infra status."
                        ),
                        related_ids=[m.candidate.doc.id for m in reg_matches],
                        details={"region": target_reg, "count": len(reg_matches), "window_hours": win_hours},
                    )
                )

        # Guardrail 2: Version mismatch banner if prominent relevant matches are version-mismatched
        mismatched = [
            item
            for src in ("bugs", "playbooks", "resolved_cases")
            for item in ranked[src][:2]
            if item.version_compatibility == "mismatch"
            and (0.5 * item.candidate.semantic_score + 0.5 * item.candidate.lexical_score) >= 0.45
        ]
        if mismatched:
            # Also ensure at least one compatible diagnostic playbook is available as a safe fallback
            has_safe_diag = any(p.is_diagnostic_playbook and p.version_compatibility != "mismatch" for p in ranked["playbooks"])
            if not has_safe_diag:
                for doc in self.repository.docs_by_source["playbooks"]:
                    if doc.raw.get("type") == "diagnostic" and (
                        signals.component == "Unknown"
                        or doc.component.lower() == signals.component.lower()
                    ):
                        dummy = RetrievedCandidate(
                            doc=doc,
                            semantic_score=0.45,
                            lexical_score=0.35,
                            rrf_score=0.01,
                            matched_terms=[doc.component.lower(), "diagnostic"],
                        )
                        ranked["playbooks"].append(self._score_candidate(dummy, signals, cfg))
                        break

            alerts.append(
                AlertBanner(
                    type="VERSION_MISMATCH",
                    severity="warning",
                    title="Version Drift Warning — Historical precedent from older release",
                    message=(
                        f"Matched record(s) {', '.join(m.candidate.doc.id for m in mismatched)} apply to older versions "
                        f"and carry obsolete/unsafe workarounds for {signals.product_version}. Review version badges and prefer diagnostic collection."
                    ),
                    related_ids=[m.candidate.doc.id for m in mismatched],
                    details={"ticket_version": signals.product_version},
                )
            )

        return ranked, alerts, overall_confidence, False, bridge_notes

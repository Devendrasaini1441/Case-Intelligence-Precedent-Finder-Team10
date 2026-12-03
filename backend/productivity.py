"""
Enhancement 6: TSR Productivity Helpers.

Implements:
  - 6.1 Single-screen 4-line Triage Summary TL;DR
  - 6.2 Escalation Assistant (watermarked draft, never auto-sent)
  - 6.4 Prioritized Info-Gap Checklist
  - 6.5 Unified UTC Case Timeline
  - 6.6 Duplicate & Cluster Grouping
  - 6.7 Fix Freshness & Risky-Step Safety Flags
  - 6.8 Confidence Explanation Factors
  - 6.9 Recurring Unmatched Gap Detector (data/gap_tracker.json)
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.config import DATA_DIR
from backend.models import AlertBanner, ExtractedSignals, PrecedentCard, TriageResults

GAP_TRACKER_PATH = DATA_DIR / "gap_tracker.json"
REFERENCE_NOW = datetime(2026, 12, 3, 11, 20, 0, tzinfo=timezone.utc)
RISKY_STEP_RE = re.compile(r"\b(restart|delete|flush|drop|overwrite|disable_|rm\s+-rf)\b", re.I)


def assess_safety_and_freshness(
    card_id: str,
    created_at: str | None,
    version_compatibility: str,
    next_steps: list[str],
    status: str,
) -> list[str]:
    """Enhancement 6.7: Detect stale playbooks (>180d), version drift, or risky commands."""
    flags: list[str] = []
    if created_at:
        try:
            dt = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
            age_days = (REFERENCE_NOW - dt).days
            if age_days > 180:
                flags.append(f"Stale precedent ({age_days}d old — verify freshness)")
        except Exception:
            pass
    if version_compatibility == "mismatch" or status == "deprecated":
        flags.append("Verified on older release only")
    if any(RISKY_STEP_RE.search(s) for s in next_steps):
        flags.append("Contains service restart / destructive action — requires approval & backup first")
    return flags


def build_triage_summary(
    signals: ExtractedSignals,
    results: TriageResults,
    alerts: list[AlertBanner],
    overall_confidence: float,
    is_novel_issue: bool,
) -> dict[str, str]:
    """Enhancement 6.1: 4-line TL;DR Triage Summary strictly grounded in retrieved results."""
    probable_cat = f"{signals.primary_category} ({signals.component}, {signals.product_version or 'version pending'})"

    if is_novel_issue or overall_confidence < 0.55:
        probable_cause = "Unknown — low match confidence; do not assume root cause"
    elif results.bugs:
        top_bug = results.bugs[0]
        probable_cause = f"{top_bug.id}: {top_bug.title} ({top_bug.status})"
    elif results.resolved_cases and results.resolved_cases[0].resolution_validity_label == "Confirmed Fix":
        top_rc = results.resolved_cases[0]
        probable_cause = f"Matches confirmed precedent {top_rc.id}: {top_rc.title}"
    else:
        probable_cause = "Unknown — gather additional diagnostic telemetry"

    if results.playbooks:
        top_pb = results.playbooks[0]
        best_action = f"Follow {top_pb.id} ({top_pb.title})"
    elif results.active_cases:
        top_oc = results.active_cases[0]
        best_action = f"Coordinate with TSR {top_oc.metadata.get('assigned_tsr', 'peer')} on {top_oc.id}"
    else:
        best_action = "Collect customer diagnostics and missing info"

    alert_types = {a.type for a in alerts}
    if "EMERGING_CLUSTER" in alert_types or "REGIONAL_INCIDENT" in alert_types:
        esc = "Recommend immediate cluster coordination / L3 escalation"
    elif results.bugs and results.bugs[0].status in ("open", "fix_in_progress") and signals.severity in ("Sev-1", "Sev-2"):
        esc = f"Escalate & link to {results.bugs[0].id} ({results.bugs[0].status})"
    elif is_novel_issue:
        esc = "Collect diagnostics first; flag knowledge gap if reproducible"
    else:
        esc = "Standard TSR resolution — apply verified playbook & monitor"

    return {
        "probable_category": probable_cat,
        "probable_cause": probable_cause,
        "best_next_action": best_action,
        "escalation_recommendation": esc,
    }


def build_escalation_draft(
    ticket_id: str | None,
    signals: ExtractedSignals,
    results: TriageResults,
    alerts: list[AlertBanner],
    log_correlation: dict[str, Any],
    enrichment: dict[str, Any],
) -> dict[str, Any] | None:
    """Enhancement 6.2: Draft escalation note for high-severity active bugs or regional clusters."""
    has_active_bug = any(b.status in ("open", "fix_in_progress") for b in results.bugs)
    has_cluster = any(a.type in ("ACTIVE_INCIDENT", "EMERGING_CLUSTER", "REGIONAL_INCIDENT") for a in alerts)
    if signals.severity not in ("Sev-1", "Sev-2") or not (has_active_bug or has_cluster):
        return None

    res_vals = enrichment.get("resolved_values", {})
    bug_str = ", ".join(f"{b.id} ({b.status})" for b in results.bugs[:2]) or "None linked yet"
    peer_str = ", ".join(f"{c.id} ({c.metadata.get('assigned_tsr')})" for c in results.active_cases[:3]) or "None"
    log_sigs = ", ".join(log_correlation.get("extracted_error_signatures", [])[:3]) or "None captured"
    steps_ref = results.playbooks[0].id if results.playbooks else "N/A"

    body = (
        f"[ESCALATION DRAFT — REQUIRES TSR REVIEW — NEVER AUTO-SENT]\n"
        f"Ticket: {ticket_id or 'NEW'} | Severity: {signals.severity} | Category: {signals.primary_category}\n"
        f"Customer/Project: {res_vals.get('customer_code') or '[masked]'} / {res_vals.get('project_id') or 'unspecified'}\n"
        f"Region / Version: {signals.region or 'unspecified'} / {signals.product_version or 'unspecified'}\n"
        f"Issue Started (UTC): {signals.issue_started_at_utc}\n"
        f"Earliest Log Anomaly (UTC): {log_correlation.get('earliest_anomaly_utc') or 'Not found in window'}\n"
        f"Log Signatures: {log_sigs}\n"
        f"Peer Active Cases: {peer_str}\n"
        f"Linked Bugs: {bug_str}\n"
        f"Playbook Referenced: {steps_ref}\n"
        f"Summary of Symptoms: {'; '.join(signals.symptoms[:3])}"
    )
    return {
        "watermark": "SUGGESTED ESCALATION NOTE — REQUIRES TSR REVIEW (NOT SENT)",
        "draft": body,
    }


def build_info_gap_checklist(
    signals: ExtractedSignals,
    log_correlation: dict[str, Any],
) -> list[dict[str, str]]:
    """Enhancement 6.4: Prioritized Ask-the-Customer checklist."""
    gaps: list[dict[str, str]] = []
    if not signals.product_version:
        gaps.append({"priority": "High", "field": "Product Version", "question": "Confirm exact NexusCore version (e.g., v4.1, v4.2, v4.3)."})
    if signals.timezone_assumed or signals.timestamp_confidence < 0.65:
        gaps.append({"priority": "High", "field": "Timestamp + Timezone", "question": "When did the issue first start (exact time + timezone)?"})
    if not signals.region:
        gaps.append({"priority": "Medium", "field": "Region / DC", "question": "Which deployment region/data center is affected (NA, EMEA, APAC, LATAM)?"})
    if not signals.error_signatures and not log_correlation.get("found"):
        gaps.append({"priority": "High", "field": "Error Logs / HAR", "question": "Provide /var/log/nexus/ excerpts, exact error codes, or browser HAR if UI issue."})
    for q in signals.missing_info:
        if not any(q[:25].lower() in g["question"].lower() for g in gaps):
            gaps.append({"priority": "Medium", "field": "Additional Context", "question": q})
    return gaps[:6]


def build_utc_timeline(
    signals: ExtractedSignals,
    results: TriageResults,
    log_correlation: dict[str, Any],
) -> list[dict[str, str]]:
    """Enhancement 6.5: Unified chronological UTC timeline."""
    events: list[dict[str, str]] = []
    if signals.issue_started_at_utc:
        events.append({
            "timestamp_utc": signals.issue_started_at_utc,
            "kind": "customer_start",
            "label": f"Customer-reported start ({signals.timestamp_raw_phrase or 'assumed'})",
        })
    if log_correlation.get("earliest_anomaly_utc"):
        events.append({
            "timestamp_utc": log_correlation["earliest_anomaly_utc"],
            "kind": "log_anomaly",
            "label": f"Earliest log error ({', '.join(log_correlation.get('extracted_error_signatures', [])[:2])})",
        })
    for chg in log_correlation.get("change_events", []):
        events.append({
            "timestamp_utc": chg["timestamp_utc"],
            "kind": "change_event",
            "label": f"{chg['event_id']}: {chg['summary']}",
        })
    for oc in results.active_cases[:3]:
        ts = oc.metadata.get("opened_at") or oc.metadata.get("created_at")
        if ts:
            events.append({
                "timestamp_utc": ts,
                "kind": "peer_case",
                "label": f"Peer case {oc.id} opened ({oc.metadata.get('assigned_tsr')})",
            })
    for bug in results.bugs[:2]:
        ts = bug.metadata.get("created_at")
        if ts:
            events.append({
                "timestamp_utc": ts,
                "kind": "bug",
                "label": f"Bug {bug.id} logged ({bug.status})",
            })
    events.sort(key=lambda e: e["timestamp_utc"])
    return events


def build_cluster_groups(results: TriageResults) -> list[dict[str, Any]]:
    """Enhancement 6.6: Group open active cases by component + version + region."""
    groups: dict[tuple[str, str, str], list[PrecedentCard]] = {}
    for oc in results.active_cases:
        ver = oc.applicable_versions[0] if oc.applicable_versions else "unknown"
        key = (oc.component, ver, oc.region)
        groups.setdefault(key, []).append(oc)
    out: list[dict[str, Any]] = []
    for (comp, ver, reg), items in groups.items():
        if items:
            out.append({
                "component": comp,
                "version": ver,
                "region": reg,
                "case_count": len(items),
                "case_ids": [i.id for i in items],
                "tsrs": sorted({str(i.metadata.get("assigned_tsr", "Unassigned")) for i in items}),
            })
    out.sort(key=lambda g: -g["case_count"])
    return out


def build_confidence_factors(
    results: TriageResults,
    log_correlation: dict[str, Any],
    overall_confidence: float,
    is_novel_issue: bool,
) -> dict[str, Any]:
    """Enhancement 6.8: Explainable confidence summary factors."""
    top_cards = [
        *results.active_cases[:1],
        *results.bugs[:1],
        *results.playbooks[:1],
        *results.resolved_cases[:1],
    ]
    if not top_cards:
        return {"overall": overall_confidence, "summary": "No matching precedents above threshold.", "factors": []}
    best = max(top_cards, key=lambda c: c.confidence)
    sb = best.score_breakdown
    factors = [
        {"name": "Semantic", "value": sb.semantic},
        {"name": "Lexical/Error", "value": sb.lexical},
        {"name": "Version", "value": sb.version_alignment},
        {"name": "Region", "value": sb.region_alignment},
        {"name": "Rating/CSAT", "value": sb.resolution_quality},
        {"name": "Logs", "value": 1.0 if log_correlation.get("found") else 0.0},
    ]
    msg = (
        "Low confidence — novel or uncorroborated symptom; diagnostic mode active."
        if is_novel_issue
        else f"Anchored by {best.id} ({best.resolution_validity_label}, version={best.version_compatibility}, region={best.region_match})."
    )
    return {"overall": overall_confidence, "summary": msg, "factors": factors}


def track_unmatched_gap(
    is_novel_issue: bool,
    signals: ExtractedSignals,
    ticket_text: str,
    path: Path | None = None,
) -> dict[str, Any] | None:
    """Enhancement 6.9: Detect recurring unmatched symptoms (>=3 occurrences)."""
    if not is_novel_issue:
        return None
    gpath = path or GAP_TRACKER_PATH
    gpath.parent.mkdir(parents=True, exist_ok=True)
    if gpath.exists():
        try:
            data = json.loads(gpath.read_text(encoding="utf-8"))
        except Exception:
            data = {"clusters": []}
    else:
        data = {"clusters": []}

    sig_key = (
        f"{signals.component}|{'|'.join(sorted(signals.error_signatures))}"
        if signals.error_signatures
        else f"{signals.component}|{signals.primary_category}"
    )
    clusters = data.setdefault("clusters", [])
    found = next((c for c in clusters if c.get("key") == sig_key), None)
    if found is None:
        found = {
            "key": sig_key,
            "component": signals.component,
            "category": signals.primary_category,
            "count": 0,
            "sample_ticket": ticket_text[:160],
        }
        clusters.append(found)
    found["count"] += 1
    gpath.write_text(json.dumps(data, indent=2), encoding="utf-8")

    if found["count"] >= 3:
        return {
            "key": sig_key,
            "count": found["count"],
            "title": f"Recurring issue with no bug/playbook ({found['count']} tickets)",
            "draft_request": (
                f"[KNOWLEDGE GAP / NEW BUG DRAFT]\nComponent: {signals.component} | Category: {signals.primary_category}\n"
                f"Version: {signals.product_version} | Error Signatures: {', '.join(signals.error_signatures) or 'None'}\n"
                f"Occurrences: {found['count']}\nSample Symptom: {ticket_text[:200]}"
            ),
        }
    return None

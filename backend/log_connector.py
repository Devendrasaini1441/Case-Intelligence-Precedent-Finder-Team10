"""
Enhancement 5C: Log Retrieval & Correlation Engine (UTC).

Provides a pluggable LogConnector interface with:
  - MockLogConnector backed by data/mock_logs/*.json and change_events.json
  - Real backend stub reading LOG_BACKEND_URL / LOG_API_TOKEN from env vars

Performs:
  - Secret/email/token redaction before display or LLM summarization
  - Category-routed log search within UTC log_search_window_utc
  - Signature deduplication, occurrence counting, first/last seen UTC
  - Earliest-anomaly vs customer-stated start-time discrepancy detection
  - Change-event (upgrade/deploy/config) correlation near start time
"""

from __future__ import annotations

import json
import os
import re
from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone
from typing import Any

from dateutil import parser as dateutil_parser

from backend.config import CONFIG_DIR, DATA_DIR
from backend.enrichment import append_audit_event

MOCK_LOGS_DIR = DATA_DIR / "mock_logs"

SECRET_REDACT_PATTERNS = [
    (re.compile(r"(Bearer\s+)[A-Za-z0-9._\-]+", re.I), r"\1[REDACTED_TOKEN]"),
    (re.compile(r"((?:token|secret|password|api_key)=)[^\s,;]+", re.I), r"\1[REDACTED]"),
    (re.compile(r"\b[a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[A-Za-z]{2,}\b"), "[REDACTED_EMAIL]"),
]


def redact_log_text(text: str) -> str:
    """Privacy guard: mask bearer tokens, secrets, and email addresses in log lines."""
    out = text
    for pat, repl in SECRET_REDACT_PATTERNS:
        out = pat.sub(repl, out)
    return out


def _parse_utc(ts: str) -> datetime:
    dt = dateutil_parser.isoparse(ts)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


class LogConnector(ABC):
    """Interface for querying telemetry/log backends."""

    @abstractmethod
    def query_logs(
        self,
        sources: list[str],
        window_start_utc: str,
        window_end_utc: str,
        customer_id: str | None = None,
        project_id: str | None = None,
        region: str | None = None,
    ) -> list[dict[str, Any]]:
        """Return matching log lines sorted chronologically in UTC."""


class MockLogConnector(LogConnector):
    """Offline mock log connector backed by data/mock_logs/*.json."""

    def __init__(self) -> None:
        self.base_url = os.getenv("LOG_BACKEND_URL", "").strip()
        self._token = os.getenv("LOG_API_TOKEN", "").strip()

    def _query_real_stub(self, *args: Any, **kwargs: Any) -> list[dict[str, Any]]:
        # TODO: Wire real Datadog/Splunk/ELK query using self.base_url & self._token
        raise NotImplementedError("Real log backend not implemented; use mock mode.")

    def query_logs(
        self,
        sources: list[str],
        window_start_utc: str,
        window_end_utc: str,
        customer_id: str | None = None,
        project_id: str | None = None,
        region: str | None = None,
    ) -> list[dict[str, Any]]:
        w_start = _parse_utc(window_start_utc)
        w_end = _parse_utc(window_end_utc)
        matched: list[dict[str, Any]] = []

        for src in sources:
            path = MOCK_LOGS_DIR / f"{src}.json"
            if not path.exists():
                continue
            rows = json.loads(path.read_text(encoding="utf-8"))
            for row in rows:
                try:
                    ts = _parse_utc(row["timestamp_utc"])
                except Exception:
                    continue
                if not (w_start <= ts <= w_end):
                    continue
                if customer_id and row.get("customer_id") and row["customer_id"] != customer_id:
                    continue
                if project_id and row.get("project_id") and row["project_id"] != project_id:
                    continue
                if region and row.get("region") and row["region"].upper() != region.upper():
                    continue
                sanitized = dict(row)
                sanitized["message"] = redact_log_text(str(row.get("message", "")))
                sanitized["log_source"] = src
                matched.append(sanitized)

        matched.sort(key=lambda r: r.get("timestamp_utc", ""))
        return matched


class LogCorrelationService:
    """Correlates retrieved logs against customer timestamps and change events."""

    def __init__(self, connector: LogConnector | None = None) -> None:
        self.connector = connector or MockLogConnector()

    def _load_config(self) -> dict[str, Any]:
        path = CONFIG_DIR / "log_sources.json"
        with path.open("r", encoding="utf-8") as fh:
            return json.load(fh)

    def _load_change_events(
        self,
        center_utc: str,
        region: str | None,
        project_id: str | None,
    ) -> list[dict[str, Any]]:
        path = MOCK_LOGS_DIR / "change_events.json"
        if not path.exists():
            return []
        center = _parse_utc(center_utc)
        rows = json.loads(path.read_text(encoding="utf-8"))
        nearby: list[dict[str, Any]] = []
        for ev in rows:
            try:
                ev_dt = _parse_utc(ev["timestamp_utc"])
            except Exception:
                continue
            if abs((ev_dt - center).total_seconds()) > 90 * 60:
                continue
            if region and ev.get("region") and ev["region"].upper() != region.upper():
                continue
            if project_id and ev.get("project_id") and ev["project_id"] != project_id:
                continue
            nearby.append(ev)
        return nearby

    def correlate(
        self,
        primary_category: str,
        issue_started_at_utc: str,
        log_search_window_utc: dict[str, Any],
        customer_id: str | None = None,
        project_id: str | None = None,
        region: str | None = None,
    ) -> dict[str, Any]:
        cfg = self._load_config()
        cat_map: dict[str, list[str]] = cfg.get("category_to_log_sources", {})
        sources = cat_map.get(primary_category, ["parsing_logs", "auth_logs"])
        discrepancy_thresh = int(cfg.get("discrepancy_flag_minutes", 30))

        lines = self.connector.query_logs(
            sources=sources,
            window_start_utc=log_search_window_utc["start_utc"],
            window_end_utc=log_search_window_utc["end_utc"],
            customer_id=customer_id,
            project_id=project_id,
            region=region,
        )

        append_audit_event({
            "type": "log_query",
            "sources": sources,
            "window": log_search_window_utc,
            "customer_id_present": bool(customer_id),
            "region": region or "ALL",
            "lines_returned": len(lines),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        })

        change_events = self._load_change_events(issue_started_at_utc, region, project_id)

        if not lines:
            return {
                "found": False,
                "sources_queried": sources,
                "window_utc": log_search_window_utc,
                "total_lines": 0,
                "signatures": [],
                "extracted_error_signatures": [],
                "earliest_anomaly_utc": None,
                "time_discrepancy_minutes": None,
                "time_discrepancy_note": (
                    "No matching log entries found in the UTC search window. "
                    "Widen the search window or request raw logs from /var/log/nexus/ from the customer; do not infer a cause."
                ),
                "change_events": change_events,
                "raw_snippets": [],
                "valid_log_ids": [],
            }

        # Group & deduplicate by error_signature
        groups: dict[str, dict[str, Any]] = {}
        for ln in lines:
            sig = ln.get("error_signature") or "UNCLASSIFIED_LOG_ERROR"
            ts = ln["timestamp_utc"]
            if sig not in groups:
                groups[sig] = {
                    "signature": sig,
                    "severity": ln.get("severity", "ERROR"),
                    "component": ln.get("component", "Unknown"),
                    "count": 0,
                    "first_seen_utc": ts,
                    "last_seen_utc": ts,
                    "sample_log_ids": [],
                    "sample_message": ln.get("message", ""),
                }
            g = groups[sig]
            g["count"] += 1
            if ts < g["first_seen_utc"]:
                g["first_seen_utc"] = ts
            if ts > g["last_seen_utc"]:
                g["last_seen_utc"] = ts
            if len(g["sample_log_ids"]) < 4:
                g["sample_log_ids"].append(ln["log_id"])

        sig_list = sorted(groups.values(), key=lambda x: (-x["count"], x["first_seen_utc"]))[:5]
        earliest_ts = min(ln["timestamp_utc"] for ln in lines)

        stated_dt = _parse_utc(issue_started_at_utc)
        earliest_dt = _parse_utc(earliest_ts)
        diff_minutes = round((stated_dt - earliest_dt).total_seconds() / 60.0, 1)

        if abs(diff_minutes) >= discrepancy_thresh:
            direction = "before" if diff_minutes > 0 else "after"
            disc_note = (
                f"Time discrepancy flagged: logs show first anomaly at {earliest_ts} UTC "
                f"({abs(diff_minutes):.0f} min {direction} customer-reported start {issue_started_at_utc} UTC)."
            )
        elif diff_minutes > 0:
            disc_note = f"Logs show first error at {earliest_ts} UTC ({diff_minutes:.0f} min before customer-reported start)."
        elif diff_minutes < 0:
            disc_note = f"Logs show first error at {earliest_ts} UTC ({abs(diff_minutes):.0f} min after customer-reported start)."
        else:
            disc_note = f"Logs align with customer-reported start at {earliest_ts} UTC."

        return {
            "found": True,
            "sources_queried": sources,
            "window_utc": log_search_window_utc,
            "total_lines": len(lines),
            "signatures": sig_list,
            "extracted_error_signatures": [s["signature"] for s in sig_list],
            "earliest_anomaly_utc": earliest_ts,
            "time_discrepancy_minutes": diff_minutes,
            "time_discrepancy_flagged": abs(diff_minutes) >= discrepancy_thresh,
            "time_discrepancy_note": disc_note,
            "change_events": change_events,
            "raw_snippets": lines[:20],
            "valid_log_ids": [ln["log_id"] for ln in lines[:20]],
        }

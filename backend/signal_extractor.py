"""
Stage 1: Diagnostic Signal Extraction.

Converts raw incoming customer tickets + optional metadata into structured
diagnostic signals using either the configured LLM (JSON mode, temp=0) or
deterministic offline extraction, always augmented with regex entity extraction
(versions, error codes, percentages) and conversational noise stripping.
"""

from __future__ import annotations

import re
from typing import Any

from backend.llm_client import LLMClient
from backend.models import ExtractedSignals, TicketMetadata
from backend.time_category import classify_issue_categories, extract_issue_timestamps

VERSION_RE = re.compile(r"\b(?:v|version\s*)?([34]\.\d+(?:\.\d+)?)\b", re.IGNORECASE)
ERROR_CODE_RE = re.compile(
    r"\b(ERR_[A-Z0-9_]+|ORA-\d+|CRS-\d+|HTTP\s*[45]\d{2}|[A-Z][a-zA-Z]+Exception|OutOfMemoryError)\b"
)
PERCENT_RE = re.compile(r"\b(\d{1,3}%)")

NOISE_PATTERNS = [
    re.compile(r"\b(hi|hello|hey)\s+(team|support|there)[^.!?]*[.!?]?", re.I),
    re.compile(r"\bhope you are having[^.!?]*[.!?]?", re.I),
    re.compile(r"\bhappy\s+(monday|tuesday|wednesday|thursday|friday)[^.!?]*[.!?]?", re.I),
    re.compile(r"\b(please help asap|thanks!?|thank you!?|cc'ing[^.!?]*[.!?]?)", re.I),
    re.compile(r"\bour vp needs[^.!?]*[.!?]?", re.I),
]

COMPONENT_KEYWORDS: dict[str, tuple[str, ...]] = {
    "Reporting": ("report", "csv", "export", "pdf", "xlsx", "excel", "pivot", "download", "chart"),
    "Batch Sync": ("batch", "sync", "checkpoint", "s3", "cdc", "kafka", "parquet", "backfill", "etl"),
    "Auth": ("auth", "jwt", "saml", "sso", "oidc", "oauth", "ldap", "token", "login", "scim", "rbac"),
    "Gateway": ("gateway", "proxy", "websocket", "tls", "alpn", "http/2", "http/3", "waf", "route", "kem"),
}

SIGNAL_SYSTEM_PROMPT = """You are a senior Technical Support triage parser.
Extract structured diagnostic signals from the customer ticket and metadata into JSON matching:
{
  "component": "Reporting | Batch Sync | Auth | Gateway | Unknown",
  "product_version": "e.g. v4.2 or empty string if absent",
  "symptoms": ["concise symptom phrases"],
  "error_signatures": ["exact error codes or exception names"],
  "environment": {"key": "value"},
  "recent_changes": ["upgrades, proxy changes, flag edits"],
  "resource_state": "e.g. normal CPU/memory, high memory, or unknown",
  "severity": "Sev-1 | Sev-2 | Sev-3 | Sev-4",
  "missing_info": ["specific clarifying questions for the TSR to ask"],
  "normalized_technical_query": "symptom rewritten in concise engineering terminology for retrieval ONLY"
}
Strip conversational greetings and urgency fluff. NEVER invent error codes or versions not present."""


def strip_conversational_noise(text: str) -> str:
    """Remove greetings, pleasantries, and non-technical chatter."""
    cleaned = text
    for pat in NOISE_PATTERNS:
        cleaned = pat.sub(" ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def regex_extract_entities(text: str) -> dict[str, Any]:
    """Deterministic regex extraction of versions, error codes, and percentages."""
    versions = [f"v{m}" for m in VERSION_RE.findall(text)]
    # Normalize v4.2.1 -> v4.2 if major.minor is present, keeping full token too
    normalized_versions = []
    for v in versions:
        parts = v.lstrip("v").split(".")
        normalized_versions.append(f"v{parts[0]}.{parts[1]}" if len(parts) >= 2 else v)

    error_codes = list(dict.fromkeys(ERROR_CODE_RE.findall(text)))
    percentages = list(dict.fromkeys(PERCENT_RE.findall(text)))
    return {
        "versions": list(dict.fromkeys(normalized_versions)),
        "error_signatures": error_codes,
        "percentages": percentages,
    }


def _infer_component(text: str, metadata_component: str | None) -> str:
    if metadata_component and metadata_component.strip():
        return metadata_component.strip()
    lower = text.lower()
    scores: dict[str, int] = {}
    for comp, kws in COMPONENT_KEYWORDS.items():
        scores[comp] = sum(1 for kw in kws if kw in lower)
    best_comp, best_score = max(scores.items(), key=lambda kv: kv[1])
    return best_comp if best_score > 0 else "Unknown"


def _build_normalized_technical_query(
    cleaned_text: str,
    component: str,
    version: str,
    symptoms: list[str],
    errors: list[str],
) -> str:
    """Translate plain-language customer symptoms into engineering search terms."""
    lower = cleaned_text.lower()
    expansions: list[str] = []

    if any(w in lower for w in ("freeze", "hang", "spins", "spinning")) and any(
        w in lower for w in ("report", "export", "download", "spreadsheet", "csv")
    ):
        expansions.append(
            "CSV serializer thread-pool starvation export executor blocking download timeout"
        )
    if any(w in lower for w in ("stall", "hang", "stuck")) and "batch" in lower:
        expansions.append(
            "async batch worker connection pool exhaustion commit barrier timeout"
        )
    if "checkpoint" in lower or "err_chkpt_lock" in lower:
        expansions.append("incremental S3 checkpoint mutex lock deadlock")
    if "jwt" in lower or "clock_skew" in lower or "token validation" in lower:
        expansions.append("JWT nbf clock skew edge node token validation")
    if "saml" in lower or "sso" in lower:
        expansions.append("SAML AssertionConsumerService audience URI TLS reverse proxy")
    if "tls" in lower or "alpn" in lower:
        expansions.append("Gateway TLS handshake ALPN negotiation HTTP/3 reset")

    base = f"{component} {version} {' '.join(symptoms)} {' '.join(errors)} {' '.join(expansions)} {cleaned_text}"
    return re.sub(r"\s+", " ", base).strip()


def _mock_extract_signals(raw_ticket: str, metadata: TicketMetadata) -> dict[str, Any]:
    """Deterministic offline Stage 1 extractor."""
    cleaned = strip_conversational_noise(raw_ticket)
    entities = regex_extract_entities(raw_ticket)
    lower = cleaned.lower()

    component = _infer_component(cleaned, metadata.component)
    version = (
        (metadata.version or "").strip()
        or (entities["versions"][0] if entities["versions"] else "")
    )
    if version and not version.startswith("v"):
        version = f"v{version}"

    # Extract symptom clauses
    symptoms: list[str] = []
    if any(w in lower for w in ("freeze", "hang", "hangs", "spinning", "spins")):
        if "download" in lower or "export" in lower:
            symptoms.append("export/download hangs indefinitely")
        else:
            symptoms.append("operation hangs")
    if "stall" in lower:
        pct = f" at {entities['percentages'][0]}" if entities["percentages"] else ""
        symptoms.append(f"batch sync stalls{pct}")
    if "timeout" in lower:
        symptoms.append("timeout warning")
    if "drop" in lower or "drops" in lower:
        symptoms.append("active connections/tunnels dropped")
    if "deadlock" in lower:
        symptoms.append("process deadlock")
    if "fail" in lower or "throws" in lower or "error" in lower:
        if not symptoms:
            symptoms.append(cleaned[:110])

    if not symptoms:
        symptoms.append(cleaned[:110])

    # Recent changes
    recent_changes: list[str] = []
    for pat, label in (
        (r"(?:upgrad|updat)\w*\s+(?:to\s+)?v?[34]\.\d+", "recent version upgrade/update"),
        (r"rolling restart\w*", "rolling restart of edge nodes"),
        (r"reverse proxy|alb|load balancer", "moved behind TLS-terminating reverse proxy"),
        (r"turned on http/3|enabling http/3", "enabled HTTP/3 ingress"),
        (r"rotates?\s+[^\.,;]*keys?", "hardware key rotation"),
    ):
        m = re.search(pat, lower)
        if m:
            recent_changes.append(m.group(0))

    # Resource state
    resource_state = "unknown"
    if "cpu" in lower and "memory" in lower and any(w in lower for w in ("normal", "fine", "ok")):
        resource_state = "CPU and memory normal"
    elif "oom" in lower or "memory" in lower:
        resource_state = "memory pressure reported"

    # Environment details
    environment: dict[str, str] = {}
    if metadata.product:
        environment["product"] = metadata.product
    if "production" in lower or "prod" in lower:
        environment["tier"] = "production"
    if "edge" in lower:
        environment["topology"] = "edge nodes"
    if "s3" in lower:
        environment["storage"] = "Amazon S3"
    if "reverse proxy" in lower or "alb" in lower:
        environment["ingress"] = "TLS reverse proxy"

    # Missing info prompts for the TSR
    missing_info: list[str] = []
    if not version:
        missing_info.append("What exact NexusCore version is running in the affected environment?")
    if component == "Unknown":
        missing_info.append("Which NexusCore component is affected (Gateway, Batch Sync, Reporting, Auth)?")
    if not entities["error_signatures"]:
        missing_info.append("Can the customer provide exact error codes or log snippets from /var/log/nexus/?")
    if component == "Reporting" and "csv" not in lower and "pdf" not in lower and "xlsx" not in lower:
        missing_info.append("Which export file format is affected (CSV, XLSX, or PDF) and approximate row count?")
    if not recent_changes:
        missing_info.append("Were any configuration changes, upgrades, or traffic spikes observed prior to onset?")

    severity = metadata.severity or ("Sev-1" if "all active" in lower else "Sev-2")
    norm_query = _build_normalized_technical_query(
        cleaned, component, version, symptoms, entities["error_signatures"]
    )

    return {
        "component": component,
        "product_version": version,
        "symptoms": symptoms,
        "error_signatures": entities["error_signatures"],
        "environment": environment,
        "recent_changes": recent_changes,
        "resource_state": resource_state,
        "severity": severity,
        "missing_info": missing_info,
        "normalized_technical_query": norm_query,
    }


class SignalExtractor:
    """Stage 1 service combining LLM extraction with deterministic regex merge."""

    def __init__(self, llm_client: LLMClient) -> None:
        self.llm = llm_client

    def extract(self, raw_ticket: str, metadata: TicketMetadata) -> tuple[ExtractedSignals, str]:
        cleaned = strip_conversational_noise(raw_ticket)
        regex_entities = regex_extract_entities(raw_ticket)

        user_prompt = (
            f"Metadata: case_id={metadata.case_id}, severity={metadata.severity}, "
            f"product={metadata.product}, version={metadata.version}, component={metadata.component}\n"
            f"Cleaned Ticket: {cleaned}\n"
            f"Raw Ticket: {raw_ticket}"
        )

        payload, mode_used = self.llm.generate_json(
            task="signal_extraction",
            system_prompt=SIGNAL_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            mock_fn=lambda: _mock_extract_signals(raw_ticket, metadata),
        )

        # Deterministic merge: metadata and regex entities always take priority if missing
        merged_errors = list(
            dict.fromkeys([*(payload.get("error_signatures") or []), *regex_entities["error_signatures"]])
        )
        version = (
            (metadata.version or "").strip()
            or (payload.get("product_version") or "").strip()
            or (regex_entities["versions"][0] if regex_entities["versions"] else "")
        )
        if version and not version.startswith("v"):
            version = f"v{version}"

        component = (metadata.component or "").strip() or (payload.get("component") or "Unknown")
        if component == "Unknown":
            component = _infer_component(cleaned, None)

        symptoms = list(payload.get("symptoms") or [])
        if regex_entities["percentages"]:
            for pct in regex_entities["percentages"]:
                if not any(pct in s for s in symptoms):
                    symptoms.append(f"progress/metric at {pct}")

        region = (metadata.region or "").strip().upper()
        sub_region = (metadata.sub_region or "").strip().lower()
        if not region:
            low_raw = raw_ticket.lower()
            for token, reg_val in (
                ("us-east", "NA"), ("us-west", "NA"), ("north america", "NA"),
                ("eu-west", "EMEA"), ("eu-central", "EMEA"), ("emea", "EMEA"), ("europe", "EMEA"),
                ("ap-south", "APAC"), ("ap-southeast", "APAC"), ("apac", "APAC"),
                ("sa-east", "LATAM"), ("latam", "LATAM"),
            ):
                if token in low_raw:
                    region = reg_val
                    if "-" in token and not sub_region:
                        m_sub = re.search(rf"\b({token}[-\d]*)\b", low_raw)
                        if m_sub:
                            sub_region = m_sub.group(1)
                    break

        ts_info = extract_issue_timestamps(raw_ticket, ticket_created_at=metadata.created_at)
        categories, primary_cat = classify_issue_categories(raw_ticket, component=component)
        extra_missing = list(payload.get("missing_info") or [])
        if ts_info.get("missing_timestamp_prompt"):
            extra_missing.append(ts_info["missing_timestamp_prompt"])

        signals = ExtractedSignals(
            component=component,
            product_version=version,
            region=region,
            sub_region=sub_region,
            symptoms=symptoms or [cleaned[:100]],
            error_signatures=merged_errors,
            environment=dict(payload.get("environment") or {}),
            recent_changes=list(payload.get("recent_changes") or []),
            resource_state=str(payload.get("resource_state") or "unknown"),
            severity=metadata.severity or str(payload.get("severity") or "Sev-3"),
            missing_info=list(dict.fromkeys(extra_missing)),
            normalized_technical_query=str(
                payload.get("normalized_technical_query")
                or _build_normalized_technical_query(cleaned, component, version, symptoms, merged_errors)
            ),
            issue_started_at_utc=ts_info["issue_started_at_utc"],
            issue_ended_at_utc=ts_info["issue_ended_at_utc"],
            timezone_assumed=ts_info["timezone_assumed"],
            timestamp_confidence=ts_info["timestamp_confidence"],
            timestamp_raw_phrase=ts_info["timestamp_raw_phrase"],
            log_search_window_utc=ts_info["log_search_window_utc"],
            issue_categories=categories,
            primary_category=primary_cat,
        )
        return signals, mode_used

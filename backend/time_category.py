"""
Enhancement 5A & 5B: UTC Timestamp Extraction and Issue Category Classification.

Converts absolute timestamps, named timezones (IST, EST, PST, CET, SGT, UTC),
and relative phrases ("since last night", "2 hours ago", "yesterday's upgrade")
into normalized UTC ISO timestamps and computes a configurable log search window.
Also classifies tickets into failure categories using concept-map + keyword rules.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timedelta, timezone
from typing import Any
from zoneinfo import ZoneInfo

from dateutil import parser as dateutil_parser

from backend.config import CONFIG_DIR, DATA_DIR

DEFAULT_ANCHOR_UTC = datetime(2026, 12, 3, 11, 20, 0, tzinfo=timezone.utc)

TZ_ABBREV_MAP: dict[str, str] = {
    "IST": "Asia/Kolkata",
    "EST": "America/New_York",
    "EDT": "America/New_York",
    "CST": "America/Chicago",
    "PST": "America/Los_Angeles",
    "PDT": "America/Los_Angeles",
    "GMT": "UTC",
    "UTC": "UTC",
    "CET": "Europe/Berlin",
    "CEST": "Europe/Berlin",
    "BST": "Europe/London",
    "SGT": "Asia/Singapore",
    "JST": "Asia/Tokyo",
}

ABS_DT_RE = re.compile(
    r"\b(\d{4}-\d{2}-\d{2}(?:[T\s]\d{1,2}:\d{2}(?::\d{2})?)?(?:\s*(?:AM|PM))?(?:\s*(?:UTC|IST|EST|EDT|CST|PST|PDT|GMT|CET|CEST|BST|SGT|JST|[+-]\d{2}:?\d{2}|Z))?)\b",
    re.IGNORECASE,
)
TIME_ONLY_TZ_RE = re.compile(
    r"\b((?:last night|yesterday|today|this morning)?\s*(?:at\s+)?\d{1,2}:\d{2}\s*(?:AM|PM)?\s*(?:UTC|IST|EST|EDT|CST|PST|PDT|GMT|CET|CEST|BST|SGT|JST))\b",
    re.IGNORECASE,
)
REL_AGO_RE = re.compile(
    r"\b(\d+(?:\.\d+)?)\s*(hours?|hrs?|minutes?|mins?|days?)\s+ago\b",
    re.IGNORECASE,
)

CATEGORY_KEYWORDS: dict[str, tuple[str, ...]] = {
    "PARSING_ERROR": (
        "csv", "serializer", "xml", "json", "jsonb", "parquet", "parse", "parsing",
        "malformed", "schema", "spreadsheet", "export", "decoder", "nul byte", "encoding",
        "batch sync", "checkpoint", "deadlock",
    ),
    "PERMISSION_ERROR": (
        "permission", "access denied", "forbidden", "rbac", "acl", "403", "unauthorized",
        "iam", "kms", "accessdenied", "scope", "role",
    ),
    "UI_BROKEN": (
        "ui", "page looks broken", "blank page", "blank white", "chart", "css", "js error",
        "javascript", "frontend", "render", "browser", "asset load", "dashboard", "svg",
    ),
    "AUTHENTICATION_ISSUE": (
        "auth", "login", "sso", "saml", "oidc", "oauth", "jwt", "token", "logged out",
        "kicked out", "ldap", "mfa", "passkey", "401", "clock skew",
    ),
    "PLAYBOOK_FAILURE": (
        "playbook", "runbook", "script", "exit code", "step failed", "prerequisite",
        "nexusctl", "nexus-cli", "rollback", "cron", "command failed",
    ),
    "REMOTE_AGENT_NOT_WORKING": (
        "remote agent", "agent", "heartbeat", "disconnected", "offline", "registration failed",
        "tunnel", "websocket", "alpn", "tls handshake",
    ),
}


def _load_log_config() -> dict[str, Any]:
    path = CONFIG_DIR / "log_sources.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {
        "default_window_before_minutes": 30,
        "default_window_after_minutes": 120,
        "low_confidence_window_before_minutes": 120,
        "low_confidence_window_after_minutes": 240,
    }


def _parse_anchor(anchor_str: str | None) -> datetime:
    if not anchor_str:
        return DEFAULT_ANCHOR_UTC
    try:
        dt = dateutil_parser.isoparse(anchor_str)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc)
    except Exception:
        return DEFAULT_ANCHOR_UTC


def _localize_dt(dt: datetime, tz_token: str | None) -> tuple[datetime, bool]:
    """Attach ZoneInfo from tz_token (or assume UTC if missing) and convert to UTC."""
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc), False
    if tz_token:
        zone_name = TZ_ABBREV_MAP.get(tz_token.upper())
        if zone_name:
            localized = dt.replace(tzinfo=ZoneInfo(zone_name))
            return localized.astimezone(timezone.utc), False
    return dt.replace(tzinfo=timezone.utc), True


def extract_issue_timestamps(
    raw_ticket: str,
    ticket_created_at: str | None = None,
    explicit_start_utc: str | None = None,
) -> dict[str, Any]:
    """
    Extract issue_started_at_utc and compute log_search_window_utc.
    Handles absolute datetimes, named timezones, and relative phrases.
    """
    cfg = _load_log_config()
    anchor = _parse_anchor(ticket_created_at)

    def _window_for(start_dt: datetime, conf: float) -> dict[str, Any]:
        widened = conf < 0.65
        before_m = int(
            cfg.get("low_confidence_window_before_minutes", 120)
            if widened
            else cfg.get("default_window_before_minutes", 30)
        )
        after_m = int(
            cfg.get("low_confidence_window_after_minutes", 240)
            if widened
            else cfg.get("default_window_after_minutes", 120)
        )
        return {
            "start_utc": (start_dt - timedelta(minutes=before_m)).isoformat().replace("+00:00", "Z"),
            "end_utc": (start_dt + timedelta(minutes=after_m)).isoformat().replace("+00:00", "Z"),
            "widened": widened,
        }

    # If TSR manually edited UTC timestamp in SignalChips
    if explicit_start_utc:
        try:
            dt = _parse_anchor(explicit_start_utc)
            return {
                "issue_started_at_utc": dt.isoformat().replace("+00:00", "Z"),
                "issue_ended_at_utc": None,
                "timezone_assumed": False,
                "timestamp_confidence": 0.98,
                "timestamp_raw_phrase": explicit_start_utc,
                "log_search_window_utc": _window_for(dt, 0.98),
                "missing_timestamp_prompt": None,
            }
        except Exception:
            pass

    # 1. Explicit YYYY-MM-DD HH:MM [TZ]
    m_abs = ABS_DT_RE.search(raw_ticket)
    if m_abs:
        phrase = m_abs.group(1).strip()
        tz_match = re.search(r"\b(UTC|IST|EST|EDT|CST|PST|PDT|GMT|CET|CEST|BST|SGT|JST)\b", phrase, re.I)
        tz_tok = tz_match.group(1) if tz_match else None
        clean_phrase = re.sub(r"\b(UTC|IST|EST|EDT|CST|PST|PDT|GMT|CET|CEST|BST|SGT|JST)\b", "", phrase, flags=re.I).strip()
        try:
            parsed = dateutil_parser.parse(clean_phrase)
            utc_dt, assumed = _localize_dt(parsed, tz_tok)
            approx = bool(re.search(r"\b(around|approx|approximately|maybe)\b", raw_ticket, re.I))
            conf = 0.62 if approx else (0.94 if not assumed else 0.72)
            return {
                "issue_started_at_utc": utc_dt.isoformat().replace("+00:00", "Z"),
                "issue_ended_at_utc": None,
                "timezone_assumed": assumed,
                "timestamp_confidence": conf,
                "timestamp_raw_phrase": phrase,
                "log_search_window_utc": _window_for(utc_dt, conf),
                "missing_timestamp_prompt": (
                    "Timezone was not explicit; assumed UTC—confirm customer's timezone."
                    if assumed
                    else None
                ),
            }
        except Exception:
            pass

    # 2. Time with explicit TZ + optional relative day ("last night 2:30 PM IST", "at 10:15 PM EST")
    m_time = TIME_ONLY_TZ_RE.search(raw_ticket)
    if m_time:
        phrase = m_time.group(1).strip()
        tz_match = re.search(r"\b(UTC|IST|EST|EDT|CST|PST|PDT|GMT|CET|CEST|BST|SGT|JST)\b", phrase, re.I)
        tz_tok = tz_match.group(1) if tz_match else "UTC"
        zone = ZoneInfo(TZ_ABBREV_MAP.get(tz_tok.upper(), "UTC"))
        low_p = phrase.lower()
        clean_t = re.sub(r"\b(last night|yesterday|today|this morning|at|UTC|IST|EST|EDT|CST|PST|PDT|GMT|CET|CEST|BST|SGT|JST)\b", "", phrase, flags=re.I).strip()
        try:
            t_only = dateutil_parser.parse(clean_t).time()
            local_anchor = anchor.astimezone(zone)
            day = local_anchor.date()
            if "yesterday" in low_p or "last night" in low_p:
                day = day - timedelta(days=1)
            local_dt = datetime.combine(day, t_only, tzinfo=zone)
            utc_dt = local_dt.astimezone(timezone.utc)
            return {
                "issue_started_at_utc": utc_dt.isoformat().replace("+00:00", "Z"),
                "issue_ended_at_utc": None,
                "timezone_assumed": False,
                "timestamp_confidence": 0.88,
                "timestamp_raw_phrase": phrase,
                "log_search_window_utc": _window_for(utc_dt, 0.88),
                "missing_timestamp_prompt": None,
            }
        except Exception:
            pass

    # 3. Relative "N hours/minutes/days ago"
    m_ago = REL_AGO_RE.search(raw_ticket)
    if m_ago:
        qty = float(m_ago.group(1))
        unit = m_ago.group(2).lower()
        delta = (
            timedelta(hours=qty)
            if unit.startswith("h")
            else timedelta(minutes=qty)
            if unit.startswith("m")
            else timedelta(days=qty)
        )
        utc_dt = anchor - delta
        return {
            "issue_started_at_utc": utc_dt.isoformat().replace("+00:00", "Z"),
            "issue_ended_at_utc": None,
            "timezone_assumed": False,
            "timestamp_confidence": 0.78,
            "timestamp_raw_phrase": m_ago.group(0),
            "log_search_window_utc": _window_for(utc_dt, 0.78),
            "missing_timestamp_prompt": None,
        }

    # 4. Relative phrases ("since last night", "yesterday's update/upgrade", "this morning")
    low = raw_ticket.lower()
    for phrase, delta_h, conf in (
        ("last night", 12.0, 0.60),
        ("yesterday", 24.0, 0.55),
        ("weekend update", 48.0, 0.50),
        ("this morning", 4.0, 0.62),
    ):
        if phrase in low:
            utc_dt = anchor - timedelta(hours=delta_h)
            return {
                "issue_started_at_utc": utc_dt.isoformat().replace("+00:00", "Z"),
                "issue_ended_at_utc": None,
                "timezone_assumed": True,
                "timestamp_confidence": conf,
                "timestamp_raw_phrase": phrase,
                "log_search_window_utc": _window_for(utc_dt, conf),
                "missing_timestamp_prompt": None,
            }

    # 5. Missing timestamp fallback: widen around ticket creation anchor
    fallback_dt = anchor - timedelta(hours=2)
    return {
        "issue_started_at_utc": fallback_dt.isoformat().replace("+00:00", "Z"),
        "issue_ended_at_utc": None,
        "timezone_assumed": True,
        "timestamp_confidence": 0.25,
        "timestamp_raw_phrase": "",
        "log_search_window_utc": _window_for(fallback_dt, 0.25),
        "missing_timestamp_prompt": "Ask customer: when did the issue first occur, with timezone?",
    }


def classify_issue_categories(
    raw_ticket: str,
    component: str = "Unknown",
    concept_map_path: Any = None,
) -> tuple[list[dict[str, Any]], str]:
    """
    Enhancement 5B: Classify ticket into one or more categories with confidence scores.
    Uses concept_map category tags + rule/keyword heuristics.
    """
    low = raw_ticket.lower()
    scores: dict[str, float] = {cat: 0.0 for cat in CATEGORY_KEYWORDS}

    for cat, kws in CATEGORY_KEYWORDS.items():
        hits = sum(1 for kw in kws if kw in low)
        if hits:
            scores[cat] += min(0.85, 0.35 + 0.16 * hits)

    # Concept map category alignment
    cmap_file = concept_map_path or (DATA_DIR / "concept_map.json")
    if cmap_file.exists():
        try:
            mappings = json.loads(cmap_file.read_text(encoding="utf-8")).get("mappings", [])
            for entry in mappings:
                phrase = entry.get("phrase", "").lower()
                cat = entry.get("category")
                if phrase and phrase in low and cat in scores:
                    scores[cat] += 0.25
        except Exception:
            pass

    # Component hint tie-breaker
    comp_low = component.lower()
    if comp_low == "auth" and scores["AUTHENTICATION_ISSUE"] > 0:
        scores["AUTHENTICATION_ISSUE"] += 0.15
    elif comp_low == "reporting" and scores["PARSING_ERROR"] == 0 and scores["UI_BROKEN"] == 0:
        scores["PARSING_ERROR"] += 0.20

    ranked = [
        {"category": cat, "confidence": round(min(0.98, val), 2)}
        for cat, val in sorted(scores.items(), key=lambda kv: -kv[1])
        if val >= 0.30
    ]
    if not ranked:
        ranked = [{"category": "OTHER", "confidence": 0.50}]

    return ranked[:3], ranked[0]["category"]

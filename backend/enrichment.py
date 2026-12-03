"""
Enhancement 4: Case Identity Enrichment Service with pluggable ContextConnectors.

Primary identity fields:
  customer_code, customer_id, region, source_version, source_url, project_id

Connectors:
  - minime    (customer directory & regional tenant registry)
  - c4        (customer entitlements, version & project registry)
  - malachite (deployment topology, source URL & runtime version)

Each connector separates:
  (a) MOCK implementation backed by data/mock_internal/<name>.json
  (b) Real API stub reading <NAME>_URL / <NAME>_TOKEN from env vars (with TODOs)
"""

from __future__ import annotations

import json
import os
import time
from abc import ABC, abstractmethod
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.config import CONFIG_DIR, DATA_DIR

MOCK_INTERNAL_DIR = DATA_DIR / "mock_internal"
AUDIT_LOG_PATH = DATA_DIR / "audit_log.json"
IDENTITY_FIELDS = (
    "customer_code",
    "customer_id",
    "region",
    "source_version",
    "source_url",
    "project_id",
)


def load_enrichment_config() -> dict[str, Any]:
    path = CONFIG_DIR / "enrichment_config.json"
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def append_audit_event(event: dict[str, Any]) -> None:
    """Append an enrichment/triage audit event (secrets never logged)."""
    AUDIT_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    if AUDIT_LOG_PATH.exists():
        try:
            data = json.loads(AUDIT_LOG_PATH.read_text(encoding="utf-8"))
        except Exception:
            data = {"events": []}
    else:
        data = {"events": []}
    data.setdefault("events", []).append(event)
    # Cap audit log growth to last 500 entries in prototype
    if len(data["events"]) > 500:
        data["events"] = data["events"][-500:]
    AUDIT_LOG_PATH.write_text(json.dumps(data, indent=2), encoding="utf-8")


class ContextConnector(ABC):
    """Base interface for internal identity/context connectors."""

    name: str = "base"

    @abstractmethod
    def can_resolve(self, known_fields: dict[str, str]) -> list[str]:
        """Return list of missing fields this connector can attempt to resolve."""

    @abstractmethod
    def fetch(self, known_fields: dict[str, str]) -> dict[str, dict[str, Any]]:
        """
        Resolve fields from known_fields.
        Returns {field: {"value": str, "confidence": float, "source": str, "fetched_at": str}}.
        """


class _BaseMockableConnector(ContextConnector):
    """Shared mock/real-stub scaffolding for minime, c4, and malachite."""

    mock_filename: str = ""
    env_url_key: str = ""
    env_token_key: str = ""
    lookup_keys: tuple[str, ...] = ()
    resolvable_fields: tuple[str, ...] = ()

    def __init__(self) -> None:
        self.base_url = os.getenv(self.env_url_key, "").strip()
        self._token = os.getenv(self.env_token_key, "").strip()
        self.records: list[dict[str, Any]] = self._load_mock_records()

    def _load_mock_records(self) -> list[dict[str, Any]]:
        path = MOCK_INTERNAL_DIR / self.mock_filename
        if not path.exists():
            return []
        with path.open("r", encoding="utf-8") as fh:
            return list(json.load(fh))

    def can_resolve(self, known_fields: dict[str, str]) -> list[str]:
        has_key = any(known_fields.get(k) for k in self.lookup_keys)
        if not has_key:
            return []
        return [f for f in self.resolvable_fields if not known_fields.get(f)]

    def _fetch_real_stub(self, known_fields: dict[str, str]) -> dict[str, dict[str, Any]]:
        """
        Stub for real internal API integration.
        Reads base URL and bearer token from env vars; falls back gracefully until wired.
        """
        # TODO: Replace with authenticated httpx.get(f"{self.base_url}/v1/lookup", headers=...)
        # Do NOT invent real endpoints or credentials here.
        raise NotImplementedError(
            f"Real connector '{self.name}' endpoint not implemented; set enrichment_mode='mock'."
        )

    def _fetch_mock(self, known_fields: dict[str, str]) -> dict[str, dict[str, Any]]:
        # Simulate tool error when explicit test sentinel CUST-ERR / PRJ-ERR is passed
        if known_fields.get("customer_id") == "CUST-ERR" or known_fields.get("project_id") == "PRJ-ERR":
            raise TimeoutError(f"{self.name} timed out after 1500ms")

        now_iso = datetime.now(timezone.utc).isoformat()
        matched: dict[str, Any] | None = None
        for rec in self.records:
            for key in self.lookup_keys:
                kv = (known_fields.get(key) or "").strip()
                if kv and str(rec.get(key, "")).strip().lower() == kv.lower():
                    matched = rec
                    break
            if matched:
                break

        if not matched:
            return {}

        out: dict[str, dict[str, Any]] = {}
        for field in self.resolvable_fields:
            val = matched.get(field)
            if val:
                out[field] = {
                    "value": str(val),
                    "confidence": float(matched.get("confidence", 0.92)),
                    "source": self.name,
                    "fetched_at": now_iso,
                }
        return out

    def fetch(self, known_fields: dict[str, str]) -> dict[str, dict[str, Any]]:
        cfg = load_enrichment_config()
        mode = cfg.get("enrichment_mode", "mock")
        if mode == "real" and self.base_url and self._token:
            return self._fetch_real_stub(known_fields)
        return self._fetch_mock(known_fields)


class MiniMeConnector(_BaseMockableConnector):
    """minime: Customer identity directory (customer_id <-> customer_code, region, project_id)."""

    name = "minime"
    mock_filename = "minime.json"
    env_url_key = "MINIME_URL"
    env_token_key = "MINIME_TOKEN"
    lookup_keys = ("customer_id", "customer_code", "project_id")
    resolvable_fields = ("customer_code", "customer_id", "region", "project_id")


class C4Connector(_BaseMockableConnector):
    """c4: Customer entitlement & project mapping (customer_code/project_id -> version, region)."""

    name = "c4"
    mock_filename = "c4.json"
    env_url_key = "C4_URL"
    env_token_key = "C4_TOKEN"
    lookup_keys = ("customer_code", "customer_id", "project_id")
    resolvable_fields = ("customer_id", "customer_code", "project_id", "source_version", "region")


class MalachiteConnector(_BaseMockableConnector):
    """malachite: Deployment & runtime topology (project_id/source_url -> source_url, source_version, region)."""

    name = "malachite"
    mock_filename = "malachite.json"
    env_url_key = "MALACHITE_URL"
    env_token_key = "MALACHITE_TOKEN"
    lookup_keys = ("project_id", "source_url")
    resolvable_fields = ("project_id", "source_url", "source_version", "region")


def mask_sensitive_fields(text: str, fields: dict[str, str]) -> str:
    """Privacy guard: mask customer_id and customer_code before sending text to an LLM."""
    masked = text
    for key, placeholder in (("customer_id", "[CUSTOMER_ID]"), ("customer_code", "[CUSTOMER_CODE]")):
        val = (fields.get(key) or "").strip()
        if val and len(val) >= 3:
            masked = masked.replace(val, placeholder)
    return masked


class EnrichmentService:
    """
    Iteratively resolves missing case identity fields across minime, c4, and malachite,
    handling partial results, tool failures, and conflicting values explicitly.
    """

    def __init__(self) -> None:
        self.connectors: dict[str, ContextConnector] = {
            "minime": MiniMeConnector(),
            "c4": C4Connector(),
            "malachite": MalachiteConnector(),
        }

    def enrich(self, provided_fields: dict[str, str | None]) -> dict[str, Any]:
        cfg = load_enrichment_config()
        max_rounds = int(cfg.get("max_resolution_rounds", 3))
        priority_map: dict[str, list[str]] = cfg.get("field_priority", {})

        # Track status per field
        field_states: dict[str, dict[str, Any]] = {}
        known: dict[str, str] = {}
        for f in IDENTITY_FIELDS:
            val = (provided_fields.get(f) or "").strip()
            if val:
                known[f] = val
                field_states[f] = {
                    "field": f,
                    "value": val,
                    "status": "provided",
                    "source": "intake",
                    "fetched_at": None,
                    "candidates": [],
                }
            else:
                field_states[f] = {
                    "field": f,
                    "value": "",
                    "status": "missing",
                    "source": None,
                    "fetched_at": None,
                    "candidates": [],
                }

        errors: list[str] = []
        audit_calls: list[dict[str, Any]] = []
        # Collect all tool-returned values per field across rounds to surface conflicts
        proposals: dict[str, list[dict[str, Any]]] = {f: [] for f in IDENTITY_FIELDS}

        for _round in range(max_rounds):
            eligible = [
                conn for conn in self.connectors.values() if conn.can_resolve(known)
            ]
            if not eligible:
                break

            made_progress = False
            with ThreadPoolExecutor(max_workers=len(eligible)) as pool:
                fut_map = {
                    conn.name: pool.submit(self._timed_fetch, conn, dict(known))
                    for conn in eligible
                }
                for cname, fut in fut_map.items():
                    res, latency_ms, err = fut.result()
                    input_keys = [k for k, v in known.items() if v]
                    audit_entry = {
                        "tool": cname,
                        "input_keys": input_keys,
                        "outcome": "error" if err else ("hit" if res else "miss"),
                        "resolved_fields": list(res.keys()) if res else [],
                        "latency_ms": round(latency_ms, 2),
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    }
                    audit_calls.append(audit_entry)
                    append_audit_event({"type": "enrichment_call", **audit_entry})

                    if err:
                        errors.append(f"Could not resolve missing fields from {cname}: {err}")
                        continue

                    for field, item in res.items():
                        if field_states[field]["status"] == "provided":
                            continue
                        # Avoid duplicate identical proposals from the same source
                        if not any(
                            p["source"] == item["source"] and p["value"] == item["value"]
                            for p in proposals[field]
                        ):
                            proposals[field].append(item)

            # Reconcile proposals into field_states & feed resolved fields back into `known`
            for field in IDENTITY_FIELDS:
                if field_states[field]["status"] == "provided":
                    continue
                props = proposals[field]
                if not props:
                    continue
                distinct_vals = {p["value"] for p in props}
                if len(distinct_vals) > 1:
                    field_states[field] = {
                        "field": field,
                        "value": "",
                        "status": "conflicting",
                        "source": ", ".join(p["source"] for p in props),
                        "fetched_at": props[-1]["fetched_at"],
                        "candidates": props,
                    }
                else:
                    # Pick preferred source by priority config
                    pref_order = priority_map.get(field, [])
                    chosen = sorted(
                        props,
                        key=lambda p: pref_order.index(p["source"])
                        if p["source"] in pref_order
                        else 99,
                    )[0]
                    if not known.get(field):
                        known[field] = chosen["value"]
                        made_progress = True
                    field_states[field] = {
                        "field": field,
                        "value": chosen["value"],
                        "status": "auto_filled",
                        "source": chosen["source"],
                        "fetched_at": chosen["fetched_at"],
                        "candidates": props,
                    }

            if not made_progress:
                break

        missing_questions: list[str] = []
        for f, st in field_states.items():
            if st["status"] == "missing":
                missing_questions.append(
                    f"Ask customer or check account records for missing {f.replace('_', ' ')}."
                )
            elif st["status"] == "conflicting":
                opts = " vs ".join(f"{c['value']} ({c['source']})" for c in st["candidates"])
                missing_questions.append(
                    f"Resolve conflicting {f.replace('_', ' ')}: {opts}."
                )

        return {
            "fields": field_states,
            "resolved_values": known,
            "errors": errors,
            "audit_calls": audit_calls,
            "missing_questions": missing_questions,
        }

    def _timed_fetch(
        self, conn: ContextConnector, known: dict[str, str]
    ) -> tuple[dict[str, dict[str, Any]], float, str | None]:
        t0 = time.perf_counter()
        try:
            res = conn.fetch(known)
            return res, (time.perf_counter() - t0) * 1000.0, None
        except Exception as exc:
            return {}, (time.perf_counter() - t0) * 1000.0, str(exc)

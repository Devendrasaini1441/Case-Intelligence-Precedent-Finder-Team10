"""
Unified multi-source ingestion layer.

Loads the four JSON repositories (resolved_cases, open_cases, bugs, playbooks),
normalizes text representations for semantic embedding and BM25 lexical indexing,
and provides direct record lookup for source citations.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from backend.config import DATA_DIR
from backend.models import SourceType

SOURCE_FILES: dict[SourceType, str] = {
    "resolved_cases": "resolved_cases.json",
    "open_cases": "open_cases.json",
    "bugs": "bugs.json",
    "playbooks": "playbooks.json",
}


@dataclass
class IndexedDocument:
    """Unified representation of a record from any of the four sources."""

    id: str
    source_type: SourceType
    title: str
    component: str
    versions: list[str]
    fixed_in_version: str | None
    status: str
    region: str
    sub_region: str
    semantic_text: str
    lexical_text: str
    raw: dict[str, Any]


def _build_semantic_text(source_type: SourceType, rec: dict[str, Any]) -> str:
    """Compose rich text emphasizing symptoms, technical titles, and root causes."""
    if source_type == "resolved_cases":
        sigs = " ".join(rec.get("error_signatures", []))
        return (
            f"{rec.get('title', '')}. Component: {rec.get('component', '')}. "
            f"Version: {rec.get('product_version', '')}. "
            f"Customer symptom: {rec.get('customer_description', '')} "
            f"Error signatures: {sigs}. "
            f"Resolution: {rec.get('resolution_summary', '')}"
        )
    if source_type == "open_cases":
        return (
            f"{rec.get('title', '')}. Component: {rec.get('component', '')}. "
            f"Version: {rec.get('version', '')}. "
            f"Customer symptom: {rec.get('customer_description', '')} "
            f"TSR notes: {rec.get('notes', '')}"
        )
    if source_type == "bugs":
        symptoms_txt = " ".join(rec.get("customer_symptom_phrases", []))
        return (
            f"{rec.get('title', '')}. {rec.get('technical_title', '')}. "
            f"Component: {rec.get('component', '')}. "
            f"Customer symptoms: {symptoms_txt}. "
            f"Root cause: {rec.get('root_cause', '')} "
            f"Workaround: {rec.get('workaround', '')}"
        )
    # playbooks
    steps_txt = " ".join(rec.get("steps", []))
    symptoms_txt = " ".join(rec.get("customer_symptom_phrases", []))
    return (
        f"{rec.get('title', '')}. Type: {rec.get('type', '')}. "
        f"Component: {rec.get('component', '')}. "
        f"Customer symptoms: {symptoms_txt}. "
        f"Prerequisites: {rec.get('prerequisites', '')}. "
        f"Steps: {steps_txt}"
    )


def _build_lexical_text(source_type: SourceType, rec: dict[str, Any]) -> str:
    """Compose exact-match searchable text including IDs, error codes, versions, and commands."""
    parts = [
        rec.get("id", ""),
        rec.get("title", ""),
        rec.get("component", ""),
        " ".join(rec.get("affected_versions", [])),
    ]
    if source_type == "resolved_cases":
        parts.extend([
            rec.get("product_version", ""),
            " ".join(rec.get("error_signatures", [])),
            rec.get("customer_description", ""),
            rec.get("resolution_summary", ""),
            rec.get("linked_bug") or "",
            rec.get("linked_playbook") or "",
        ])
    elif source_type == "open_cases":
        parts.extend([
            rec.get("version", ""),
            rec.get("customer_description", ""),
            rec.get("notes", ""),
            rec.get("linked_bug") or "",
        ])
    elif source_type == "bugs":
        parts.extend([
            rec.get("technical_title", ""),
            " ".join(rec.get("customer_symptom_phrases", [])),
            rec.get("root_cause", ""),
            rec.get("workaround", ""),
            rec.get("fixed_in_version") or "",
        ])
    elif source_type == "playbooks":
        parts.extend([
            " ".join(rec.get("applicable_versions", [])),
            " ".join(rec.get("customer_symptom_phrases", [])),
            " ".join(rec.get("steps", [])),
            " ".join(rec.get("verification_steps", [])),
        ])
    return " ".join(str(p) for p in parts if p)


class KnowledgeRepository:
    """In-memory repository holding all four knowledge datasets."""

    def __init__(self) -> None:
        self.docs_by_source: dict[SourceType, list[IndexedDocument]] = {
            "resolved_cases": [],
            "open_cases": [],
            "bugs": [],
            "playbooks": [],
        }
        self.record_lookup: dict[tuple[SourceType, str], dict[str, Any]] = {}
        self.id_lookup: dict[str, tuple[SourceType, dict[str, Any]]] = {}
        self.load()

    def load(self) -> None:
        """Load and normalize records from all JSON files in data/."""
        self.record_lookup.clear()
        self.id_lookup.clear()
        for source_type, filename in SOURCE_FILES.items():
            path = DATA_DIR / filename
            with path.open("r", encoding="utf-8") as fh:
                records: list[dict[str, Any]] = json.load(fh)

            docs: list[IndexedDocument] = []
            for rec in records:
                versions = list(
                    rec.get("applicable_versions")
                    or rec.get("affected_versions")
                    or ([rec["product_version"]] if rec.get("product_version") else [])
                    or ([rec["version"]] if rec.get("version") else [])
                )
                doc = IndexedDocument(
                    id=rec["id"],
                    source_type=source_type,
                    title=rec.get("title") or rec.get("technical_title") or rec["id"],
                    component=rec.get("component", "Unknown"),
                    versions=versions,
                    fixed_in_version=rec.get("fixed_in_version"),
                    status=rec.get("status", "unknown"),
                    region=rec.get("region", "GLOBAL"),
                    sub_region=rec.get("sub_region", "global"),
                    semantic_text=_build_semantic_text(source_type, rec),
                    lexical_text=_build_lexical_text(source_type, rec),
                    raw=rec,
                )
                docs.append(doc)
                self.record_lookup[(source_type, doc.id)] = rec
                self.id_lookup[doc.id] = (source_type, rec)

            self.docs_by_source[source_type] = docs

        # Propagate linked_bug.fixed_in_version onto resolved_cases for consistent version drift checks
        bug_records = self.docs_by_source.get("bugs", [])
        bug_fixed_map = {b.id: b.fixed_in_version for b in bug_records if b.fixed_in_version}
        for doc in self.docs_by_source.get("resolved_cases", []):
            if not doc.fixed_in_version:
                lb = doc.raw.get("linked_bug")
                if lb and lb in bug_fixed_map:
                    doc.fixed_in_version = bug_fixed_map[lb]

    def get_record(self, source_type: SourceType, record_id: str) -> dict[str, Any] | None:
        return self.record_lookup.get((source_type, record_id))

    def get_by_id(self, record_id: str) -> tuple[SourceType, dict[str, Any]] | None:
        return self.id_lookup.get(record_id)

    def load_demo_tickets(self) -> list[dict[str, Any]]:
        path = DATA_DIR / "demo_tickets.json"
        with path.open("r", encoding="utf-8") as fh:
            return json.load(fh)

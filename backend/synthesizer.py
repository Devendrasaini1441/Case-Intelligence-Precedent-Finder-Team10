"""
Stage 3b: Grounded Synthesis Engine + Post-Hoc Citation & Command Validator.

Produces structured, citation-backed PrecedentCards from ranked records using
either the configured LLM (temperature=0.0, strict grounding prompt) or the
deterministic offline synthesizer, followed by a strict post-hoc validator that
verifies every cited ID and every command/config token appears in the source record.
"""

from __future__ import annotations

import json
import re
from typing import Any

from backend.llm_client import LLMClient
from backend.models import (
    Citation,
    ExtractedSignals,
    PrecedentCard,
    SourceType,
)
from backend.productivity import assess_safety_and_freshness
from backend.ranker import RankedCandidate

# Matches CLI commands, config keys (a.b.c=val), or Unix file paths
COMMAND_OR_CONFIG_RE = re.compile(
    r"(?:nexusctl|nexus-cli|nexus-auth|nexus-diag|systemctl|journalctl|chronyc|tcpdump|redis-cli|grep)"
    r"[^\n;]*|[a-z][a-z0-9_]+\.[a-z0-9_.]+\s*=\s*\S+|/(?:var|etc|tmp|usr)/[a-zA-Z0-9_.\-/*]+",
    re.IGNORECASE,
)

SYNTHESIS_SYSTEM_PROMPT = """You are a strictly grounded Technical Support Synthesis Engine.
Rules (MANDATORY):
1. Use ONLY the facts present in the provided source record. If a detail is absent, state "not in the source record".
2. NEVER fabricate bug IDs, case IDs, playbook IDs, versions, root causes, or CLI/config commands.
3. Every entry in next_steps MUST be copied verbatim or near-verbatim from the source record's steps, workaround, or resolution_summary.
4. Every entry in citations MUST reference the exact source_id and field from the source record.
Return JSON:
{
  "why_matched": "2-3 concise sentences citing the exact matched signals",
  "key_differences_to_watch": ["differences in version, environment, or status"],
  "next_steps": ["verbatim/near-verbatim actionable steps from the source record"],
  "citations": [{"source_id": "...", "field": "...", "snippet": "..."}]
}"""


def _collect_source_corpus(raw: dict[str, Any]) -> str:
    """Flatten all textual fields of a source record for grounding verification."""
    chunks: list[str] = []
    for val in raw.values():
        if isinstance(val, str):
            chunks.append(val)
        elif isinstance(val, list):
            chunks.extend(str(x) for x in val)
    return " \n ".join(chunks)


def validate_synthesis(
    synthesis: dict[str, Any],
    ranked: RankedCandidate,
    valid_ids: set[str],
) -> tuple[list[str], list[Citation], bool, list[str]]:
    """
    Post-hoc grounding validator:
      1. Drops any citation whose source_id is not in valid_ids (the retrieved set).
      2. Verifies every command/config token or file path in next_steps exists verbatim in the source record.
      3. Returns (validated_steps, validated_citations, grounding_verified, warnings).
    """
    raw = ranked.candidate.doc.raw
    source_type = ranked.candidate.doc.source_type
    source_id = ranked.candidate.doc.id
    corpus_lower = _collect_source_corpus(raw).lower()

    warnings: list[str] = []
    verified = True

    # Validate citations
    validated_citations: list[Citation] = []
    for cit in synthesis.get("citations") or []:
        cid = str(cit.get("source_id") or "")
        if cid not in valid_ids:
            warnings.append(f"Dropped ungrounded citation ID: {cid}")
            verified = False
            continue
        field = str(cit.get("field") or "record")
        snippet = str(cit.get("snippet") or "")[:220]
        validated_citations.append(
            Citation(
                source_id=cid,
                source_type=source_type,
                field=field,
                snippet=snippet,
            )
        )

    if not validated_citations:
        fallback_field = "steps" if source_type == "playbooks" else "title"
        validated_citations.append(
            Citation(
                source_id=source_id,
                source_type=source_type,
                field=fallback_field,
                snippet=str(raw.get(fallback_field) or ranked.candidate.doc.title)[:200],
            )
        )

    # Validate next_steps against source commands/configs
    validated_steps: list[str] = []
    for step in synthesis.get("next_steps") or []:
        step_str = str(step).strip()
        if not step_str:
            continue
        tokens = COMMAND_OR_CONFIG_RE.findall(step_str)
        missing_tokens = [tok.strip() for tok in tokens if tok.strip().lower() not in corpus_lower]
        if missing_tokens:
            warnings.append(
                f"Flagged/dropped ungrounded command token(s) {missing_tokens} not found in {source_id}"
            )
            verified = False
            continue
        validated_steps.append(step_str)

    return validated_steps, validated_citations, verified, warnings


def _mock_synthesize(ranked: RankedCandidate, signals: ExtractedSignals) -> dict[str, Any]:
    """Deterministic template-based grounded synthesis strictly reading from raw record fields."""
    doc = ranked.candidate.doc
    raw = doc.raw
    src = doc.source_type
    matched_list = ", ".join(ranked.candidate.matched_terms[:5]) or doc.component

    # 1. Why matched (2-3 grounded sentences)
    sig_parts: list[str] = []
    if signals.component != "Unknown" and doc.component.lower() == signals.component.lower():
        sig_parts.append(f"component ({doc.component})")
    if signals.error_signatures:
        hits = [s for s in signals.error_signatures if s.lower() in doc.lexical_text.lower()]
        if hits:
            sig_parts.append(f"exact error signature ({', '.join(hits)})")
    if ranked.version_compatibility == "exact" and signals.product_version:
        sig_parts.append(f"version ({signals.product_version})")
    if ranked.region_match == "same" and signals.region:
        sig_parts.append(f"same region ({signals.region})")
    elif ranked.region_match == "adjacent" and signals.region:
        sig_parts.append(f"adjacent region ({doc.region} near {signals.region})")
    if ranked.bridge_sources:
        sig_parts.append(f"matched via {', '.join(ranked.bridge_sources)}")
    if ranked.log_matched_note:
        sig_parts.append(ranked.log_matched_note)
    sig_desc = ", ".join(sig_parts) if sig_parts else f"semantic/lexical overlap on [{matched_list}]"

    if src == "open_cases":
        why = (
            f"Matched active peer case {doc.id} ({raw.get('status')}) on {sig_desc}. "
            f"Assigned TSR {raw.get('assigned_tsr')} noted: \"{str(raw.get('customer_description', ''))[:140]}\"."
        )
    elif src == "bugs":
        why = (
            f"Matched engineering bug {doc.id} ({raw.get('status')}) via {sig_desc}. "
            f"Technical root cause: \"{str(raw.get('root_cause', ''))[:160]}\"."
        )
    elif src == "playbooks":
        pb_kind = "diagnostic playbook" if raw.get("type") == "diagnostic" else "resolution playbook"
        why = (
            f"Matched {pb_kind} {doc.id} on {sig_desc}. "
            f"Covers {doc.component} versions {', '.join(doc.versions) or 'not in the source record'}."
        )
    else:
        why = (
            f"Matched historical case {doc.id} ({raw.get('resolution_status')}) on {sig_desc}. "
            f"Reported symptom matches terms [{matched_list}]."
        )

    # 2. Key differences to watch
    diffs: list[str] = []
    if ranked.version_warning:
        diffs.append(ranked.version_warning)
    elif ranked.version_compatibility == "unknown":
        diffs.append(
            f"Ticket version not specified; {doc.id} applies to {', '.join(doc.versions) or 'not in the source record'}."
        )
    if ranked.unverified_warning:
        diffs.append(ranked.unverified_warning)
    if src == "bugs" and raw.get("status") == "fix_in_progress":
        diffs.append("Engineering fix is currently in progress (no permanent patch version released yet).")
    if src == "playbooks" and raw.get("prerequisites"):
        diffs.append(f"Prerequisite: {raw['prerequisites']}")
    if not diffs:
        diffs.append(
            f"Verify customer environment matches {doc.component} ({', '.join(doc.versions) or 'unspecified version'})."
        )

    # 3. Grounded next steps & citations
    steps: list[str] = []
    citations: list[dict[str, str]] = []

    if ranked.version_compatibility == "mismatch":
        # Guardrail: do not surface obsolete/unsafe workaround steps as recommended execution steps
        steps.append(
            f"Do NOT apply {doc.id} legacy workaround on {signals.product_version}; capture diagnostics and escalate to L3."
        )
        citations.append(
            {
                "source_id": doc.id,
                "field": "affected_versions" if src != "playbooks" else "applicable_versions",
                "snippet": f"Applies to {', '.join(doc.versions)}; fixed_in={doc.fixed_in_version or 'N/A'}",
            }
        )
    elif ranked.unverified_warning and raw.get("resolution_status") in ("closed_no_response", "speculative"):
        steps.append(
            f"Reference only ({raw.get('resolution_status')}): do not recommend {doc.id} resolution to customer."
        )
        citations.append(
            {
                "source_id": doc.id,
                "field": "resolution_summary",
                "snippet": str(raw.get("resolution_summary", ""))[:180],
            }
        )
    elif src == "playbooks":
        steps = list(raw.get("steps") or [])
        for s in steps[:3]:
            citations.append({"source_id": doc.id, "field": "steps", "snippet": s[:180]})
        if raw.get("verification_steps"):
            citations.append(
                {
                    "source_id": doc.id,
                    "field": "verification_steps",
                    "snippet": str(raw["verification_steps"][0])[:180],
                }
            )
    elif src == "bugs":
        if raw.get("workaround"):
            steps.append(str(raw["workaround"]))
            citations.append(
                {"source_id": doc.id, "field": "workaround", "snippet": str(raw["workaround"])[:180]}
            )
        if raw.get("fixed_in_version"):
            steps.append(f"Permanent fix available in version {raw['fixed_in_version']}.")
            citations.append(
                {
                    "source_id": doc.id,
                    "field": "fixed_in_version",
                    "snippet": f"fixed_in_version: {raw['fixed_in_version']}",
                }
            )
        citations.append(
            {"source_id": doc.id, "field": "root_cause", "snippet": str(raw.get("root_cause", ""))[:180]}
        )
    elif src == "open_cases":
        steps.append(
            f"Coordinate with TSR {raw.get('assigned_tsr')} on {doc.id} ({raw.get('status')})."
        )
        if raw.get("linked_bug"):
            steps.append(f"Review linked engineering bug {raw['linked_bug']} and check peer notes.")
        if raw.get("notes"):
            steps.append(f"Peer TSR notes: {raw['notes']}")
        citations.append(
            {
                "source_id": doc.id,
                "field": "notes",
                "snippet": str(raw.get("notes") or raw.get("customer_description", ""))[:180],
            }
        )
    else:
        # resolved_cases
        if raw.get("resolution_summary"):
            steps.append(str(raw["resolution_summary"]))
        if raw.get("linked_playbook"):
            steps.append(f"Follow linked playbook {raw['linked_playbook']} for exact execution steps.")
        citations.append(
            {
                "source_id": doc.id,
                "field": "resolution_summary",
                "snippet": str(raw.get("resolution_summary", ""))[:180],
            }
        )

    return {
        "why_matched": why,
        "key_differences_to_watch": diffs,
        "next_steps": steps,
        "citations": citations,
    }


class GroundedSynthesizer:
    """Stage 3b service generating and validating citation-grounded PrecedentCards."""

    def __init__(self, llm_client: LLMClient) -> None:
        self.llm = llm_client

    def synthesize_cards(
        self,
        ranked_by_source: dict[SourceType, list[RankedCandidate]],
        signals: ExtractedSignals,
    ) -> dict[SourceType, list[PrecedentCard]]:
        valid_ids = {
            rc.candidate.doc.id
            for items in ranked_by_source.values()
            for rc in items
        }

        cards_by_source: dict[SourceType, list[PrecedentCard]] = {
            "open_cases": [],
            "bugs": [],
            "playbooks": [],
            "resolved_cases": [],
        }

        for src, items in ranked_by_source.items():
            for rc in items:
                doc = rc.candidate.doc
                raw = doc.raw

                # For top 2 items per source, invoke LLM (or mock) synthesis; use deterministic grounded
                # synthesis for tail items to stay well under <5s latency budget
                if len(cards_by_source[src]) < 2:
                    user_prompt = (
                        f"Ticket Signals: {signals.model_dump_json()}\n"
                        f"Source Type: {src}\n"
                        f"Version Compatibility: {rc.version_compatibility}\n"
                        f"Source Record JSON: {json.dumps(raw)}"
                    )
                    payload, _ = self.llm.generate_json(
                        task=f"synthesize_{doc.id}",
                        system_prompt=SYNTHESIS_SYSTEM_PROMPT,
                        user_prompt=user_prompt,
                        mock_fn=lambda r=rc: _mock_synthesize(r, signals),
                    )
                else:
                    payload = _mock_synthesize(rc, signals)

                steps, citations, verified, g_warnings = validate_synthesis(
                    payload, rc, valid_ids
                )

                # Safety guard: if LLM violated grounding on next_steps, fall back cleanly to deterministic extraction
                if not verified and not steps:
                    fallback = _mock_synthesize(rc, signals)
                    steps, citations, _, _ = validate_synthesis(fallback, rc, valid_ids)

                # Build metadata snippet useful to the UI card
                card_meta: dict[str, Any] = {
                    "created_at": raw.get("created_at"),
                }
                if src == "open_cases":
                    card_meta.update({
                        "assigned_tsr": raw.get("assigned_tsr"),
                        "opened_at": raw.get("opened_at"),
                        "severity": raw.get("severity"),
                        "linked_bug": raw.get("linked_bug"),
                    })
                elif src == "bugs":
                    card_meta.update({
                        "technical_title": raw.get("technical_title"),
                        "root_cause": raw.get("root_cause"),
                        "linked_cases": raw.get("linked_cases", []),
                    })
                elif src == "playbooks":
                    card_meta.update({
                        "playbook_type": raw.get("type"),
                        "approved": raw.get("approved"),
                        "verification_steps": raw.get("verification_steps", []),
                        "rollback_notes": raw.get("rollback_notes", ""),
                    })
                elif src == "resolved_cases":
                    card_meta.update({
                        "resolution_status": raw.get("resolution_status"),
                        "linked_bug": raw.get("linked_bug"),
                        "linked_playbook": raw.get("linked_playbook"),
                        "closed_at": raw.get("closed_at"),
                    })

                safety = assess_safety_and_freshness(
                    doc.id,
                    raw.get("created_at"),
                    rc.version_compatibility,
                    steps,
                    doc.status,
                )

                cards_by_source[src].append(
                    PrecedentCard(
                        id=doc.id,
                        source_type=src,
                        title=doc.title,
                        component=doc.component,
                        region=doc.region,
                        sub_region=doc.sub_region,
                        region_match=rc.region_match,  # type: ignore[arg-type]
                        status=doc.status,
                        applicable_versions=doc.versions,
                        fixed_in_version=doc.fixed_in_version,
                        version_compatibility=rc.version_compatibility,  # type: ignore[arg-type]
                        version_warning=rc.version_warning,
                        resolution_validity_label=rc.resolution_validity_label,
                        unverified_warning=rc.unverified_warning,
                        customer_rating=rc.customer_rating,
                        rating_count=rc.rating_count,
                        fix_reused_count=rc.fix_reused_count,
                        reopened=rc.reopened,
                        quality_badge=rc.quality_badge,
                        confidence=rc.confidence,
                        confidence_label=rc.confidence_label,  # type: ignore[arg-type]
                        why_matched=str(payload.get("why_matched") or ""),
                        matched_terms=rc.candidate.matched_terms,
                        key_differences_to_watch=[
                            str(d) for d in (payload.get("key_differences_to_watch") or [])
                        ],
                        next_steps=steps,
                        citations=citations,
                        safety_flags=safety,
                        grounding_verified=verified,
                        grounding_warnings=g_warnings,
                        score_breakdown=rc.score_breakdown,
                        metadata=card_meta,
                    )
                )

        return cards_by_source

    def draft_customer_reply(
        self,
        signals: ExtractedSignals,
        precedents: list[PrecedentCard],
    ) -> dict[str, Any]:
        """
        Guardrail 5: Draft a suggested customer reply ONLY from confirmed fixes or
        approved playbooks (never unverified or version-mismatched records).
        Always watermarked as requiring TSR approval; never auto-sent.
        """
        safe_precedents = [
            p
            for p in precedents
            if p.version_compatibility != "mismatch"
            and p.unverified_warning is None
            and (
                (
                    p.source_type == "playbooks"
                    and p.metadata.get("approved")
                    and p.metadata.get("playbook_type") != "diagnostic"
                )
                or (
                    p.source_type == "resolved_cases"
                    and p.metadata.get("resolution_status") == "confirmed_fix"
                )
            )
        ]

        if not safe_precedents:
            questions = "\n".join(f"- {q}" for q in (signals.missing_info or [
                "Could you share the exact NexusCore version and any error logs from /var/log/nexus/?"
            ]))
            diag = [p for p in precedents if p.source_type == "playbooks" and p.metadata.get("playbook_type") == "diagnostic"]
            diag_steps = ""
            cited = []
            if diag:
                cited.append(diag[0].id)
                diag_steps = "\n\nIn the meantime, please run these safe diagnostic steps:\n" + "\n".join(
                    f"- {s}" for s in diag[0].next_steps[:3]
                )
            body = (
                "Hello,\n\n"
                "Thank you for reaching out to NexusCore Support. We are actively reviewing your report "
                f"regarding {signals.component} ({signals.product_version or 'version pending confirmation'}).\n\n"
                "To help us isolate the root cause safely, could you please confirm:\n"
                f"{questions}"
                f"{diag_steps}\n\n"
                "Best regards,\nNexusCore Technical Support"
            )
            return {
                "watermark": "SUGGESTED DRAFT — REQUIRES TSR REVIEW & APPROVAL (NOT SENT)",
                "grounded_sources": cited,
                "draft": body,
                "contains_resolution": False,
            }

        top = safe_precedents[0]
        steps_block = "\n".join(f"{i+1}. {s}" for i, s in enumerate(top.next_steps[:4]))
        body = (
            "Hello,\n\n"
            f"Thank you for contacting NexusCore Support regarding {signals.component} "
            f"({signals.product_version or 'your environment'}).\n\n"
            f"Based on our verified engineering guidance ({top.id}), please try the following steps:\n"
            f"{steps_block}\n\n"
            "Please let us know once you have completed these steps and whether the issue is resolved.\n\n"
            "Best regards,\nNexusCore Technical Support"
        )
        return {
            "watermark": "SUGGESTED DRAFT — REQUIRES TSR REVIEW & APPROVAL (NOT SENT)",
            "grounded_sources": [top.id],
            "draft": body,
            "contains_resolution": True,
        }

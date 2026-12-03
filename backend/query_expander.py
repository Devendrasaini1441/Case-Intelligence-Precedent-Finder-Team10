"""
Enhancement 2: Layered QueryExpander for bridging customer-to-engineering vocabulary gaps.

Implements toggleable layers:
  1. Rule-based normalization
  2. Curated synonym/concept map (data/concept_map.json)
  3. Index-time enrichment support (customer_symptom_phrases on bugs/playbooks)
  4. Case->bug/playbook bridge (handled during ranking in ranker.py)
  5. Optional LLM query rewrite (when LLM_MODE != mock)
  6. Learned TSR expansions (data/learned_associations.json)
  7. Configurable embedding backend (tfidf vs sentence_transformers)
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from backend.config import DATA_DIR, get_ranking_config
from backend.llm_client import LLMClient
from backend.models import ExtractedSignals

CONCEPT_MAP_PATH = DATA_DIR / "concept_map.json"
LEARNED_ASSOC_PATH = DATA_DIR / "learned_associations.json"

STOPWORDS = {
    "the", "and", "for", "with", "that", "this", "when", "from", "after", "our",
    "your", "have", "they", "what", "into", "just", "very", "after", "says",
}


class LearnedAssociationStore:
    """Persists confirmed customer-phrase -> record ID associations."""

    def __init__(self, path: Path | None = None) -> None:
        self.path = path or LEARNED_ASSOC_PATH
        self._ensure()

    def _ensure(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if not self.path.exists():
            self.path.write_text(json.dumps({"associations": []}, indent=2), encoding="utf-8")

    def _read(self) -> dict[str, Any]:
        self._ensure()
        with self.path.open("r", encoding="utf-8") as fh:
            return json.load(fh)

    def record_association(self, phrase: str, item_id: str, component: str = "") -> None:
        clean = phrase.strip().lower()
        if not clean or not item_id:
            return
        tokens = [t for t in re.findall(r"[a-z0-9_.\-]{3,}", clean) if t not in STOPWORDS][:12]
        if not tokens:
            return
        data = self._read()
        data.setdefault("associations", []).append({
            "item_id": item_id,
            "component": component,
            "phrase": clean[:180],
            "tokens": tokens,
        })
        with self.path.open("w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2)

    def match_boosts(self, query_text: str) -> tuple[dict[str, float], list[dict[str, Any]]]:
        """Return per-item boost scores and matched debug entries."""
        q_tokens = {t for t in re.findall(r"[a-z0-9_.\-]{3,}", query_text.lower()) if t not in STOPWORDS}
        if not q_tokens:
            return {}, []

        data = self._read()
        boosts: dict[str, float] = {}
        matches: list[dict[str, Any]] = []
        for assoc in data.get("associations", []):
            a_tokens = set(assoc.get("tokens") or [])
            overlap = sorted(q_tokens & a_tokens)
            if len(overlap) >= 2:
                ratio = len(overlap) / max(1, len(a_tokens))
                val = round(min(0.14, 0.04 + 0.12 * ratio), 4)
                iid = assoc["item_id"]
                if val > boosts.get(iid, 0.0):
                    boosts[iid] = val
                matches.append({"item_id": iid, "overlap": overlap, "boost": val})
        return boosts, matches


class QueryExpander:
    """Layered vocabulary-gap expander returning expanded query + per-layer debug trace."""

    def __init__(self, llm_client: LLMClient) -> None:
        self.llm = llm_client
        self.concept_map = self._load_concept_map()
        self.learned_store = LearnedAssociationStore()

    def _load_concept_map(self) -> list[dict[str, Any]]:
        if not CONCEPT_MAP_PATH.exists():
            return []
        with CONCEPT_MAP_PATH.open("r", encoding="utf-8") as fh:
            return list(json.load(fh).get("mappings", []))

    def expand(
        self,
        raw_ticket: str,
        signals: ExtractedSignals,
    ) -> dict[str, Any]:
        cfg = get_ranking_config().get("query_expansion_layers", {})
        use_rules = cfg.get("rule_normalization", True)
        use_concept = cfg.get("concept_map", True)
        use_llm = cfg.get("llm_rewrite", True)
        use_learned = cfg.get("learned_expansions", True)

        layers_trace: list[dict[str, Any]] = []
        added_terms: list[str] = []

        # Layer 1: Rule-based normalization
        normalized_text = re.sub(r"\s+", " ", raw_ticket.lower()).strip()
        if use_rules:
            rule_terms = [
                signals.normalized_technical_query,
                *signals.symptoms,
                *signals.error_signatures,
            ]
            rule_terms = [t for t in rule_terms if t]
            layers_trace.append({
                "layer": "1. Rule-Based Normalization",
                "enabled": True,
                "contributed": [signals.normalized_technical_query[:120]] if signals.normalized_technical_query else [],
            })
            added_terms.extend(rule_terms)

        # Layer 2: Curated concept / synonym map
        concept_hits: list[str] = []
        matched_phrases: list[str] = []
        if use_concept:
            combined_low = f"{normalized_text} {' '.join(signals.symptoms).lower()}"
            for entry in self.concept_map:
                phrase = entry.get("phrase", "").lower()
                if phrase and phrase in combined_low:
                    matched_phrases.append(phrase)
                    for term in entry.get("terms", []):
                        if term not in concept_hits:
                            concept_hits.append(term)
            added_terms.extend(concept_hits)
            layers_trace.append({
                "layer": "2. Concept & Synonym Map",
                "enabled": True,
                "matched_phrases": matched_phrases[:8],
                "contributed": concept_hits[:10],
            })

        # Layer 5: Optional LLM query rewrite (skips gracefully in mock mode)
        llm_keywords: list[str] = []
        if use_llm and self.llm.active_mode != "mock":
            payload, _ = self.llm.generate_json(
                task="query_rewrite",
                system_prompt=(
                    "Rewrite the customer symptom into 5-8 concise engineering search keywords "
                    "(module names, failure modes, protocols). Return JSON: {\"keywords\": [\"...\"]}."
                ),
                user_prompt=f"Component: {signals.component}\nTicket: {raw_ticket}",
                mock_fn=lambda: {"keywords": []},
            )
            llm_keywords = [str(k) for k in (payload.get("keywords") or [])[:8]]
            added_terms.extend(llm_keywords)
        layers_trace.append({
            "layer": "5. LLM Query Rewrite (optional)",
            "enabled": use_llm and self.llm.active_mode != "mock",
            "contributed": llm_keywords,
        })

        # Layer 6: Learned TSR associations
        learned_boosts: dict[str, float] = {}
        learned_matches: list[dict[str, Any]] = []
        if use_learned:
            learned_boosts, learned_matches = self.learned_store.match_boosts(raw_ticket)
        layers_trace.append({
            "layer": "6. Learned TSR Associations",
            "enabled": use_learned,
            "contributed": [f"{m['item_id']} (+{m['boost']:.2f})" for m in learned_matches[:5]],
        })

        expanded_query = " ".join(dict.fromkeys(str(t) for t in added_terms if t))
        return {
            "expanded_query": expanded_query,
            "concept_terms": concept_hits,
            "learned_boosts": learned_boosts,
            "layers_trace": layers_trace,
        }

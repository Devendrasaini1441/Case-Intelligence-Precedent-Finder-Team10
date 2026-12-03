# Case & Precedent Finder Assistant

An AI-assisted triage companion for Technical Support Representatives (TSRs). Given a newly arrived customer ticket, it enriches case identity from internal tools, parses UTC timestamps & issue categories, bridges vocabulary gaps across 7 layers, searches four repositories + telemetry logs in parallel, and surfaces a ranked, version-aware, citation-grounded briefing.

> **Core Principle:** *"Every output is grounded in a cited record or log line, and when we don't know, we say so."*

---

## Capabilities Overview
- **Enhancement 1 — Region-Aware Ranking & Hotspots**: Soft region boost (`NA`, `EMEA`, `APAC`, `LATAM`), region filter + "Same region only" toggle, `REGIONAL_INCIDENT` alert banners, and 7-day Region Hotspot summary.
- **Enhancement 2 — Layered `QueryExpander`**: Rule normalization + `data/concept_map.json` (45+ symptom-to-failure mappings) + `customer_symptom_phrases[]` index enrichment + Case→Bug/Playbook bridge + optional LLM rewrite + `data/learned_associations.json` + pluggable `tfidf_hybrid` / `all-MiniLM-L6-v2` embeddings, with a **"How We Matched"** UI debug panel.
- **Enhancement 3 — Bayesian CSAT Quality Weighting**: Combines normalized `customer_rating`, `fix_reused_count`, and `reopened` penalties (`Proven fix` vs. `Low customer satisfaction, verify before use`). **Hard rule:** ratings never override `version_mismatch` or `unverified` status.
- **Enhancement 4 — Case Identity Enrichment (`minime`, `c4`, `malachite`)**: Pluggable `ContextConnector` adapters resolving `customer_code`, `customer_id`, `region`, `source_version`, `source_url`, and `project_id` before retrieval, surfacing conflicts explicitly and masking customer IDs before LLM calls.
- **Enhancement 5 — UTC Timestamps, Categories & Log Correlation**: Converts named timezones (`IST`, `EST`, `UTC`) and relative phrases into UTC windows, classifies across 6 failure categories, correlates deduplicated & secret-redacted logs + `change_events.json`, flags start-time contradictions, and feeds log error signatures back into ranking.
- **Enhancement 6 — TSR Productivity Suite**: 4-line Triage Summary TL;DR, watermarked Escalation Assistant, prioritized Info-Gap Checklist, unified UTC Timeline, Cluster View, stale/risky-step Safety Flags, Recurring Gap Detector (`data/gap_tracker.json`), audit trail (`data/audit_log.json`), and session time-saved counter.

---

## Quick Start

```bash
# 1. Copy env defaults (offline-safe LLM_MODE=mock, EMBEDDING_BACKEND=tfidf)
cp .env.example .env

# 2. Seed all synthetic datasets, mock internal tables, and mock logs
python scripts/seed_data.py

# 3. Build frontend production bundle (pre-built in frontend/dist)
cd frontend && npm install && npm run build && cd ..

# 4. Start unified FastAPI + React console at http://localhost:8000
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

---

## Hybrid Ranking Formula (`config/ranking_weights.json`)
```text
score = 0.34 * semantic
      + 0.20 * lexical_error_overlap
      + 0.15 * version_alignment
      + 0.11 * resolution_validity
      + 0.08 * resolution_quality (Bayesian CSAT + reuse - reopen penalty; never overrides mismatch/unverified)
      + 0.07 * region_alignment
      + 0.05 * recency (open_cases)
      + component_boost (0.08) + category_boost (0.05) + log_signature_boost (0.14)
      + feedback_boost (<=0.15) + bridge_boost (<=0.14) + learned_boost (<=0.14)
      - version_mismatch_penalty (0.22)
```

---

## Evaluation & Verification
```bash
python evaluation/run_eval.py
python scripts/test_feedback_loop.py
python scripts/test_retrieval.py
```

Key artifacts:
- [evaluation/coverage_matrix.md](file:///c:/Users/GenAIAHMGPUSR45/Documents/Project/evaluation/coverage_matrix.md) & [evaluation/coverage_matrix.csv](file:///c:/Users/GenAIAHMGPUSR45/Documents/Project/evaluation/coverage_matrix.csv)
- [docs/architecture.md](file:///c:/Users/GenAIAHMGPUSR45/Documents/Project/docs/architecture.md) & [docs/architecture_one_pager.md](file:///c:/Users/GenAIAHMGPUSR45/Documents/Project/docs/architecture_one_pager.md)
- [docs/framework.md](file:///c:/Users/GenAIAHMGPUSR45/Documents/Project/docs/framework.md)
- [docs/demo_script.md](file:///c:/Users/GenAIAHMGPUSR45/Documents/Project/docs/demo_script.md)

# Case & Precedent Finder Assistant

An AI-assisted triage companion for Technical Support Representatives (TSRs). Given a newly arrived customer ticket, it extracts diagnostic signals, searches four disconnected repositories in parallel (**Active Open Cases**, **Known Bugs**, **Troubleshooting Playbooks**, and **Historical Resolved Cases**), and produces a ranked, version-aware, citation-grounded briefing in under 5 seconds.

> **Core Principle:** *"Every output is grounded in a cited record, and when we don't know, we say so."*

---

## Features
- **Stage 1 — Signal Extraction**: LLM JSON extraction (`temperature=0.0`) + deterministic regex entity extraction (versions, error codes, percentages) + conversational noise stripping. Editable signal chips let TSRs refine version/component/symptoms and re-run search.
- **Stage 2 — Parallel Multi-Source Retrieval**: Searches all 4 repositories concurrently via `asyncio` using a pluggable `EmbeddingBackend` (`tfidf_hybrid` offline default or `sentence-transformers/all-MiniLM-L6-v2` + FAISS/numpy cosine) fused with `BM25Okapi` via Reciprocal Rank Fusion (RRF).
- **Stage 3 — Hybrid Ranking & Grounded Synthesis**: Combines semantic similarity, lexical/error overlap, version alignment, resolution validity, recency, and TSR feedback boosts, enforced by a post-hoc citation and CLI-command validator.
- **5 Built-in Guardrails**:
  1. **Active Incident & Emerging Cluster Banners** when peer open cases match (`>= 1` / `>= 2`).
  2. **Version Drift / Mismatch Warnings** penalizing and flagging obsolete `v3.x` workarounds on `v4.x` tickets.
  3. **Unverified / No-Response Down-Ranking** visibly warning TSRs not to recommend speculative resolutions.
  4. **Novel-Issue Fallback** suppressing root-cause fabrication and surfacing only diagnostic data-collection playbooks + missing-info questions.
  5. **Human-in-the-Loop Drafts** watermarked for TSR approval with zero auto-send or auto-bug-modification.

---

## Quick Start (One-Command Backend + UI)

### 1. Environment Setup
```bash
# Copy environment template (defaults to offline-safe LLM_MODE=mock and EMBEDDING_BACKEND=tfidf)
cp .env.example .env

# Install Python dependencies (optional if using existing Python 3.11+ environment)
pip install -r requirements.txt

# Seed/verify synthetic datasets (~26-28 records per source + 8 demo tickets)
python scripts/seed_data.py
```

### 2. Build Frontend & Run Unified Server
```bash
cd frontend
npm install
npm run build
cd ..

# Starts FastAPI + serves the built React console at http://localhost:8000
uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

*(For frontend hot-reload during development, run `uvicorn backend.main:app --reload --port 8000` in one terminal and `cd frontend && npm run dev` in another at `http://localhost:5173`.)*

---

## Configuration (`.env`)
| Variable | Default | Options |
|---|---|---|
| `LLM_MODE` | `mock` | `mock` \| `gemini` \| `openai` \| `anthropic` |
| `LLM_TEMPERATURE` | `0.0` | `0.0` recommended for deterministic extraction & synthesis |
| `EMBEDDING_BACKEND` | `tfidf` | `tfidf` (instant offline hybrid) \| `sentence_transformers` (`all-MiniLM-L6-v2`) |

---

## Hybrid Ranking Formula (`config/ranking_weights.json`)
```text
score = 0.40 * semantic
      + 0.22 * lexical_error_overlap
      + 0.18 * version_alignment
      + 0.14 * resolution_validity
      + 0.06 * recency (open_cases)
      + 0.08 * component_match_boost
      + feedback_boost (<= 0.15 from confirmed_fix / helpful votes)
      - 0.22 * version_mismatch_penalty
```

---

## Evaluation & Verification
```bash
# Run automated evaluation across all 8 demo tickets & edge cases
python evaluation/run_eval.py

# Verify TSR feedback persistence & score boost loop
python scripts/test_feedback_loop.py

# Verify retrieval stage directly
python scripts/test_retrieval.py
```

Artifacts generated:
- [evaluation/coverage_matrix.md](file:///c:/Users/GenAIAHMGPUSR45/Documents/Project/evaluation/coverage_matrix.md) & [evaluation/coverage_matrix.csv](file:///c:/Users/GenAIAHMGPUSR45/Documents/Project/evaluation/coverage_matrix.csv)
- [docs/architecture.md](file:///c:/Users/GenAIAHMGPUSR45/Documents/Project/docs/architecture.md) & [docs/architecture_one_pager.md](file:///c:/Users/GenAIAHMGPUSR45/Documents/Project/docs/architecture_one_pager.md)
- [docs/framework.md](file:///c:/Users/GenAIAHMGPUSR45/Documents/Project/docs/framework.md)
- [docs/demo_script.md](file:///c:/Users/GenAIAHMGPUSR45/Documents/Project/docs/demo_script.md)

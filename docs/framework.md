# Technical Design & Decision Framework

## 1. Design Decisions
- **Three-Stage Decoupled Pipeline**: Separating *Signal Extraction* (Stage 1), *Multi-Source Parallel Retrieval* (Stage 2), and *Hybrid Ranking + Grounded Synthesis* (Stage 3) makes every intermediate decision inspectable and allows TSRs to edit extracted chips and re-run retrieval deterministically without re-parsing raw prose.
- **Pluggable Embedding Backend (`EmbeddingBackend`)**: Supports dense `sentence-transformers` (`all-MiniLM-L6-v2`) as well as an instant offline `tfidf_hybrid` backend (word 1–2 grams + char_wb 3–5 grams + L2 normalization via FAISS/numpy) paired with `BM25Okapi`. Combined with Stage 1's `normalized_technical_query`, this bridges customer-vs-engineering vocabulary gaps in <30 ms per query.
- **Configurable LLM Provider + Offline Mock Mode**: `LLM_MODE` switches cleanly between `mock`, `gemini`, `openai`, and `anthropic` at `temperature=0.0` with JSON enforcement and fail-safe fallback so live demos never stall on API latency or quota issues.

## 2. Hybrid Ranking Weights Rationale (`config/ranking_weights.json`)
`score = 0.40*semantic + 0.22*lexical + 0.18*version_alignment + 0.14*resolution_validity + 0.06*recency + component_boost(0.08) + feedback_boost(<=0.15) - version_penalty(0.22)`

- **Semantic (0.40)**: Highest weight so plain-language symptom descriptions ("reports freeze on download") surface root-cause engineering records ("thread-pool starvation in CSV serializer").
- **Lexical / Exact Error Overlap (0.22)**: Anchors exact identifiers (`ERR_SYNC_TIMEOUT_804`, `ERR_SAML_AUDIENCE_403`) via BM25 and deterministic error-signature bonuses.
- **Version Alignment (0.18) + Version Penalty (-0.22)**: Elevates exact/compatible versions and heavily penalizes records fixed in earlier versions or spanning major releases (e.g., `v3.x` vs `v4.3`).
- **Resolution Validity (0.14)**: Ensures `confirmed_fix` / `approved` playbooks (`1.0`) consistently outrank `unverified_workaround` (`0.50`) and `closed_no_response` / `speculative` noise (`0.20`).
- **Recency (0.06)**: Breaks ties among open peer cases using exponential decay (`exp(-hours_old / 36)`), spotlighting active incidents opened minutes/hours ago.

## 3. Grounding & Guardrail Strategy
1. **Concurrent / Emerging Incidents**: Open cases crossing `active_incident_threshold` (`0.62`) trigger a crimson `ACTIVE INCIDENT` banner naming the peer case, assigned TSR, opened timestamp, and linked bug status; `>= 2` matches trigger `EMERGING CLUSTER (N cases)`.
2. **Version & Environment Drift**: Records targeting older major releases or already-fixed versions receive `version_compatibility="mismatch"`, a rank penalty, a red badge, and an explicit warning explaining why legacy flags are unsafe; synthesis suppresses obsolete workaround steps.
3. **Unverified vs. Confirmed Fixes**: `closed_no_response` and `speculative` threads are capped at `0.20` validity, visibly labelled *"Unverified, do not recommend to customer"*, and excluded from draft customer replies.
4. **Novel-Issue Fallback**: When no non-diagnostic precedent clears `novel_issue_confidence_threshold` (`0.46`)—or when a ticket cites an unrecognized error signature—root-cause bugs/cases are suppressed, a `NOVEL_ISSUE` banner is raised, and only diagnostic data-collection playbooks + `missing_info` questions are shown.
5. **Post-Hoc Citation & Command Validator**: Verifies every cited ID exists in the retrieved set and every CLI command/config key/path in `next_steps` appears verbatim in the underlying source record, dropping any ungrounded claim.
6. **Human-in-the-Loop**: Draft customer replies are watermarked for TSR review with **no auto-send** capability; bug statuses and code are never modified.

## 4. Limitations & Future Work
- **Current Limitations**: In-memory JSON datasets (~107 records) and single-node JSON feedback storage; `tfidf_hybrid` is used as the fast offline default when PyTorch/HuggingFace runtime is constrained.
- **Production Roadmap**:
  - Replace JSON loaders with incremental connectors for **Zendesk / Salesforce Service Cloud** (open & resolved cases), **Jira / Linear** (bugs), and **Confluence / Notion** (playbooks).
  - Persist embeddings in **pgvector** or **Qdrant** with real-time webhook indexing on ticket creation.
  - Add Slack/Teams one-click escalation threads when `EMERGING_CLUSTER` triggers.

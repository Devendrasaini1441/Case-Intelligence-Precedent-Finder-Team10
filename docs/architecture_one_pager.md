# Case & Precedent Finder Assistant — One-Page Architecture & Triage Flow

> **Core Thesis:** *"Every output is grounded in a cited record, and when we don't know, we say so."*

```mermaid
flowchart LR
    A["1. Multi-Source Ingestion\n(Open Cases · Bugs · Playbooks · Resolved Cases)"] --> B["2. Signal Extraction\n(LLM JSON + Regex Entities + Editable Chips)"]
    B --> C["3. Parallel Retrieval & Version Filtering\n(Vector Cosine + BM25 + RRF via asyncio)"]
    C --> D["4. Hybrid Relevance Ranking\n(Semantic · Lexical · Version · Validity · Recency)"]
    D --> E["5. Guardrails & Grounded Synthesis\n(Active Cluster · Version Drift · Novel Fallback · Citation Validator)"]
    E --> F["6. TSR Console & Feedback Loop\n(Draft Approval · Helpful/Confirmed Fix -> data/feedback.json)"]
    F -.->|"Validity Boost"| D
```

| Layer | Responsibility | Key Mechanism |
|---|---|---|
| **TSR Web UI** | Scannable triage workspace (<5s) | Editable signal chips, top guardrail banners, 4 source tabs, citation drawer, watermarked draft reply |
| **Orchestration API** | Stateless 3-stage pipeline | FastAPI (`POST /api/triage`, `/api/extract-signals`, `/api/feedback`, `/api/records/{type}/{id}`) |
| **Knowledge & Context** | Cross-repository matching | Pluggable embeddings (`tfidf_hybrid` / `all-MiniLM-L6-v2`) + `BM25Okapi` + RRF + version parser |
| **Grounding & Guardrails** | Zero hallucination & safety | Temperature `0.0`, post-hoc ID & CLI command validator, version drift penalty, novel-issue diagnostic fallback |

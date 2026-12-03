# System Architecture — Case & Precedent Finder Assistant

## Overview
The **Case & Precedent Finder Assistant** follows a 4-layer modular architecture:
1. **TSR Triage Interface (React + Vite + Tailwind)**: Intake panel, editable diagnostic signal chips, top guardrail alert banners, categorized precedent cards with inline citation links & score breakdowns, and watermarked draft reply preview.
2. **Triage Orchestration Service (FastAPI)**: Coordinates Stage 1 Signal Extraction, Stage 2 Parallel Multi-Source Retrieval, Stage 3 Hybrid Ranking + Grounded Synthesis, and Feedback Logging.
3. **Unified Knowledge & Context Layer**: Normalizes and indexes four disconnected repositories (`open_cases`, `bugs`, `playbooks`, `resolved_cases`) into dual vector cosine (FAISS `IndexFlatIP` / numpy) and `BM25Okapi` lexical indexes with metadata awareness.
4. **Synthesis & Grounding Engine**: Generates concise, citation-backed rationales and verbatim next-step checklists, enforced by a post-hoc ID/command validator and deterministic guardrails.

## End-to-End Pipeline & Feedback Loop

```mermaid
flowchart LR
    subgraph S0["Multi-Source Ingestion"]
        D1[("open_cases.json")]
        D2[("bugs.json")]
        D3[("playbooks.json")]
        D4[("resolved_cases.json")]
        ING["Ingestion & Metadata Normalizer\n(Version, Component, Validity)"]
        D1 & D2 & D3 & D4 --> ING
    end

    subgraph S1["Stage 1: Signal Extraction"]
        IN["New Customer Ticket\n+ Intake Metadata"] --> EXT["LLM Extractor (temp=0)\n+ Deterministic Regex Merge\n+ Noise Stripping"]
        EXT --> CHIPS["Editable Signal Chips\n& Normalized Tech Query"]
    end

    subgraph S2["Stage 2: Parallel Retrieval & Version Filtering"]
        CHIPS --> RET["Asyncio Parallel Fan-Out\n(4 Sources Simultaneously)"]
        ING --> IDX["Vector Index (FAISS/TF-IDF or MiniLM)\n+ BM25Okapi Exact Error Index"]
        RET <--> IDX
        IDX --> RRF["Reciprocal Rank Fusion (RRF)\n+ Version & Component Metadata"]
    end

    subgraph S3["Stage 3: Hybrid Ranking & Guardrails"]
        RRF --> RANK["Hybrid Scorer\nSemantic + Lexical + Version\n+ Validity + Recency + Feedback"]
        RANK --> GRD{"Guardrails"}
        GRD -->|"Open case >= threshold"| ACT["ACTIVE INCIDENT /\nEMERGING CLUSTER Banner"]
        GRD -->|"v3.x vs v4.x drift"| VER["VERSION MISMATCH\nPenalty & Warning"]
        GRD -->|"Max conf < threshold"| NOV["NOVEL ISSUE Fallback\nDiagnostic Playbooks Only"]
    end

    subgraph S4["Stage 3b: Grounded TSR Synthesis"]
        GRD --> SYN["Grounded Synthesis (temp=0)\nWhy Matched + Watch-outs + Next Steps"]
        SYN --> VAL["Post-Hoc Citation &\nCommand Validator"]
        VAL --> UI["TSR Triage Console\n(Categorized Cards + Citations)"]
    end

    subgraph S5["TSR Feedback Loop"]
        UI -->|"Helpful / Confirmed Fix\nLink Duplicate / Flag Gap"| FB[("data/feedback.json")]
        FB -->|"Transparent Validity Boost"| RANK
    end
```

See [architecture_one_pager.md](file:///c:/Users/GenAIAHMGPUSR45/Documents/Project/docs/architecture_one_pager.md) for a slide-ready single-page summary.

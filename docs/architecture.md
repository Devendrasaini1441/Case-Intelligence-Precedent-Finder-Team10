# System Architecture — Case & Precedent Finder Assistant

## Overview
The **Case & Precedent Finder Assistant** follows a modular 4-layer architecture supporting internal identity enrichment, UTC timestamp/category parsing, multi-source + log correlation, hybrid ranking, strict grounding, and TSR productivity tools:

```mermaid
flowchart LR
    IN["1. Ticket Intake\n+ Case Metadata"] --> ENR["2. Case Context Enrichment\n(minime · c4 · malachite)\nAuto-Fill · Conflict Detect · Privacy Mask"]
    ENR --> S1["3. Stage 1 Signal Extraction\n+ UTC Timestamp Parser\n+ Issue Category Classifier"]
    S1 --> QE["4. Layered QueryExpander\n(Rules · Concept Map · Symptom Enrichment\n· Case->Bug Bridge · LLM · Learned Assoc)"]
    QE --> RET["5. Parallel Retrieval\n(4 Sources: Open Cases, Bugs,\nPlaybooks, Resolved Cases + Mock Logs)"]
    RET --> RANK["6. Hybrid Ranking & Guardrails\n(Semantic · Lexical · Version · Quality/CSAT\n· Region · Recency · Log Signature Boost)"]
    RANK --> SYN["7. Grounded Synthesis & Productivity\n(TL;DR · Escalation · Timeline · Info Gaps\n+ Post-Hoc Citation/Command/Log Validator)"]
    SYN --> UI["8. React TSR Triage Console\n(Editable Chips · Log Evidence · Draft Approval)"]
    UI -->|"Confirmed Fix / Helpful / Gap"| FB[("feedback.json &\nlearned_associations.json")]
    FB -->|"Validity + Phrase Boost"| RANK
```

See [architecture_one_pager.md](file:///c:/Users/GenAIAHMGPUSR45/Documents/Project/docs/architecture_one_pager.md) for a slide-ready single-page summary.

# Case & Precedent Finder Assistant — One-Page Architecture

> **Core Thesis:** *"Every output is grounded in a cited record or log line, and when we don't know, we say so."*

```mermaid
flowchart LR
    A["Intake + Enrichment\n(minime · c4 · malachite)"] --> B["Signal Extraction\n(UTC Time · Category · Privacy Mask)"]
    B --> C["Layered QueryExpander\n+ Parallel Retrieval (4 Sources + Logs)"]
    C --> D["Hybrid Ranker\n(Version · Region · CSAT Quality · Log Boost)"]
    D --> E["Guardrails & Synthesis\n(TL;DR · Escalation · Citation Validator)"]
    E --> F["TSR Console & Feedback\n(Draft Approval · Learned Associations)"]
    F -.->|"Validity + Learned Boost"| D
```

| Capability Layer | Key Mechanisms |
|---|---|
| **Enrichment & Privacy** | `ContextConnector` (`minime`, `c4`, `malachite`) chained auto-fill, conflict detection, LLM identifier masking, secret/email log redaction |
| **Time & Category** | Named TZ (`IST`/`EST`/`UTC`) & relative phrase → UTC window, 6-category classifier, `LogCorrelationService` discrepancy & change-event check |
| **Vocabulary Bridging** | Rules + `concept_map.json` (45+ mappings) + `customer_symptom_phrases[]` + Case→Bug bridge + `learned_associations.json` |
| **Hybrid Ranking** | Semantic (`0.34`) + Lexical (`0.20`) + Version (`0.15`) + Validity (`0.11`) + CSAT Quality (`0.08`) + Region (`0.07`) + Recency (`0.05`) + Log/Category boosts |
| **TSR Productivity** | 4-line TL;DR Summary, Escalation Draft, Prioritized Info Gaps, UTC Timeline, Cluster View, Safety Flags, Recurring Gap Detector |

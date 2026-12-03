# Demo Walkthrough Script (Extended Capabilities)

**Pitch Line:** *"Every output is grounded in a cited record or log line, and when we don't know, we say so."*

---

## Segment 1 (0:00 – 2:00) | Core Scenarios A, B, C
1. **Scenario A (`DEMO-01`)**: Non-technical *"reports just freeze when I click download"* → `BUG-2401` + `PB-104` exact steps (`nexusctl config set ...`) + `CASE-8842` (`Confirmed Fix`) above `CASE-8719` (`Closed - No Response`).
2. **Scenario B (`DEMO-02`)**: `CASE-9104` (`EMEA`, `v4.2` 80% batch stall) → `ACTIVE_INCIDENT` + `EMERGING_CLUSTER (2 active cases)` + `REGIONAL_INCIDENT` (`2 cases in EMEA`) + `BUG-3312` (`fix_in_progress`) + `PB-109`.
3. **Scenario C (`DEMO-03` & `DEMO-04`)**: `v4.3` vs `v3.x` `VERSION_MISMATCH` warning blocking legacy flags; `DEMO-04` (`ERR_KEM_FRAME_991`) → `NOVEL_ISSUE` diagnostic-only fallback with zero fabricated causes.

## Segment 2 (2:00 – 4:00) | Region Awareness & Rating-Weighted Quality (Enhancements 1 & 3)
1. **Region Boost & Hotspots (`DEMO-09`)**: Select `DEMO-09` (`APAC`, `ap-southeast-3`). Show `Same region ✔ (APAC)` badge on `CASE-9077`, the **APAC 7d Hotspot** bar (`Batch Sync: 4`), and toggle **Same region only** in the Region Filter bar.
2. **Client-Rating Quality (`DEMO-10`)**: Select `DEMO-10` (`ERR_SAML_AUDIENCE_403`). Show `CASE-8972` (`Resolved 22× · avg ⭐4.9`, **`Proven fix`**) ranking above `CASE-8960` (`avg ⭐2.4`, **`Low customer satisfaction, verify before use`**) — while noting in `config/ranking_weights.json` that ratings never override version mismatch or verification status.

## Segment 3 (4:00 – 6:00) | Layered Vocabulary Gap (Enhancement 2)
1. **Zero-Keyword-Overlap (`DEMO-11` & `DEMO-12`)**: Run `DEMO-11` (*"little wheel spins endlessly and nothing saves"* — zero words shared with `BUG-2401` *"Thread-pool starvation in CSV serializer"*).
2. Expand **How We Matched — Layered Vocabulary-Gap Debug** to show all 7 layers: rule normalization, `concept_map.json` phrase hits (`wheel spins`, `nothing saves`), index-time `customer_symptom_phrases[]`, and Case→Bug propagation (`matched via CASE-8842`).

## Segment 4 (6:00 – 8:00) | Internal Enrichment & Conflicts (Enhancement 4)
1. **Chained Auto-Fill (`DEMO-13`)**: Select `DEMO-13` (only `customer_id: CUST-1042` provided). Point out the **Case Context** panel auto-filling `customer_code`, `region=NA`, `project_id=PRJ-410` (`minime`), `source_version=v4.1` (`c4`), and `source_url` (`malachite`) *before* retrieval runs.
2. **Conflict Resolution (`DEMO-14`)**: Select `DEMO-14` (`CUST-2099`). Point out `conflicting ❗` on `source_version` (`v4.1` from `c4` vs `v4.2` from `malachite`) with one-click TSR resolution buttons.

## Segment 5 (8:00 – 10:30) | UTC Timestamps, Categories, Log Correlation & Productivity (Enhancements 5 & 6)
1. **Non-UTC → UTC + Log Correlation (`DEMO-18`)**: Select `DEMO-18` (`2026-12-03 14:30 IST`). Show parsed `2026-12-03T09:00:00Z` UTC, category `AUTHENTICATION_ISSUE`, **Log Evidence** card showing `ERR_SAML_AUDIENCE_403` at `08:57:11Z` (3 min before customer report) + correlated change `CHG-402` + redacted `Bearer [REDACTED_TOKEN]` and `[REDACTED_EMAIL]`.
2. **Contradicting Logs (`DEMO-22`)**: Run `DEMO-22` to highlight the `105 min` time discrepancy flag (`08:45Z` vs `10:30Z`).
3. **TSR Productivity Suite**: Walk through the top **Triage Summary** tabs (`TL;DR`, `UTC Timeline`, `Info Gaps`, `Clusters`, and watermarked `Escalation Draft`), safety flags on cards (`Contains service restart — requires approval & backup first`), mandatory review checkbox on **Draft Customer Reply**, and session time-saved metrics.

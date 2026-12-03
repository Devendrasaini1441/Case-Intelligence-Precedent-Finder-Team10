# 5-Minute Live Demo Walkthrough Script

**Pitch Line:** *"Every output is grounded in a cited record, and when we don't know, we say so."*

---

## Minute 0:00 – 0:45 | The Problem & Console Overview
- **Show:** Split-screen TSR Triage Console (`New-Case Intake` on left, `Results Workspace` on right, `4 Sources Indexed` badge in header).
- **Talking Point (UX 15% & Impact 15%):** TSRs normally waste 15–25 minutes searching four disconnected tools (closed tickets, live queues, Jira bugs, Confluence playbooks) and miss matches because customers describe symptoms while engineers write root causes. Here, one click searches all four sources in parallel in under 1 second.

## Minute 0:45 – 2:00 | Scenario A — Vocabulary Gap + Confirmed vs. Noise Ranking (`DEMO-01`)
- **Action:** Select `DEMO-01` (*"my reports just freeze when I click download after the update"* on `v4.1`). Click **Analyze Ticket**.
- **Point Out:**
  1. **Stage 1 Signal Extraction:** Strips *"happy Thursday / please help ASAP"* conversational noise and builds editable signal chips (`Reporting`, `v4.1`, `export/download hangs indefinitely`).
  2. **Retrieval Precision (25%):** Bridges the vocabulary gap to **BUG-2401** (*"Thread-pool starvation in CSV serializer"*), **PB-104** (*exact CLI steps `nexusctl config set reporting.csv.async_streaming true`*), and **CASE-8842** (`Confirmed Fix`).
  3. **Explainability (25%):** Expand **Score breakdown** and click a `[PB-104 · steps]` citation pill to open the raw source record drawer. Note noisy `CASE-8719` (`Closed - No Response`) ranks below confirmed fixes with an explicit *"Unverified, do not recommend"* warning.

## Minute 2:00 – 3:15 | Scenario B — Active Incident & Emerging Cluster (`DEMO-02`)
- **Action:** Select `DEMO-02` (`CASE-9104`: *"nightly batch syncs stall at 80% with timeout warning (ERR_SYNC_TIMEOUT_804), CPU and memory look normal"* on `v4.2`). Click **Analyze Ticket**.
- **Point Out:**
  1. **Guardrails (20%):** Top crimson banners fire immediately: **ACTIVE INCIDENT — Peer case CASE-9088 in progress** (TSR Maya Lin, opened 2h ago) AND **Emerging cluster (2 active cases)** (`CASE-9088`, `CASE-9093`).
  2. **Linked Engineering Context:** Surfaces **BUG-3312** (`Fix in Progress`) and **PB-109** (*Mitigating v4.2 Batch Worker Pool Exhaustion*).
  3. **Feedback & Draft Guardrails:** Click **Link Duplicate / Coordinate** or **Confirmed Fix** (show live validity boost toast) and open **Draft Customer Reply** to demonstrate the mandatory TSR-approval watermark with no auto-send button.

## Minute 3:15 – 4:30 | Scenario C — Version Drift & Novel Issue Guardrails (`DEMO-03` & `DEMO-04`)
- **Action 1:** Select `DEMO-03` (`v4.3` ticket with `ERR_JWT_CLOCK_SKEW_401`). Click **Analyze Ticket**.
  - **Point Out:** Top **Version Drift Warning** banner + red `VERSION MISMATCH` badges on `v3.x` records (`BUG-1902`, `PB-072`, `CASE-7410`). Legacy v3.x flags are explicitly blocked from recommended steps because they are unsafe on `v4.3`.
- **Action 2:** Select `DEMO-04` (`v4.3` Quantum HSM `ERR_KEM_FRAME_991` novel issue). Click **Analyze Ticket**.
  - **Point Out:** System detects low confidence (`38%`) and triggers **No confident match — possible novel issue**. Zero fabricated root causes or bugs are shown; only safe **diagnostic playbooks** (`PB-120`, `PB-118`) and `Missing Info` questions appear, with a **Flag Knowledge Gap** button.

## Minute 4:30 – 5:00 | Interactive Signal Edit & Wrap-Up (`DEMO-07` / Evaluation)
- **Action:** Show `DEMO-07` missing version prompt, edit the `Product Version` chip to `v4.1`, and click **Re-run Search with Edited Signals** to show confidence jump cleanly.
- **Close (Demo/Impact 15%):** Mention `evaluation/coverage_matrix.md` (100% pass rate across all 8 edge-case scenarios, 100% Precision@3 on core targets, <50ms offline latency).

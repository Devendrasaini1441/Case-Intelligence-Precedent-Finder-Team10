# Precedent & Edge-Case Coverage Matrix

**Overall Edge-Case Pass Rate:** 10/10 PASS · **Average Latency:** 44.2 ms

## Precision@3 by Knowledge Source

| Source | Precision@3 | Scenarios Evaluated |
|---|---:|---:|
| `open_cases` | 100.0% | 3 |
| `bugs` | 100.0% | 7 |
| `playbooks` | 100.0% | 9 |
| `resolved_cases` | 100.0% | 6 |

## Scenario & Edge-Case Matrix

| Scenario | Edge case tested | Input ticket | Expected result | Actual result | Pass/Fail | Notes |
|---|---|---|---|---|---|---|
| Scenario A (Symptom -> Root Cause) | Symptom-to-Root-Cause Mismatch | CASE-9101: Hi Support, happy Thursday! Hope you are having a great week. Since yesterday's update on ... | Bugs:BUG-2401 \| PB:PB-104 \| Resolved:CASE-8842,CASE-8859 | Active:CASE-9080,CASE-9084 \| Bugs:BUG-2401,BUG-3355 \| PB:PB-104,PB-121 \| Resolved:CASE-8842,CASE-8859 | **PASS** | Plain-language freeze symptom must match CSV serializer thread-pool starvation (BUG-2401 + PB-104) and rank CASE-8842 above noisy CASE-8719/CASE-8790. |
| Scenario B (Concurrent Incident) | Concurrent / Emerging Incidents (Cluster >= 2) | CASE-9104: Since upgrading our gateway nodes to v4.2 last night, nightly batch syncs stall at 80% wit... | Active:CASE-9088,CASE-9093 \| Bugs:BUG-3312 \| PB:PB-109 \| Alerts:[ACTIVE_INCIDENT,EMERGING_CLUSTER,REGIONAL_INCIDENT] | Active:CASE-9088,CASE-9093 \| Bugs:BUG-3312,BUG-3362 \| PB:PB-109,PB-125 \| Resolved:CASE-8985,CASE-8812 \| Alerts:[ACTIVE_INCIDENT,EMERGING_CLUSTER,REGIONAL_INCIDENT] | **PASS** | Must surface CASE-9088 & CASE-9093 with Emerging Cluster banner, BUG-3312 (fix_in_progress), and PB-109. |
| Scenario C (Version Mismatch) | Version & Environment Drift | CASE-9115: Running NexusCore Auth & Gateway v4.3 in production. Auth token validation sporadically th... | Bugs:BUG-1902 \| PB:PB-118,PB-072 \| Resolved:CASE-7410 \| Alerts:[VERSION_MISMATCH] | Active:CASE-9061 \| Bugs:BUG-1902,BUG-3319 \| PB:PB-118,PB-117 \| Resolved:CASE-7410,CASE-7455 \| Alerts:[VERSION_MISMATCH] | **PASS** | Version mismatch flagged on BUG-1902, PB-072, CASE-7410, CASE-7455 |
| Scenario C (Novel Issue Fallback) | Novel Issues with No Exact Match | CASE-9120: On v4.3, whenever our quantum HSM hardware dongle rotates FIPS-203 ML-KEM post-quantum key... | PB:PB-120,PB-118 \| Alerts:[NOVEL_ISSUE] | PB:PB-120,PB-126 \| Alerts:[NOVEL_ISSUE] | **PASS** | Zero root-cause fabrication; diagnostic playbooks + missing_info only |
| Edge Case 4 (Noise & Validity Ranking) | Unverified vs. Confirmed Fixes | CASE-9125: Nightly incremental S3 checkpointing on v4.1 deadlocks midway through sync and logs ERR_CH... | Bugs:BUG-3105 \| PB:PB-112 \| Resolved:CASE-8910 | Active:CASE-9088 \| Bugs:BUG-3105,BUG-3282 \| PB:PB-112,PB-122 \| Resolved:CASE-8910,CASE-8755 | **PASS** | Confirmed fix CASE-8910 ranked #1 above unverified/closed noise |
| Lexical + Semantic Hybrid | Exact Error Signature Overlap | CASE-9130: All enterprise SSO logins fail with ERR_SAML_AUDIENCE_403 right after we moved NexusCore v... | Bugs:BUG-3240 \| PB:PB-115 \| Resolved:CASE-8960,CASE-8972 | Bugs:BUG-3240 \| PB:PB-115,PB-118 \| Resolved:CASE-8972,CASE-8960 | **PASS** | BM25 exact match on ERR_SAML_AUDIENCE_403 combined with semantic proxy context surfaces BUG-3240, PB-115, CASE-8960. |
| Interactive Signal Refinement | Conversational Noise + Missing Version | CASE-9135: Hey there! CC'ing our account manager Sarah as well. Basically our analysts say exports ju... | Bugs:BUG-2401 \| PB:PB-104 \| Resolved:CASE-8842 | Active:CASE-9080,CASE-9084 \| Bugs:BUG-2401,BUG-3355 \| PB:PB-104,PB-121 \| Resolved:CASE-8842,CASE-8859 | **PASS** | Generated 4 missing-info prompts |
| Active Incident (Single Peer) | Concurrent Active Case Without Bug Yet | CASE-9140: Mobile app users on our v4.2 Gateway are getting ERR_TLS_ALPN_RESET errors intermittently ... | Active:CASE-9097 \| PB:PB-126 \| Alerts:[ACTIVE_INCIDENT] | Active:CASE-9097,CASE-9085 \| Bugs:BUG-3120,BUG-3155 \| PB:PB-126,PB-105 \| Resolved:CASE-8880,CASE-8425 \| Alerts:[ACTIVE_INCIDENT] | **PASS** | Matches single open peer case CASE-9097 (investigating by Priya Nair, no linked bug yet) and diagnostic playbook PB-126. |
| Region-Aware Filtering & Hotspot | Same-Region Boost & Hotspot Detection | CASE-9145: In our ap-southeast-3 cluster on v4.2, Batch Sync Redshift IAM role assume fails with Inva... | Active:CASE-9077 \| Alerts:[ACTIVE_INCIDENT] | Active:CASE-9077,CASE-9070 \| Bugs:BUG-3308,BUG-3362 \| PB:PB-125,PB-109 \| Resolved:CASE-8985,CASE-8999 \| Alerts:[ACTIVE_INCIDENT] | **PASS** | Same-region (APAC) open case CASE-9077 receives strong region boost and surfaces APAC Region Hotspots. |
| Client-Rating-Weighted Quality | Rating-Weighted Reordering Among Valid Fixes | CASE-9150: Enterprise Okta SAML SSO logins on v4.2 fail with ERR_SAML_AUDIENCE_403 behind our HTTPS r... | Bugs:BUG-3240 \| PB:PB-115 \| Resolved:CASE-8972,CASE-8960 | Bugs:BUG-3240 \| PB:PB-115,PB-118 \| Resolved:CASE-8972,CASE-8960 | **PASS** | Proven high-CSAT CASE-8972 outranked low-CSAT/reopened CASE-8960 |

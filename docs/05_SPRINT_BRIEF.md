# 05 — TARYAQ Sprint Brief (S2: 29 Dec 2026 → 29 Jan 2027)

**Owner & Lead Architect:** Mohamed Fathy, BPharm · **Track:** Best Societal AI Agent (Flagship)
**Read first:** `docs/01..04`, plus `Dubai/docs/team/00_START_HERE.md`, `Dubai/docs/team/BRIEF_MOHAMED_TARYAQ_AND_MASTER.md`, and `Dubai/docs/02_ARCHITECTURE_AND_CONTRACT.md` (Contract `v1.1`, §5 Quote-Then-Compute).

## Where Taryaq Stands
**Strong:** 140-drug / 54-class SQLite formulary compiled to zero-syscall ISO C99/WASM (`TODO-1.1` merged in PR #12), CKD-EPI 2021 + Child-Pugh + Law 30/2021 + unified DHA SN 03/2019 30-day grace math ready in open `PR #13` (`a0a9aa7`), keyed HMAC-SHA256 audit chain, and atomic HITL Pharmacist Gate.
**Blocking before judges test live:** Gulf Arabic `"عوار"` false-alarm 998 cardiac bug, fabricated default vitals/eGFR/DDx when encounter transcripts omit them, static C99 not querying live HITL-promoted SQLite deltas, and no HTTP `:8091` daemon or Quote-Then-Compute verifier yet.

## Sprint A — P0 Clinical Safety & Hygiene (Gate G1, Sat 3 Jan)
1. **Merge `PR #13` (`TODO-1.2`)** into `main` after verifying `cargo test` & `make test`.
2. **Fix Gulf Arabic 998 false positive (`src/trimodal/companion.rs:203-207`):** Remove generic pain words (`"عوار"`, `"نغز"`) from standalone cardiac triggers; require anatomical chest/jaw/left-arm context (`صدر`, `صدري`, `كتف`, `فك`) or cardiopulmonary red flags (`ضيق تنفس`, `كتمة`, `عرق بارد`). Add failing-first tests for `"عندي عوار في صبعي"` (no 998) vs `"عندي عوار في صدري وكتمة"` (998 dispatch).
3. **Purge fabricated Scribe defaults (`src/trimodal/copilot.rs:341-365, 458`):** Replace hardcoded fallback vitals (`126/82 mmHg`), fallback `eGFR 88.0`, and fallback `I10 Essential hypertension` with explicit `Not documented in encounter`. When a renally/hepatically cleared medication is ordered without documented renal/hepatic labs, return `REVIEW_REQUIRED` (Safe Abstention).

## Sprint B — Daemon `:8091` + Quote-Then-Compute + Live Quarantine Delta (Gate G2, Sat 10 Jan)
- Add `axum` HTTP daemon (`taryaq serve --host 127.0.0.1 --port 8091`) exposing `/v1/health`, `/v1/capabilities`, `/v1/execute` (`contract_version: "1.1"`).
- Enforce **Quote-Then-Compute** (Contract §5) on all `provenance: "llm"` calls, including 140-drug dictionary scan of `source_text` so dropped drugs (like the UM790 E2E log dropping `Clarithromycin`) immediately trigger `REVIEW_REQUIRED`.
- Query **both** the compiled C99 formulary fast-path **and** live SQLite `drug_interactions` delta rows promoted via `ThePharmacistGate` so HITL approvals take effect immediately without recompiling C.

## Sprint C — Signature Clinical Differentiators (Gate G3, Sun 18 Jan)
1. **Trace-Linked Honest SOAP Scribe (`TODO-1.4`):** Every SOAP line and extracted parameter carries `{ exact_quote, char_span }` back to the encounter transcript.
2. **Polypharmacy 3+ Drug Cumulative Burden:** Detect multi-drug syndromes beyond pairwise DDIs — specifically **"Triple Whammy" acute kidney injury** (ACEi/ARB + Diuretic + NSAID), cumulative **QTc prolongation burden**, and cumulative **anticholinergic score**.
3. **Hospital Middleware Interoperability Export (`TODO-1.4`):** Export Taryaq's safety verdict as a valid **HL7 CDS Hooks `medication-prescribe` Card** + downloadable **Dubai NABIDH-ready HL7 FHIR R4 Bundle** + DHA `eClaimLink` payload.
4. **Cited Clinical Guidelines RAG (`TODO-1.3`):** Ingest SHA-256-verified KDIGO 2024, ADA 2026, ACC/AHA, GINA/GOLD, and DHA summaries.

## Sprint D — 100-Case Held-Out Pharmacist Benchmark (Gate G4, Sat 24 Jan)
- Run 100-case held-out clinical safety benchmark (`TODO-1.6`) on UM790 Pro with raw logs saved in `bench/raw/` (target: **0% false negatives** on contraindications, 0 fabricated defaults).

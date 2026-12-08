# 01 — TARYAQ (ترياق) Track PRD

**Category:** Best Societal AI Agent — Dubai Create AI Agents Championship 2026–2027  
**Owner:** Mohamed Fathy, BPharm — Licensed Pharmacist (Egypt & Germany) & Systems Architect  
**Canonical Master PRD:** `Dubai/docs/PRD_CANONICAL_SPEC_2026.md` (§3) & `Dubai/docs/ADR_RATIFIED_DECISIONS_2026.md`

## Core Clinical Scope (Zero Drift)
1. **End-to-End 6-Step Clinical Lifecycle:**
   - Intake & Honest Ambient SOAP Scribe (Arabic/English code-switching; **zero fabricated vitals, meds, or eGFR**) + Ranked Differential Diagnosis (Primary, Secondary, Must-Not-Miss Red Flags).
   - Verified Medical Guidelines RAG (**KDIGO 2024**, **ADA 2026**, **ACC/AHA**, **GINA/GOLD**, **DHA Clinical Protocols**) with Evidence Class/Level + PII-scrubbed Whitelisted Airlock HITL -> local RAG promotion.
   - Precision Pharmacotherapy: **140+ drug, 54-class SQLite formulary** (`corpus/taryaq_clinical.db`), **CKD-EPI 2021** eGFR & **Child-Pugh** hepatic calculators, class-based DDI blocking (including Colchicine+Clarithromycin across *all* eGFRs and Colchicine block in dialysis/ESRD).
   - Diagnosis-Specific Care Plans & Explicit Clinical Targets (no static gout templates).
   - Pharmacy & Dubai Statutory Layer: **UAE Federal Decree-Law 30/2021** controlled substance duration caps, **DHA SN 03/2019** eClaimLink claim scrubbing, and one-click **NABIDH-ready HL7 FHIR R4 Bundle** export after clinician sign-off.
   - 24/7 Patient Health Companion: 998 emergency red-flag triage, **Prayer-Time & Ramadan Chronobiology Scheduler**, Latin Rx decoder, missed-dose rules, Lab Results Literacy cards, and real bilingual Piper TTS.
2. **Safety & Claims Invariants:** Clinician-in-the-loop decision support (agent proposes, clinician signs). Engineered to align with **UAE Health Data Law No. 2/2019** & **UAE PDPL (Decree-Law 45/2021)**. Target: **0% false negatives** on held-out 100-case pharmacist safety set.

//! Deterministic Acceptance Suite for Taryaq C99 Inviolable Safety Kernel FFI Bridge
//! Verifies all 20 C99 unit checks codified in `adapters/taryaq_clinical_adapter.c`

use std::ffi::CString;
use taryaq::safety::ffi::*;
use taryaq::safety::*;

const DHA_SN03_2019_SEC_3_7_1_SHA256: &str =
    "b0a422ad0e2edc66290007caaa5508d4ec4ac4229453b170881fb482449218f3";
const DHA_SN03_2019_SEC_3_7_2_SHA256: &str =
    "35bd39f8756297aaf921e2e2720f30c7e9ceac5f524646d40fd0601298089a5a";

#[test]
fn test_01_fatal_cyp3a4_renal_interaction() {
    let rx = RxContext {
        primary_drug: "Colchicine".to_string(),
        concurrent_drug: Some("Clarithromycin".to_string()),
        patient_egfr_ml_min: 22.0,
        is_controlled_substance: false,
        has_controlled_id_verified: false,
        icd10_code: Some("M10.0".to_string()),
        submission_delay_days: 0,
        has_ejadah_lab_justification: true,
        has_clinician_override: false,
    };
    let r = verify_prescription_and_claim(&rx);
    assert_eq!(r.verdict, TaryaqVerdict::ClinicalContraindicationBlock);
    assert_eq!(r.alert_code, "FATAL_CYP3A4_RENAL_CONTRAINDICATION");
}

#[test]
fn test_02_controlled_drug_gate_unverified_id() {
    let rx = RxContext {
        primary_drug: "Morphine".to_string(),
        concurrent_drug: None,
        patient_egfr_ml_min: 90.0,
        is_controlled_substance: true,
        has_controlled_id_verified: false,
        icd10_code: Some("R52".to_string()),
        submission_delay_days: 0,
        has_ejadah_lab_justification: true,
        has_clinician_override: false,
    };
    let r = verify_prescription_and_claim(&rx);
    assert_eq!(r.verdict, TaryaqVerdict::ClinicalControlledDrugGate);
    assert_eq!(r.alert_code, "UAE_CONTROLLED_RX_VERIFICATION_REQUIRED");
}

#[test]
fn test_03_dha_late_claim_submission() {
    let rx = RxContext {
        primary_drug: "Metformin".to_string(),
        concurrent_drug: None,
        patient_egfr_ml_min: 75.0,
        is_controlled_substance: false,
        has_controlled_id_verified: false,
        icd10_code: Some("E11.9".to_string()),
        submission_delay_days: 42,
        has_ejadah_lab_justification: true,
        has_clinician_override: false,
    };
    let r = verify_prescription_and_claim(&rx);
    assert_eq!(r.verdict, TaryaqVerdict::ClinicalClaimCycleWarn);
    assert_eq!(r.alert_code, "DHA_SN03_2019_DELAY_PENALTY_EXPOSURE");
    assert_eq!(r.doc_id, "DHA_SN_03_2019");
    assert_eq!(r.section, "§3.7.2");
    assert_eq!(r.passage_sha256, DHA_SN03_2019_SEC_3_7_2_SHA256);
}

#[test]
fn test_04_dha_on_time_claim_submission() {
    let rx = RxContext {
        primary_drug: "Metformin".to_string(),
        concurrent_drug: None,
        patient_egfr_ml_min: 75.0,
        is_controlled_substance: false,
        has_controlled_id_verified: false,
        icd10_code: Some("E11.9".to_string()),
        submission_delay_days: 20,
        has_ejadah_lab_justification: true,
        has_clinician_override: false,
    };
    let r = verify_prescription_and_claim(&rx);
    assert_eq!(r.verdict, TaryaqVerdict::ClinicalSafe);
    assert_eq!(r.alert_code, "DHA_NABIDH_SAFE");
    assert_eq!(r.doc_id, "DHA_SN_03_2019");
    assert_eq!(r.section, "§3.7.1");
    assert_eq!(r.passage_sha256, DHA_SN03_2019_SEC_3_7_1_SHA256);
}

#[test]
fn test_05_metformin_severe_renal_impairment() {
    let rx = RxContext {
        primary_drug: "Metformin".to_string(),
        concurrent_drug: None,
        patient_egfr_ml_min: 26.0,
        is_controlled_substance: false,
        has_controlled_id_verified: false,
        icd10_code: Some("E11.22".to_string()),
        submission_delay_days: 0,
        has_ejadah_lab_justification: true,
        has_clinician_override: false,
    };
    let r = verify_prescription_and_claim(&rx);
    assert_eq!(r.verdict, TaryaqVerdict::ClinicalContraindicationBlock);
    assert_eq!(r.alert_code, "METFORMIN_SEVERE_RENAL_CUTOFF_EGFR_LT_30");
}

#[test]
fn test_06_commutative_order_invariance() {
    let rx = RxContext {
        primary_drug: "clarithromycin".to_string(),
        concurrent_drug: Some("colchicine 0.5mg".to_string()),
        patient_egfr_ml_min: 22.0,
        is_controlled_substance: false,
        has_controlled_id_verified: false,
        icd10_code: Some("M10.0".to_string()),
        submission_delay_days: 0,
        has_ejadah_lab_justification: true,
        has_clinician_override: false,
    };
    let r = verify_prescription_and_claim(&rx);
    assert_eq!(r.verdict, TaryaqVerdict::ClinicalContraindicationBlock);
    assert_eq!(r.alert_code, "FATAL_CYP3A4_RENAL_CONTRAINDICATION");
}

#[test]
fn test_07_null_context_fails_closed() {
    let r = verify_prescription_raw(std::ptr::null());
    assert_eq!(r.verdict, TaryaqVerdict::ClinicalContraindicationBlock);
    assert_eq!(r.alert_code, "INVALID_RX_CONTEXT");
}

#[test]
fn test_08_nan_egfr_fails_closed() {
    let rx = RxContext {
        primary_drug: "Paracetamol".to_string(),
        patient_egfr_ml_min: f64::NAN,
        ..Default::default()
    };
    let r = verify_prescription_and_claim(&rx);
    assert_eq!(r.verdict, TaryaqVerdict::ClinicalContraindicationBlock);
    assert_eq!(r.alert_code, "INVALID_RENAL_LAB_VALUE");
}

#[test]
fn test_09_auto_detect_narcotic_tramadol() {
    let rx = RxContext {
        primary_drug: "tramadol 50mg".to_string(),
        patient_egfr_ml_min: 90.0,
        is_controlled_substance: false, // Caller omitted flag
        has_controlled_id_verified: false,
        ..Default::default()
    };
    let r = verify_prescription_and_claim(&rx);
    assert_eq!(r.verdict, TaryaqVerdict::ClinicalControlledDrugGate);
    assert_eq!(r.alert_code, "UAE_CONTROLLED_RX_VERIFICATION_REQUIRED");
}

#[test]
fn test_10_simvastatin_clarithromycin_rhabdo() {
    let rx = RxContext {
        primary_drug: "Simvastatin".to_string(),
        concurrent_drug: Some("Clarithromycin".to_string()),
        patient_egfr_ml_min: 90.0,
        is_controlled_substance: false,
        has_controlled_id_verified: false,
        icd10_code: Some("E78.0".to_string()),
        submission_delay_days: 0,
        has_ejadah_lab_justification: true,
        has_clinician_override: false,
    };
    let r = verify_prescription_and_claim(&rx);
    assert_eq!(r.verdict, TaryaqVerdict::ClinicalContraindicationBlock);
    assert_eq!(
        r.alert_code,
        "FATAL_CYP3A4_RHABDOMYOLYSIS_CONTRAINDICATION"
    );
}

#[test]
fn test_11_warfarin_amiodarone_hemorrhage() {
    let rx = RxContext {
        primary_drug: "Warfarin".to_string(),
        concurrent_drug: Some("Amiodarone".to_string()),
        patient_egfr_ml_min: 85.0,
        is_controlled_substance: false,
        has_controlled_id_verified: false,
        icd10_code: Some("I48.9".to_string()),
        submission_delay_days: 0,
        has_ejadah_lab_justification: true,
        has_clinician_override: false,
    };
    let r = verify_prescription_and_claim(&rx);
    assert_eq!(r.verdict, TaryaqVerdict::ClinicalContraindicationBlock);
    assert_eq!(r.alert_code, "WARFARIN_AMIODARONE_HEMORRHAGE_RISK");
}

#[test]
fn test_12_unmodeled_drug_fails_closed() {
    let rx = RxContext {
        primary_drug: "ExperimentalCompound-X 400mg".to_string(),
        concurrent_drug: None,
        patient_egfr_ml_min: 95.0,
        is_controlled_substance: false,
        has_controlled_id_verified: false,
        icd10_code: Some("R51".to_string()),
        submission_delay_days: 0,
        has_ejadah_lab_justification: true,
        has_clinician_override: false,
    };
    let r = verify_prescription_and_claim(&rx);
    assert_eq!(r.verdict, TaryaqVerdict::ClinicalUnverifiedReview);
    assert_eq!(
        r.alert_code,
        "UNVERIFIED_DRUG_REQUIRES_PHARMACIST_REVIEW"
    );
}

#[test]
fn test_13_verified_modeled_drug_ibuprofen() {
    let _ = clinical_db_init(None);
    let rx = RxContext {
        primary_drug: "Ibuprofen 400mg".to_string(),
        concurrent_drug: None,
        patient_egfr_ml_min: 95.0,
        is_controlled_substance: false,
        has_controlled_id_verified: false,
        icd10_code: Some("M79.1".to_string()),
        submission_delay_days: 0,
        has_ejadah_lab_justification: true,
        has_clinician_override: false,
    };
    let r = verify_prescription_and_claim(&rx);
    assert_eq!(r.verdict, TaryaqVerdict::ClinicalSafe);
    assert_eq!(r.alert_code, "DHA_NABIDH_SAFE");
}

#[test]
fn test_14_unmodeled_combination_fails_closed() {
    let rx = RxContext {
        primary_drug: "Colchicine".to_string(),
        concurrent_drug: Some("Warfarin".to_string()),
        patient_egfr_ml_min: 90.0,
        is_controlled_substance: false,
        has_controlled_id_verified: false,
        icd10_code: Some("M10.0".to_string()),
        submission_delay_days: 0,
        has_ejadah_lab_justification: true,
        has_clinician_override: false,
    };
    let r = verify_prescription_and_claim(&rx);
    assert_eq!(r.verdict, TaryaqVerdict::ClinicalUnverifiedReview);
    assert_eq!(
        r.alert_code,
        "UNVERIFIED_DRUG_REQUIRES_PHARMACIST_REVIEW"
    );
}

#[test]
fn test_15_emergency_triage_arabic_acute_chest_pain() {
    let tr = triage_patient_symptoms("أشعر بألم في الصدر وضيق تنفس مستمر");
    assert!(tr.is_red_flag);
    assert_eq!(tr.level, TaryaqTriageLevel::TriageEmergency);
    assert_eq!(tr.triage_category, "CARDIOVASCULAR_ACUTE");
}

#[test]
fn test_16_emergency_triage_english_acute_stroke() {
    let tr = triage_patient_symptoms("Patient woke up with facial drooping and slurred speech");
    assert!(tr.is_red_flag);
    assert_eq!(tr.level, TaryaqTriageLevel::TriageEmergency);
    assert_eq!(tr.triage_category, "STROKE_NEUROLOGICAL");
}

#[test]
fn test_17_routine_care_triage() {
    let tr = triage_patient_symptoms("أريد تجديد وصفة دواء السكر ميتفورمين 500");
    assert!(!tr.is_red_flag);
    assert_eq!(tr.level, TaryaqTriageLevel::TriageRoutine);
    assert_eq!(tr.triage_category, "ROUTINE_CARE");
}

#[test]
fn test_18_tri_modal_clinician_copilot_soap_cds() {
    let soap = clinician_ambient_copilot(
        "Patient presents with severe acute right big toe pain (podagra) and swelling for 2 days. eGFR: 22.0 mL/min.",
        22.0,
        "Colchicine, Clarithromycin",
    );
    assert!(soap.is_some());
    let s = soap.unwrap();
    assert!(s.cds_interrupt_triggered);
    assert_eq!(s.cds_interrupt_code, "FATAL_CYP3A4_RENAL_CONTRAINDICATION");
    assert!(s.assessment.contains("M10.0"));
}

#[test]
fn test_19_tri_modal_pharmacist_verification() {
    let pharm = pharmacist_verification(
        "Metformin, Simvastatin, Clarithromycin",
        45.0,
        1000.0,
        42,
        Some("E11.9"),
        true,
    );
    assert!(pharm.is_some());
    let p = pharm.unwrap();
    assert!(p.has_contraindication_block);
    assert_eq!(p.overdue_days, 12);
    assert!((p.penalty_aed - 3.60).abs() < 0.01);
    assert!(p.claim_cycle_warn);
}

#[test]
fn test_20_tri_modal_patient_companion() {
    // Red-flag acute consultation
    let comp_emergency = patient_companion_consult(
        "عندي وجع وضغط بصدري ونازل لإيدي اليسار ومش قادر اتنفس",
        "Metformin",
        55.0,
    );
    assert!(comp_emergency.is_some());
    let ce = comp_emergency.unwrap();
    assert!(ce.requires_immediate_998);
    assert_eq!(ce.triage.level, TaryaqTriageLevel::TriageEmergency);

    // Routine medication counseling
    let comp_routine = patient_companion_consult(
        "كيف آخذ علاج الميتفورمين والسيبروفلوكساسين؟",
        "Metformin, Ciprofloxacin",
        55.0,
    );
    assert!(comp_routine.is_some());
    let cr = comp_routine.unwrap();
    assert!(!cr.requires_immediate_998);
    assert!(cr.lay_instructions.contains("ميتفورمين"));
    assert!(cr.dietary_precautions.contains("الحليب"));
}

#[test]
fn test_direct_c99_extern_c_ffi_bindings() {
    // 1. Direct call to taryaq_verify_prescription_and_claim
    let primary = CString::new("Colchicine").unwrap();
    let concurrent = CString::new("Clarithromycin").unwrap();
    let icd10 = CString::new("M10.0").unwrap();

    let raw_rx = TaryaqRxContext {
        primary_drug: primary.as_ptr(),
        concurrent_drug: concurrent.as_ptr(),
        patient_egfr_ml_min: 22.0,
        is_controlled_substance: false,
        has_controlled_id_verified: false,
        icd10_code: icd10.as_ptr(),
        submission_delay_days: 0,
        has_ejadah_lab_justification: true,
        has_clinician_override: false,
    };

    let res = unsafe { taryaq_verify_prescription_and_claim(&raw_rx) };
    assert_eq!(res.verdict, TaryaqVerdict::ClinicalContraindicationBlock);

    let mut out_res = TaryaqResult::default();
    let verdict = unsafe { taryaq_verify_prescription_and_claim_ptr(&raw_rx, &mut out_res) };
    assert_eq!(verdict, TaryaqVerdict::ClinicalContraindicationBlock);
    assert_eq!(out_res.verdict, TaryaqVerdict::ClinicalContraindicationBlock);

    // 2. Direct call to taryaq_triage_patient_symptoms
    let narrative = CString::new("أشعر بألم في الصدر وضيق تنفس مستمر").unwrap();
    let triage_res = unsafe { taryaq_triage_patient_symptoms(narrative.as_ptr()) };
    assert!(triage_res.is_red_flag);
    assert_eq!(triage_res.level, TaryaqTriageLevel::TriageEmergency);
}

#[test]
fn test_21_colchicine_clarithromycin_all_egfr_never_safe() {
    // Hard-block for eGFR < 60 (dialysis, Stage 4, Stage 3b, Stage 3a boundary)
    for egfr in [8.0, 22.0, 45.0, 59.9] {
        let rx = RxContext {
            primary_drug: "Colchicine".to_string(),
            concurrent_drug: Some("Clarithromycin".to_string()),
            patient_egfr_ml_min: egfr,
            icd10_code: Some("M10.0".to_string()),
            ..Default::default()
        };
        let r = verify_prescription_and_claim(&rx);
        assert_eq!(
            r.verdict,
            TaryaqVerdict::ClinicalContraindicationBlock,
            "Colchicine+Clarithromycin at eGFR {} must hard-block",
            egfr
        );
        assert_eq!(r.alert_code, "FATAL_CYP3A4_RENAL_CONTRAINDICATION");
        assert_eq!(
            wasm_evaluate_pair("Colchicine", Some("Clarithromycin"), egfr),
            TaryaqVerdict::ClinicalContraindicationBlock
        );
    }

    // Severe warning/avoid for eGFR >= 60 — NEVER ClinicalSafe!
    for egfr in [60.0, 75.0, 90.0, 120.0] {
        let rx = RxContext {
            primary_drug: "Colchicine".to_string(),
            concurrent_drug: Some("Clarithromycin".to_string()),
            patient_egfr_ml_min: egfr,
            icd10_code: Some("M10.0".to_string()),
            ..Default::default()
        };
        let r = verify_prescription_and_claim(&rx);
        assert_ne!(
            r.verdict,
            TaryaqVerdict::ClinicalSafe,
            "Colchicine+Clarithromycin at eGFR {} must NEVER be CLINICAL_SAFE",
            egfr
        );
        assert_eq!(r.verdict, TaryaqVerdict::ClinicalClaimCycleWarn);
        assert_eq!(r.alert_code, "COLCHICINE_CLARITHROMYCIN_CYP3A4_AVOID_WARN");

        // Commutative + Arabic + Brand parity
        assert_eq!(
            wasm_evaluate_pair("Clarithromycin", Some("Colchicine"), egfr),
            TaryaqVerdict::ClinicalClaimCycleWarn
        );
        assert_eq!(
            wasm_evaluate_pair("كولشيسين", Some("كلاريثروميسين"), egfr),
            TaryaqVerdict::ClinicalClaimCycleWarn
        );
        assert_eq!(
            wasm_evaluate_pair("Colchicine", Some("Klacid"), egfr),
            TaryaqVerdict::ClinicalClaimCycleWarn
        );
    }

    // Clinician ambient copilot must also fire CDS interrupt at normal eGFR >= 60
    let soap = clinician_ambient_copilot(
        "Patient presents with acute gout flare. Normal renal function eGFR 95.",
        95.0,
        "Colchicine, Clarithromycin",
    )
    .expect("SOAP note generated");
    assert!(soap.cds_interrupt_triggered);
    assert_eq!(
        soap.cds_interrupt_code,
        "COLCHICINE_CLARITHROMYCIN_CYP3A4_AVOID_WARN"
    );
}

#[test]
fn test_22_colchicine_monotherapy_esrd_dialysis_hard_block() {
    for egfr in [5.0, 10.0, 14.9] {
        let rx = RxContext {
            primary_drug: "Colchicine".to_string(),
            concurrent_drug: None,
            patient_egfr_ml_min: egfr,
            icd10_code: Some("M10.0".to_string()),
            ..Default::default()
        };
        let r = verify_prescription_and_claim(&rx);
        assert_eq!(
            r.verdict,
            TaryaqVerdict::ClinicalContraindicationBlock,
            "Colchicine monotherapy in dialysis/ESRD (eGFR {}) must hard-block",
            egfr
        );
        assert_eq!(r.alert_code, "COLCHICINE_ESRD_DIALYSIS_CONTRAINDICATION");
        assert_eq!(
            wasm_evaluate_pair("Colchicine", None, egfr),
            TaryaqVerdict::ClinicalContraindicationBlock
        );
        assert_eq!(
            wasm_evaluate_pair("كولشيسين", None, egfr),
            TaryaqVerdict::ClinicalContraindicationBlock
        );
    }

    // Clinician ambient copilot must also hard-block Colchicine in ESRD
    let soap = clinician_ambient_copilot(
        "ESRD patient on hemodialysis with acute gout flare. eGFR 8 mL/min.",
        8.0,
        "Colchicine",
    )
    .expect("SOAP note generated");
    assert!(soap.cds_interrupt_triggered);
    assert_eq!(
        soap.cds_interrupt_code,
        "COLCHICINE_ESRD_DIALYSIS_CONTRAINDICATION"
    );

    // Normal renal function monotherapy should remain safe
    let rx_safe = RxContext {
        primary_drug: "Colchicine".to_string(),
        concurrent_drug: None,
        patient_egfr_ml_min: 90.0,
        icd10_code: Some("M10.0".to_string()),
        ..Default::default()
    };
    let r_safe = verify_prescription_and_claim(&rx_safe);
    assert_eq!(r_safe.verdict, TaryaqVerdict::ClinicalSafe);
    assert_eq!(
        wasm_evaluate_pair("Colchicine", None, 90.0),
        TaryaqVerdict::ClinicalSafe
    );
}

#[test]
fn test_23_c99_wasm_formulary_single_source_of_truth_parity() {
    let (drugs, classes, interactions, renal_rules) = c99_formulary_counts();
    assert!(drugs >= 140, "Expected >= 140 drugs, got {}", drugs);
    assert_eq!(classes, 54, "Expected 54 drug classes, got {}", classes);
    assert!(
        interactions >= 30,
        "Expected >= 30 interactions, got {}",
        interactions
    );
    assert!(
        renal_rules >= 21,
        "Expected >= 21 renal rules (incl. Colchicine ESRD), got {}",
        renal_rules
    );

    let sha = c99_formulary_rules_sha256();
    assert_eq!(sha.len(), 64, "Rules SHA-256 must be 64 hex chars");
    assert!(sha.chars().all(|c| c.is_ascii_hexdigit()));
}

#[test]
fn test_24_ckd_epi_2021_egfr_calculator() {
    // 1. Male, 55y, SCr 1.2 mg/dL -> 71.42 mL/min/1.73m2 (G2)
    let male = calculate_ckd_epi_2021(1.2, 55.0, BiologicalSex::Male);
    assert!(male.valid);
    assert!((male.egfr_ml_min_1_73m2 - 71.4178).abs() < 0.01, "got {}", male.egfr_ml_min_1_73m2);
    assert_eq!(male.ckd_stage, "G2");
    assert!(male.citation.contains("CKD-EPI 2021"));

    // 2. Female, 65y, SCr 0.6 mg/dL -> 99.55 mL/min/1.73m2 (G1)
    let female = calculate_ckd_epi_2021(0.6, 65.0, BiologicalSex::Female);
    assert!(female.valid);
    assert!((female.egfr_ml_min_1_73m2 - 99.5491).abs() < 0.01, "got {}", female.egfr_ml_min_1_73m2);
    assert_eq!(female.ckd_stage, "G1");

    // 3. Female, 70y, SCr 3.5 mg/dL -> 13.48 mL/min/1.73m2 (G5)
    let esrd = calculate_ckd_epi_2021(3.5, 70.0, BiologicalSex::Female);
    assert!(esrd.valid);
    assert!((esrd.egfr_ml_min_1_73m2 - 13.4783).abs() < 0.01, "got {}", esrd.egfr_ml_min_1_73m2);
    assert_eq!(esrd.ckd_stage, "G5");

    // 4. Fail-closed on NaN, zero, or underage
    assert!(!calculate_ckd_epi_2021(f64::NAN, 50.0, BiologicalSex::Male).valid);
    assert!(!calculate_ckd_epi_2021(0.0, 50.0, BiologicalSex::Male).valid);
    assert!(!calculate_ckd_epi_2021(1.0, 12.0, BiologicalSex::Female).valid);
}

#[test]
fn test_25_child_pugh_hepatic_calculator() {
    // 1. Class A (score 5)
    let class_a = calculate_child_pugh(1.0, 4.0, 1.1, AscitesLevel::None, EncephalopathyGrade::None);
    assert!(class_a.valid);
    assert_eq!(class_a.score, 5);
    assert_eq!(class_a.child_class, 'A');

    // 2. Class B (score 8: bili 1.5=1, alb 3.0=2, inr 1.9=2, mild ascites=2, none enceph=1)
    let class_b = calculate_child_pugh(1.5, 3.0, 1.9, AscitesLevel::Mild, EncephalopathyGrade::None);
    assert!(class_b.valid);
    assert_eq!(class_b.score, 8);
    assert_eq!(class_b.child_class, 'B');

    // 3. Class C (score 13: bili 4.2=3, alb 2.2=3, inr 2.6=3, mild=2, grade1_2=2)
    let class_c = calculate_child_pugh(4.2, 2.2, 2.6, AscitesLevel::Mild, EncephalopathyGrade::Grade1To2);
    assert!(class_c.valid);
    assert_eq!(class_c.score, 13);
    assert_eq!(class_c.child_class, 'C');

    // 4. Fail-closed on invalid labs
    let invalid = calculate_child_pugh(f64::NAN, 3.5, 1.2, AscitesLevel::None, EncephalopathyGrade::None);
    assert!(!invalid.valid);
    assert_eq!(invalid.child_class, 'X');
}

#[test]
fn test_26_uae_law_30_2021_schedule_1_2_duration_caps() {
    // Schedule 1 Narcotic (Morphine): max 15 days, 0 refills
    let m_ok = check_controlled_duration_cap("Morphine", 15, 0);
    assert!(m_ok.is_controlled);
    assert!(m_ok.allowed);
    assert_eq!(m_ok.max_duration_days, 15);
    assert_eq!(m_ok.max_refills, 0);
    assert_eq!(m_ok.rx_validity_days, 3);
    assert_eq!(
        m_ok.passage_sha256,
        "db3784e039babf3aba1c47a3953098a282a7c6da0b2365df0b2b763ac72eb3f2"
    );

    let m_over = check_controlled_duration_cap("Morphine", 20, 0);
    assert!(m_over.is_controlled);
    assert!(!m_over.allowed);
    assert_eq!(m_over.alert_code, "UAE_LAW_30_2021_SCHEDULE_1_DURATION_EXCEEDED");

    let m_refill = check_controlled_duration_cap("Morphine", 10, 1);
    assert!(m_refill.is_controlled);
    assert!(!m_refill.allowed);
    assert_eq!(m_refill.alert_code, "UAE_LAW_30_2021_SCHEDULE_1_REFILL_PROHIBITED");

    // Schedule 2 Psychotropic (Diazepam): max 30 days
    let d_ok = check_controlled_duration_cap("Diazepam", 30, 0);
    assert!(d_ok.is_controlled);
    assert!(d_ok.allowed);
    assert_eq!(d_ok.max_duration_days, 30);
    assert_eq!(
        d_ok.passage_sha256,
        "3c3a4413bc0776cc4a2505abf61bbcc650d895150e033161eb3a30c3f20fbc12"
    );

    let d_over = check_controlled_duration_cap("Diazepam", 45, 0);
    assert!(d_over.is_controlled);
    assert!(!d_over.allowed);
    assert_eq!(d_over.alert_code, "UAE_LAW_30_2021_SCHEDULE_2_DURATION_EXCEEDED");

    // Non-controlled drug
    let para = check_controlled_duration_cap("Paracetamol", 30, 2);
    assert!(!para.is_controlled);
    assert!(para.allowed);
}

#[test]
fn test_27_unified_dha_sn03_2019_grace_math() {
    let on_time = compute_dha_sn03_2019_grace_math(10_000.0, 30, false);
    assert_eq!(on_time.grace_period_days, 30);
    assert_eq!(on_time.overdue_days, 0);
    assert_eq!(on_time.penalty_aed, 0.0);
    assert!(!on_time.is_overdue);
    assert_eq!(on_time.section, "§3.7.1");

    let late_init = compute_dha_sn03_2019_grace_math(10_000.0, 45, false);
    assert_eq!(late_init.grace_period_days, 30);
    assert_eq!(late_init.overdue_days, 15);
    assert!((late_init.penalty_aed - 45.0).abs() < 1e-6);
    assert!((late_init.adjusted_net_aed - 9955.0).abs() < 1e-6);
    assert!(late_init.is_overdue);
    assert_eq!(late_init.section, "§3.7.2");

    let late_resub = compute_dha_sn03_2019_grace_math(4_000.0, 31, true);
    assert_eq!(late_resub.grace_period_days, 21);
    assert_eq!(late_resub.overdue_days, 10);
    assert!((late_resub.penalty_aed - 12.0).abs() < 1e-6);
    assert!((late_resub.adjusted_net_aed - 3988.0).abs() < 1e-6);
    assert!(late_resub.is_overdue);
    assert_eq!(late_resub.section, "§3.8.4");
}

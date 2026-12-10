#!/usr/bin/env python3
"""tools/codegen_c99_formulary.py - Pure ISO C99 / WASM Formulary Code Generator

Reads corpus/taryaq_clinical.db (single source of truth) and generates:
  - adapters/taryaq_formulary_generated.h
  - adapters/taryaq_formulary_generated.c

Generated C99 code is 100% freestanding ISO C99 (-std=c99 -Wall -Wextra -Werror -O2)
with ZERO OS, filesystem, stdio, stdlib, sqlite3, or network syscalls so both the
native Rust runtime and client-side taryaq_safety.wasm share one canonical core.
"""

import argparse
import hashlib
import json
import os
import sqlite3
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_DB_PATH = os.path.join(ROOT_DIR, "corpus", "taryaq_clinical.db")
DEFAULT_OUT_H = os.path.join(ROOT_DIR, "adapters", "taryaq_formulary_generated.h")
DEFAULT_OUT_C = os.path.join(ROOT_DIR, "adapters", "taryaq_formulary_generated.c")


def c_escape(value) -> str:
    """Escape a Python string into a safe ISO C99 double-quoted string literal."""
    if value is None:
        return '""'
    s = str(value)
    out = ['"']
    for ch in s:
        code = ord(ch)
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        elif code < 0x20 or code == 0x7F:
            out.append(f"\\x{code:02x}")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def severity_to_code(sev: str) -> int:
    s = (sev or "").strip().upper()
    if s == "CONTRAINDICATED":
        return 2
    if s == "MAJOR":
        return 1
    return 0


def load_clinical_db(db_path: str):
    if not os.path.exists(db_path):
        raise FileNotFoundError(f"Clinical database not found: {db_path}")

    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    cur = conn.cursor()

    classes = cur.execute(
        """
        SELECT class_id, class_name, category, COALESCE(default_cyp_profile, 'NONE')
        FROM drug_classes
        ORDER BY class_id ASC
        """
    ).fetchall()

    drugs = cur.execute(
        """
        SELECT
            d.drug_id,
            d.atc_code,
            d.canonical_name,
            d.arabic_name,
            d.brand_names_json,
            d.drug_class_id,
            COALESCE(c.class_name, ''),
            COALESCE(d.renal_egfr_cutoff, 0.0),
            COALESCE(d.max_daily_dose_mg, 0.0),
            COALESCE(d.is_controlled_uae, 0),
            COALESCE(d.schedule_law_30_2021, ''),
            COALESCE(d.narrow_therapeutic_index, 0),
            COALESCE(d.cyp3a4_profile, 'NONE'),
            COALESCE(d.cyp2d6_profile, 'NONE'),
            COALESCE(d.cyp2c9_profile, 'NONE'),
            COALESCE(f.cyp2c19_profile, 'NONE'),
            COALESCE(d.p_gp_profile, 'NONE'),
            COALESCE(d.qt_risk, 'NONE'),
            COALESCE(d.hyperkalemia_risk, 0),
            COALESCE(d.serotonin_risk, 0),
            COALESCE(d.indications_icd10_json, '[]'),
            COALESCE(d.clinical_pearls, '')
        FROM drugs d
        LEFT JOIN drug_classes c ON d.drug_class_id = c.class_id
        LEFT JOIN formulary_drugs f ON d.atc_code = f.atc_code
        ORDER BY d.drug_id ASC
        """
    ).fetchall()

    interactions = cur.execute(
        """
        SELECT
            interaction_id,
            COALESCE(drug_a_id, 0),
            COALESCE(drug_b_id, 0),
            COALESCE(drug_a_atc, ''),
            COALESCE(drug_b_atc, ''),
            COALESCE(severity, severity_level, 'MODERATE'),
            COALESCE(alert_code, ''),
            COALESCE(clinical_rationale, clinical_action, ''),
            COALESCE(action_directive, clinical_action, ''),
            COALESCE(evidence_citation, ''),
            COALESCE(evidence_doc_id, ''),
            COALESCE(evidence_section, ''),
            COALESCE(evidence_sha256, '')
        FROM drug_interactions
        ORDER BY interaction_id ASC
        """
    ).fetchall()

    renal_rules = cur.execute(
        """
        SELECT
            rule_id,
            drug_id,
            egfr_min,
            egfr_max,
            COALESCE(contraindicated, 0),
            COALESCE(recommended_dose, ''),
            COALESCE(clinical_rationale, ''),
            COALESCE(evidence_sha256, '')
        FROM renal_dosing_guidelines
        ORDER BY rule_id ASC
        """
    ).fetchall()

    conn.close()

    canonical_payload = json.dumps(
        {
            "drug_classes": classes,
            "drugs": drugs,
            "drug_interactions": interactions,
            "renal_dosing_guidelines": renal_rules,
        },
        ensure_ascii=False,
        separators=(",", ":"),
    )
    rules_sha256 = hashlib.sha256(canonical_payload.encode("utf-8")).hexdigest()

    return classes, drugs, interactions, renal_rules, rules_sha256


def generate_header(classes, drugs, interactions, renal_rules, rules_sha256: str) -> str:
    return f"""/* AUTO-GENERATED FILE — DO NOT EDIT MANUALLY.
 * Generated by tools/codegen_c99_formulary.py from corpus/taryaq_clinical.db
 * Pure ISO C99 (-std=c99 -Wall -Wextra -Werror -O2), zero OS/network syscalls.
 * Shared Single Source of Truth for native Rust FFI and client-side taryaq_safety.wasm.
 */
#ifndef TARYAQ_FORMULARY_GENERATED_H
#define TARYAQ_FORMULARY_GENERATED_H

#include <stddef.h>
#include <stdint.h>
#include <stdbool.h>

#ifdef __cplusplus
extern "C" {{
#endif

#define TARYAQ_FORMULARY_CLASS_COUNT        {len(classes)}u
#define TARYAQ_FORMULARY_DRUG_COUNT         {len(drugs)}u
#define TARYAQ_FORMULARY_INTERACTION_COUNT  {len(interactions)}u
#define TARYAQ_FORMULARY_RENAL_RULE_COUNT   {len(renal_rules)}u
#define TARYAQ_FORMULARY_RULES_SHA256       "{rules_sha256}"

#define TARYAQ_SEV_MODERATE        0
#define TARYAQ_SEV_MAJOR           1
#define TARYAQ_SEV_CONTRAINDICATED 2

/* WASM / Freestanding Verdict Codes (matches taryaq_verdict_t ABI) */
#define TARYAQ_WASM_SAFE                   0
#define TARYAQ_WASM_WARN                   1
#define TARYAQ_WASM_CONTROLLED_GATE        2
#define TARYAQ_WASM_CONTRAINDICATION_BLOCK 3
#define TARYAQ_WASM_UNVERIFIED_REVIEW      4

typedef struct {{
    int         class_id;
    const char *class_name;
    const char *category;
    const char *default_cyp_profile;
}} taryaq_c99_drug_class_t;

typedef struct {{
    int         drug_id;
    const char *atc_code;
    const char *canonical_name;
    const char *arabic_name;
    const char *brand_names_pipe; /* Pipe-delimited brand names, e.g. "|Klacid|Biaxin|" */
    int         drug_class_id;
    const char *class_name;
    double      renal_egfr_cutoff;
    double      max_daily_dose_mg;
    bool        is_controlled_uae;
    const char *schedule_law_30_2021;
    bool        narrow_therapeutic_index;
    const char *cyp3a4_profile;
    const char *cyp2d6_profile;
    const char *cyp2c9_profile;
    const char *cyp2c19_profile;
    const char *p_gp_profile;
    const char *qt_risk;
    bool        hyperkalemia_risk;
    bool        serotonin_risk;
    const char *indications_icd10_json;
    const char *clinical_pearls;
}} taryaq_c99_drug_t;

typedef struct {{
    int         interaction_id;
    int         drug_a_id;
    int         drug_b_id;
    const char *drug_a_atc;
    const char *drug_b_atc;
    int         severity_code;
    const char *severity;
    const char *alert_code;
    const char *clinical_rationale;
    const char *action_directive;
    const char *evidence_citation;
    const char *evidence_doc_id;
    const char *evidence_section;
    const char *evidence_sha256;
}} taryaq_c99_interaction_t;

typedef struct {{
    int         rule_id;
    int         drug_id;
    double      egfr_min;
    double      egfr_max;
    bool        contraindicated;
    const char *recommended_dose;
    const char *clinical_rationale;
    const char *evidence_sha256;
}} taryaq_c99_renal_rule_t;

/* Metadata & table accessors */
const char *taryaq_c99_rules_sha256(void);
size_t      taryaq_c99_class_count(void);
size_t      taryaq_c99_drug_count(void);
size_t      taryaq_c99_interaction_count(void);
size_t      taryaq_c99_renal_rule_count(void);

const taryaq_c99_drug_class_t  *taryaq_c99_get_class(size_t index);
const taryaq_c99_drug_t        *taryaq_c99_get_drug(size_t index);
const taryaq_c99_interaction_t *taryaq_c99_get_interaction(size_t index);
const taryaq_c99_renal_rule_t  *taryaq_c99_get_renal_rule(size_t index);

/* Pure zero-syscall lookup functions */
const taryaq_c99_drug_t        *taryaq_c99_lookup_drug(const char *query);
const taryaq_c99_interaction_t *taryaq_c99_lookup_interaction_by_ids(int drug_a_id, int drug_b_id);
const taryaq_c99_interaction_t *taryaq_c99_lookup_interaction(const char *drug_a, const char *drug_b);
const taryaq_c99_renal_rule_t  *taryaq_c99_lookup_renal_rule(int drug_id, double egfr);

/* Pure freestanding WASM-ready safety evaluator (zero OS/network/SQLite syscalls) */
int taryaq_wasm_evaluate_pair(const char *primary_drug, const char *concurrent_drug, double egfr);
uint32_t taryaq_c99_law30_max_days(const char *schedule);
uint32_t taryaq_c99_law30_max_refills(const char *schedule);
int taryaq_wasm_check_controlled_duration(const char *drug_name, uint32_t prescribed_days, uint32_t refills_requested);

#ifdef __cplusplus
}}
#endif

#endif /* TARYAQ_FORMULARY_GENERATED_H */
"""


def generate_source(classes, drugs, interactions, renal_rules, rules_sha256: str) -> str:
    class_rows = []
    for cid, cname, cat, cyp in classes:
        class_rows.append(
            f"    {{ {cid}, {c_escape(cname)}, {c_escape(cat)}, {c_escape(cyp)} }}"
        )

    drug_rows = []
    for row in drugs:
        (
            did, atc, cname, ar_name, brands_json, cid, cls_name,
            renal_cutoff, max_dose, is_ctrl, sched, nti,
            c3a4, c2d6, c2c9, c2c19, pgp, qt, hyperk, sero,
            icd10_json, pearls,
        ) = row
        try:
            brands = json.loads(brands_json) if brands_json else []
        except json.JSONDecodeError:
            brands = []
        clean_brands = [b.strip() for b in brands if isinstance(b, str) and b.strip()]
        brands_pipe = "|" + "|".join(clean_brands) + "|" if clean_brands else ""
        drug_rows.append(
            "    { "
            f"{did}, {c_escape(atc)}, {c_escape(cname)}, {c_escape(ar_name)}, "
            f"{c_escape(brands_pipe)}, {cid}, {c_escape(cls_name)}, "
            f"{float(renal_cutoff):.2f}, {float(max_dose):.2f}, "
            f"{'true' if is_ctrl else 'false'}, {c_escape(sched)}, "
            f"{'true' if nti else 'false'}, "
            f"{c_escape(c3a4)}, {c_escape(c2d6)}, {c_escape(c2c9)}, "
            f"{c_escape(c2c19)}, {c_escape(pgp)}, {c_escape(qt)}, "
            f"{'true' if hyperk else 'false'}, {'true' if sero else 'false'}, "
            f"{c_escape(icd10_json)}, {c_escape(pearls)}"
            " }"
        )

    inter_rows = []
    for row in interactions:
        (
            iid, da_id, db_id, da_atc, db_atc, sev, alert_code,
            rationale, action, citation, doc_id, section, sha,
        ) = row
        sev_code = severity_to_code(sev)
        inter_rows.append(
            "    { "
            f"{iid}, {da_id}, {db_id}, {c_escape(da_atc)}, {c_escape(db_atc)}, "
            f"{sev_code}, {c_escape(sev)}, {c_escape(alert_code)}, "
            f"{c_escape(rationale)}, {c_escape(action)}, {c_escape(citation)}, "
            f"{c_escape(doc_id)}, {c_escape(section)}, {c_escape(sha)}"
            " }"
        )

    renal_rows = []
    for row in renal_rules:
        rid, did, emin, emax, contra, dose, rationale, sha = row
        renal_rows.append(
            "    { "
            f"{rid}, {did}, {float(emin):.2f}, {float(emax):.2f}, "
            f"{'true' if contra else 'false'}, {c_escape(dose)}, "
            f"{c_escape(rationale)}, {c_escape(sha)}"
            " }"
        )

    classes_body = ",\n".join(class_rows)
    drugs_body = ",\n".join(drug_rows)
    inters_body = ",\n".join(inter_rows)
    renal_body = ",\n".join(renal_rows)

    return f"""/* AUTO-GENERATED FILE — DO NOT EDIT MANUALLY.
 * Generated by tools/codegen_c99_formulary.py from corpus/taryaq_clinical.db
 * Pure ISO C99 (-std=c99 -Wall -Wextra -Werror -O2), zero OS/network syscalls.
 * Rules SHA-256: {rules_sha256}
 */

#include "taryaq_formulary_generated.h"

/* ========================================================================= */
/* Pure Freestanding C99 String Helpers (zero libc/OS syscalls for WASM)     */
/* ========================================================================= */

static unsigned char c99_ascii_lower(unsigned char c) {{
    if (c >= (unsigned char)'A' && c <= (unsigned char)'Z') {{
        return (unsigned char)(c + ('a' - 'A'));
    }}
    return c;
}}

static bool c99_is_ascii_alnum(unsigned char c) {{
    return (c >= (unsigned char)'a' && c <= (unsigned char)'z') ||
           (c >= (unsigned char)'A' && c <= (unsigned char)'Z') ||
           (c >= (unsigned char)'0' && c <= (unsigned char)'9');
}}

static size_t c99_strlen(const char *s) {{
    size_t n = 0;
    if (!s) return 0;
    while (s[n] != '\\0') n++;
    return n;
}}

static bool c99_streq_nocase(const char *a, const char *b) {{
    if (!a || !b) return false;
    size_t i = 0;
    while (a[i] != '\\0' && b[i] != '\\0') {{
        if (c99_ascii_lower((unsigned char)a[i]) != c99_ascii_lower((unsigned char)b[i])) {{
            return false;
        }}
        i++;
    }}
    return a[i] == '\\0' && b[i] == '\\0';
}}

static bool c99_streq_nocase_len(const char *a, size_t a_len, const char *b, size_t b_len) {{
    if (!a || !b || a_len != b_len) return false;
    for (size_t i = 0; i < a_len; ++i) {{
        if (c99_ascii_lower((unsigned char)a[i]) != c99_ascii_lower((unsigned char)b[i])) {{
            return false;
        }}
    }}
    return true;
}}

/* Check if needle appears inside haystack as a case-insensitive substring.
 * For ASCII needles, enforce token boundaries so short names don't falsely match. */
static bool c99_contains_token_nocase(const char *haystack, const char *needle, size_t needle_len) {{
    if (!haystack || !needle || needle_len == 0) return false;
    size_t h_len = c99_strlen(haystack);
    if (needle_len > h_len) return false;

    bool needle_is_ascii = ((unsigned char)needle[0] < 128u);

    for (size_t i = 0; i + needle_len <= h_len; ++i) {{
        size_t j = 0;
        while (j < needle_len &&
               c99_ascii_lower((unsigned char)haystack[i + j]) ==
               c99_ascii_lower((unsigned char)needle[j])) {{
            j++;
        }}
        if (j == needle_len) {{
            if (!needle_is_ascii) {{
                return true;
            }}
            bool left_ok = (i == 0) || !c99_is_ascii_alnum((unsigned char)haystack[i - 1]);
            bool right_ok = (i + needle_len == h_len) || !c99_is_ascii_alnum((unsigned char)haystack[i + needle_len]);
            if (left_ok && right_ok) {{
                return true;
            }}
        }}
    }}
    return false;
}}

static bool c99_ends_with_nocase(const char *s, const char *suffix) {{
    if (!s || !suffix) return false;
    size_t sl = c99_strlen(s);
    size_t sufl = c99_strlen(suffix);
    if (sufl > sl) return false;
    return c99_streq_nocase(s + (sl - sufl), suffix);
}}

/* Trim leading/trailing ASCII whitespace and return span */
static void c99_trim_span(const char *s, const char **out_start, size_t *out_len) {{
    if (!s) {{
        *out_start = "";
        *out_len = 0;
        return;
    }}
    const char *p = s;
    while (*p == ' ' || *p == '\\t' || *p == '\\n' || *p == '\\r') p++;
    size_t len = c99_strlen(p);
    while (len > 0 && (p[len - 1] == ' ' || p[len - 1] == '\\t' || p[len - 1] == '\\n' || p[len - 1] == '\\r')) {{
        len--;
    }}
    *out_start = p;
    *out_len = len;
}}

/* Match pipe-delimited brand list "|BrandA|BrandB|" */
static bool c99_match_brand_exact(const char *brands_pipe, const char *q, size_t q_len) {{
    if (!brands_pipe || brands_pipe[0] != '|' || q_len == 0) return false;
    const char *p = brands_pipe + 1;
    while (*p != '\\0') {{
        const char *start = p;
        while (*p != '\\0' && *p != '|') p++;
        size_t blen = (size_t)(p - start);
        if (blen > 0 && c99_streq_nocase_len(start, blen, q, q_len)) {{
            return true;
        }}
        if (*p == '|') p++;
    }}
    return false;
}}

static bool c99_match_brand_in_query(const char *brands_pipe, const char *query) {{
    if (!brands_pipe || brands_pipe[0] != '|' || !query) return false;
    const char *p = brands_pipe + 1;
    while (*p != '\\0') {{
        const char *start = p;
        while (*p != '\\0' && *p != '|') p++;
        size_t blen = (size_t)(p - start);
        if (blen >= 3 && c99_contains_token_nocase(query, start, blen)) {{
            return true;
        }}
        if (*p == '|') p++;
    }}
    return false;
}}

/* IEEE-754 finite check without <math.h> for freestanding WASM compatibility */
static bool c99_is_valid_egfr(double egfr) {{
    if (egfr != egfr) return false; /* NaN check */
    if (egfr <= 0.0 || egfr > 250.0) return false;
    return true;
}}

/* ========================================================================= */
/* Static Const Clinical Formulary Tables (Single Source of Truth)           */
/* ========================================================================= */

static const taryaq_c99_drug_class_t g_taryaq_drug_classes[TARYAQ_FORMULARY_CLASS_COUNT] = {{
{classes_body}
}};

static const taryaq_c99_drug_t g_taryaq_formulary_drugs[TARYAQ_FORMULARY_DRUG_COUNT] = {{
{drugs_body}
}};

static const taryaq_c99_interaction_t g_taryaq_drug_interactions[TARYAQ_FORMULARY_INTERACTION_COUNT] = {{
{inters_body}
}};

static const taryaq_c99_renal_rule_t g_taryaq_renal_rules[TARYAQ_FORMULARY_RENAL_RULE_COUNT] = {{
{renal_body}
}};

/* ========================================================================= */
/* Public Table Accessors                                                    */
/* ========================================================================= */

const char *taryaq_c99_rules_sha256(void) {{
    return TARYAQ_FORMULARY_RULES_SHA256;
}}

size_t taryaq_c99_class_count(void) {{
    return TARYAQ_FORMULARY_CLASS_COUNT;
}}

size_t taryaq_c99_drug_count(void) {{
    return TARYAQ_FORMULARY_DRUG_COUNT;
}}

size_t taryaq_c99_interaction_count(void) {{
    return TARYAQ_FORMULARY_INTERACTION_COUNT;
}}

size_t taryaq_c99_renal_rule_count(void) {{
    return TARYAQ_FORMULARY_RENAL_RULE_COUNT;
}}

const taryaq_c99_drug_class_t *taryaq_c99_get_class(size_t index) {{
    if (index >= TARYAQ_FORMULARY_CLASS_COUNT) return NULL;
    return &g_taryaq_drug_classes[index];
}}

const taryaq_c99_drug_t *taryaq_c99_get_drug(size_t index) {{
    if (index >= TARYAQ_FORMULARY_DRUG_COUNT) return NULL;
    return &g_taryaq_formulary_drugs[index];
}}

const taryaq_c99_interaction_t *taryaq_c99_get_interaction(size_t index) {{
    if (index >= TARYAQ_FORMULARY_INTERACTION_COUNT) return NULL;
    return &g_taryaq_drug_interactions[index];
}}

const taryaq_c99_renal_rule_t *taryaq_c99_get_renal_rule(size_t index) {{
    if (index >= TARYAQ_FORMULARY_RENAL_RULE_COUNT) return NULL;
    return &g_taryaq_renal_rules[index];
}}

/* ========================================================================= */
/* Zero-Syscall Lookup Functions                                             */
/* ========================================================================= */

const taryaq_c99_drug_t *taryaq_c99_lookup_drug(const char *query) {{
    const char *q = NULL;
    size_t q_len = 0;
    c99_trim_span(query, &q, &q_len);
    if (q_len == 0) return NULL;

    /* Pass 1: Exact match on canonical_name, atc_code, arabic_name, or brand name */
    for (size_t i = 0; i < TARYAQ_FORMULARY_DRUG_COUNT; ++i) {{
        const taryaq_c99_drug_t *d = &g_taryaq_formulary_drugs[i];
        if (c99_streq_nocase_len(d->canonical_name, c99_strlen(d->canonical_name), q, q_len) ||
            c99_streq_nocase_len(d->atc_code, c99_strlen(d->atc_code), q, q_len) ||
            c99_streq_nocase_len(d->arabic_name, c99_strlen(d->arabic_name), q, q_len) ||
            c99_match_brand_exact(d->brand_names_pipe, q, q_len)) {{
            return d;
        }}
    }}

    /* Pass 2: Token-bounded containment (handles dosage strings like "Colchicine 0.5mg", "Ibuprofen 400mg") */
    const taryaq_c99_drug_t *best = NULL;
    size_t best_len = 0;
    for (size_t i = 0; i < TARYAQ_FORMULARY_DRUG_COUNT; ++i) {{
        const taryaq_c99_drug_t *d = &g_taryaq_formulary_drugs[i];
        size_t cname_len = c99_strlen(d->canonical_name);
        size_t ar_len = c99_strlen(d->arabic_name);
        if (cname_len >= 3 && c99_contains_token_nocase(q, d->canonical_name, cname_len)) {{
            if (cname_len > best_len) {{
                best = d;
                best_len = cname_len;
            }}
        }} else if (ar_len >= 4 && c99_contains_token_nocase(q, d->arabic_name, ar_len)) {{
            if (ar_len > best_len) {{
                best = d;
                best_len = ar_len;
            }}
        }} else if (c99_match_brand_in_query(d->brand_names_pipe, q)) {{
            if (!best) {{
                best = d;
                best_len = 3;
            }}
        }}
    }}
    return best;
}}

const taryaq_c99_interaction_t *taryaq_c99_lookup_interaction_by_ids(int drug_a_id, int drug_b_id) {{
    if (drug_a_id <= 0 || drug_b_id <= 0 || drug_a_id == drug_b_id) return NULL;
    const taryaq_c99_interaction_t *best = NULL;
    for (size_t i = 0; i < TARYAQ_FORMULARY_INTERACTION_COUNT; ++i) {{
        const taryaq_c99_interaction_t *it = &g_taryaq_drug_interactions[i];
        if ((it->drug_a_id == drug_a_id && it->drug_b_id == drug_b_id) ||
            (it->drug_a_id == drug_b_id && it->drug_b_id == drug_a_id)) {{
            if (!best || it->severity_code > best->severity_code) {{
                best = it;
            }}
        }}
    }}
    return best;
}}

const taryaq_c99_interaction_t *taryaq_c99_lookup_interaction(const char *drug_a, const char *drug_b) {{
    const taryaq_c99_drug_t *da = taryaq_c99_lookup_drug(drug_a);
    const taryaq_c99_drug_t *db = taryaq_c99_lookup_drug(drug_b);
    if (!da || !db) return NULL;
    return taryaq_c99_lookup_interaction_by_ids(da->drug_id, db->drug_id);
}}

const taryaq_c99_renal_rule_t *taryaq_c99_lookup_renal_rule(int drug_id, double egfr) {{
    if (drug_id <= 0 || !c99_is_valid_egfr(egfr)) return NULL;
    for (size_t i = 0; i < TARYAQ_FORMULARY_RENAL_RULE_COUNT; ++i) {{
        const taryaq_c99_renal_rule_t *r = &g_taryaq_renal_rules[i];
        if (r->drug_id == drug_id && egfr >= r->egfr_min && egfr <= r->egfr_max) {{
            return r;
        }}
    }}
    return NULL;
}}

/* ========================================================================= */
/* Pure Freestanding WASM-Ready Safety Evaluator                             */
/* ========================================================================= */

int taryaq_wasm_evaluate_pair(const char *primary_drug, const char *concurrent_drug, double egfr) {{
    if (!primary_drug || primary_drug[0] == '\\0') {{
        return TARYAQ_WASM_CONTRAINDICATION_BLOCK;
    }}
    if (!c99_is_valid_egfr(egfr)) {{
        return TARYAQ_WASM_CONTRAINDICATION_BLOCK;
    }}

    const taryaq_c99_drug_t *da = taryaq_c99_lookup_drug(primary_drug);
    bool has_concurrent = (concurrent_drug != NULL && concurrent_drug[0] != '\\0' &&
                           !c99_streq_nocase(concurrent_drug, "none") &&
                           !c99_streq_nocase(concurrent_drug, "-"));
    const taryaq_c99_drug_t *db = has_concurrent ? taryaq_c99_lookup_drug(concurrent_drug) : NULL;

    /* Fail-closed for unmodeled drugs */
    if (!da || (has_concurrent && !db)) {{
        return TARYAQ_WASM_UNVERIFIED_REVIEW;
    }}

    bool has_colchicine = c99_streq_nocase(da->atc_code, "M04AC01") ||
                          (db && c99_streq_nocase(db->atc_code, "M04AC01"));
    bool has_clarithro  = c99_streq_nocase(da->atc_code, "J01FA09") ||
                          (db && c99_streq_nocase(db->atc_code, "J01FA09"));
    bool has_metformin  = c99_streq_nocase(da->atc_code, "A10BA02") ||
                          (db && c99_streq_nocase(db->atc_code, "A10BA02"));

    /* 1. Colchicine + Clarithromycin: hard-block < 60, severe warn/avoid >= 60 (never SAFE) */
    if (has_colchicine && has_clarithro) {{
        if (egfr < 60.0) {{
            return TARYAQ_WASM_CONTRAINDICATION_BLOCK;
        }}
        return TARYAQ_WASM_WARN;
    }}

    /* 2. Colchicine monotherapy in dialysis / ESRD (eGFR < 15) -> hard block */
    if (has_colchicine && egfr < 15.0) {{
        return TARYAQ_WASM_CONTRAINDICATION_BLOCK;
    }}

    /* 3. Metformin renal cutoffs */
    if (has_metformin && egfr < 30.0) {{
        return TARYAQ_WASM_CONTRAINDICATION_BLOCK;
    }}
    if (has_metformin && egfr < 45.0) {{
        return TARYAQ_WASM_WARN;
    }}

    /* 4. Pairwise interaction lookup from generated SQLite formulary */
    if (has_concurrent && db) {{
        const taryaq_c99_interaction_t *inter = taryaq_c99_lookup_interaction_by_ids(da->drug_id, db->drug_id);
        if (inter) {{
            if (inter->severity_code == TARYAQ_SEV_CONTRAINDICATED) {{
                return TARYAQ_WASM_CONTRAINDICATION_BLOCK;
            }}
            if (inter->severity_code == TARYAQ_SEV_MAJOR) {{
                return TARYAQ_WASM_WARN;
            }}
            /* Non-SAFE MODERATE clinical interactions (e.g., Levothyroxine + Ferrous Sulfate) WARN */
            if (!c99_ends_with_nocase(inter->alert_code, "_SAFE")) {{
                return TARYAQ_WASM_WARN;
            }}
        }} else {{
            /* Fail-closed for unmodeled pairs */
            return TARYAQ_WASM_UNVERIFIED_REVIEW;
        }}
    }}

    /* 5. UAE Controlled substance gate */
    if (da->is_controlled_uae || (db && db->is_controlled_uae)) {{
        return TARYAQ_WASM_CONTROLLED_GATE;
    }}

    return TARYAQ_WASM_SAFE;
}}

uint32_t taryaq_c99_law30_max_days(const char *schedule) {{
    if (!schedule || schedule[0] == '\\0') return 0u;
    if (c99_streq_nocase(schedule, "Narcotic") ||
        c99_streq_nocase(schedule, "Schedule_1") ||
        c99_streq_nocase(schedule, "SCHEDULE_1_NARCOTIC")) {{
        return 15u;
    }}
    if (c99_streq_nocase(schedule, "Controlled_A") ||
        c99_streq_nocase(schedule, "Controlled_B") ||
        c99_streq_nocase(schedule, "Semi_Controlled") ||
        c99_streq_nocase(schedule, "Schedule_2") ||
        c99_streq_nocase(schedule, "SCHEDULE_2_PSYCHOTROPIC")) {{
        return 30u;
    }}
    return 0u;
}}

uint32_t taryaq_c99_law30_max_refills(const char *schedule) {{
    if (!schedule || schedule[0] == '\\0') return 0u;
    if (c99_streq_nocase(schedule, "Narcotic") ||
        c99_streq_nocase(schedule, "Schedule_1") ||
        c99_streq_nocase(schedule, "SCHEDULE_1_NARCOTIC")) {{
        return 0u;
    }}
    if (c99_streq_nocase(schedule, "Controlled_A") ||
        c99_streq_nocase(schedule, "Controlled_B") ||
        c99_streq_nocase(schedule, "Semi_Controlled") ||
        c99_streq_nocase(schedule, "Schedule_2") ||
        c99_streq_nocase(schedule, "SCHEDULE_2_PSYCHOTROPIC")) {{
        return 1u;
    }}
    return 0u;
}}

int taryaq_wasm_check_controlled_duration(const char *drug_name, uint32_t prescribed_days, uint32_t refills_requested) {{
    if (!drug_name || drug_name[0] == '\\0') {{
        return TARYAQ_WASM_CONTRAINDICATION_BLOCK;
    }}
    const taryaq_c99_drug_t *d = taryaq_c99_lookup_drug(drug_name);
    if (!d) {{
        return TARYAQ_WASM_UNVERIFIED_REVIEW;
    }}
    if (!d->is_controlled_uae) {{
        return TARYAQ_WASM_SAFE;
    }}
    uint32_t max_days = taryaq_c99_law30_max_days(d->schedule_law_30_2021);
    uint32_t max_refills = taryaq_c99_law30_max_refills(d->schedule_law_30_2021);
    if (max_days == 0u) max_days = 30u;
    if (prescribed_days == 0u || prescribed_days > max_days || refills_requested > max_refills) {{
        return TARYAQ_WASM_CONTRAINDICATION_BLOCK;
    }}
    return TARYAQ_WASM_SAFE;
}}
"""


def main():
    parser = argparse.ArgumentParser(
        description="Generate pure ISO C99/WASM formulary tables from corpus/taryaq_clinical.db"
    )
    parser.add_argument("--db", default=DEFAULT_DB_PATH, help="Path to taryaq_clinical.db")
    parser.add_argument("--out-h", default=DEFAULT_OUT_H, help="Output C99 header path")
    parser.add_argument("--out-c", default=DEFAULT_OUT_C, help="Output C99 source path")
    args = parser.parse_args()

    classes, drugs, interactions, renal_rules, rules_sha256 = load_clinical_db(args.db)

    header_src = generate_header(classes, drugs, interactions, renal_rules, rules_sha256)
    c_src = generate_source(classes, drugs, interactions, renal_rules, rules_sha256)

    os.makedirs(os.path.dirname(os.path.abspath(args.out_h)), exist_ok=True)
    os.makedirs(os.path.dirname(os.path.abspath(args.out_c)), exist_ok=True)

    with open(args.out_h, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(header_src)
    with open(args.out_c, "w", encoding="utf-8", newline="\n") as fc:
        fc.write(c_src)

    print(f"[SUCCESS] Generated pure ISO C99 formulary from {args.db}")
    print(f"          - Header: {args.out_h}")
    print(f"          - Source: {args.out_c}")
    print(f"          - Drugs: {len(drugs)} | Classes: {len(classes)} | Interactions: {len(interactions)} | Renal Rules: {len(renal_rules)}")
    print(f"          - Rules SHA-256: {rules_sha256}")


if __name__ == "__main__":
    main()

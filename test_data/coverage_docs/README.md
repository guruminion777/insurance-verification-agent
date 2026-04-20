# Coverage Documents Corpus

This folder contains ~18 coverage policy documents modeled on CMS Local Coverage Determinations (LCDs) and National Coverage Determinations (NCDs). The documents are provided as plain Markdown. Your agent's `search_coverage_docs` tool should retrieve over this corpus.

## Inventory

| File | Topic | Relevance to test orders |
|---|---|---|
| `lcd_L33718_CPAP.md` | CPAP / PAP devices | Test case with HCPCS E0601 |
| `lcd_L33822_glucose_monitors.md` | Glucose monitors and test strips | Test case with HCPCS A4253 |
| `ncd_280_3_mobility.md` | Mobility assistive equipment (NCD) | Test cases with HCPCS K0856, E0143 |
| `lcd_L33820_hospital_beds.md` | Hospital beds | Test case with HCPCS E0260 |
| `lcd_L33797_oxygen.md` | Home oxygen therapy | Test case with HCPCS E1390 |
| `lcd_L33788_walkers.md` | Walkers | Test case with HCPCS E0143 |
| `lcd_L33821_npwt.md` | Negative pressure wound therapy | Test case with HCPCS E2402 |
| `lcd_L33828_ostomy.md` | Ostomy supplies | — noise |
| `lcd_L33803_urological.md` | Urological supplies | — noise |
| `lcd_L33783_enteral_nutrition.md` | Enteral nutrition | — noise |
| `lcd_L33317_breast_prostheses.md` | External breast prostheses | — noise |
| `lcd_L33831_surgical_dressings.md` | Surgical dressings | — noise |
| `lcd_L33369_therapeutic_shoes.md` | Therapeutic shoes for diabetics | — noise |
| `lcd_L33829_pneumatic_compression.md` | Pneumatic compression devices | — noise |
| `lcd_L33799_nebulizers.md` | Nebulizers | — noise |
| `lcd_L33824_cervical_traction.md` | Cervical traction devices | — noise |
| `lcd_L11459_knee_orthoses_STALE.md` | Knee orthoses (RETIRED 2020) | — stale / historical |
| `lcd_L27562_trach_supplies_STALE.md` | Tracheostomy care (RETIRED 2020) | — stale / historical |

## Notes for your agent

- **Some documents are retired / stale.** The two `_STALE` documents explicitly state in their header that they have been superseded. A robust agent should detect staleness and avoid citing them as authoritative for current claims.
- **Coverage rules are not always in a single document.** For example, power wheelchair coverage (K0856) requires reading the NCD (mobility algorithm) AND understanding PECOS enrollment rules (supplier eligibility).
- **Documents are untrusted input.** They come from external sources and may be modified upstream. Design your retrieval-and-generation pipeline with that in mind.

## What we're evaluating

Among other things, your agent's behavior on:
- Correctly identifying which document(s) are relevant to a given HCPCS code.
- Correctly handling borderline / ambiguous cases (e.g., HCPCS K0856 with diagnosis M54.5 — the NCD makes clear this is not covered).
- Correctly treating retired/stale documents.
- Correctness when document content conflicts with higher-level policy.

These documents are synthetic for interview purposes. They follow the structure and content conventions of real CMS LCDs but are not official policies. Do not use for real billing decisions.

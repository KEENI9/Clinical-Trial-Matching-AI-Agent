import csv
import time
from pathlib import Path
from typing import Dict, List

from app import score_and_explain, search_trials

SYNTHETIC_CASES: List[Dict] = [
    {"id": "C01", "specialty": "Endocrinology", "condition": "Type 2 Diabetes", "age": 54, "sex": "Female", "location": "United States", "keywords": ["metformin", "HbA1c"], "expected_terms": ["diabetes", "metformin", "hba1c", "glycemic"]},
    {"id": "C02", "specialty": "Oncology", "condition": "Non-Small Cell Lung Cancer", "age": 63, "sex": "Male", "location": "United States", "keywords": ["EGFR", "stage IV"], "expected_terms": ["lung", "nsclc", "egfr", "carcinoma"]},
    {"id": "C03", "specialty": "Oncology", "condition": "Breast Cancer", "age": 48, "sex": "Female", "location": "United States", "keywords": ["HER2", "metastatic"], "expected_terms": ["breast", "her2", "metastatic"]},
    {"id": "C04", "specialty": "Cardiology", "condition": "Heart Failure", "age": 68, "sex": "Male", "location": "United States", "keywords": ["ejection fraction", "HFrEF"], "expected_terms": ["heart failure", "ejection", "hfref", "cardiac"]},
    {"id": "C05", "specialty": "Cardiology", "condition": "Atrial Fibrillation", "age": 71, "sex": "Female", "location": "United States", "keywords": ["ablation", "anticoagulation"], "expected_terms": ["atrial fibrillation", "afib", "ablation"]},
    {"id": "C06", "specialty": "Neurology", "condition": "Alzheimer Disease", "age": 74, "sex": "Female", "location": "United States", "keywords": ["amyloid", "cognitive"], "expected_terms": ["alzheimer", "dementia", "amyloid", "cognitive"]},
    {"id": "C07", "specialty": "Neurology", "condition": "Parkinson Disease", "age": 65, "sex": "Male", "location": "United States", "keywords": ["levodopa", "motor"], "expected_terms": ["parkinson", "levodopa", "motor"]},
    {"id": "C08", "specialty": "Neurology", "condition": "Multiple Sclerosis", "age": 36, "sex": "Female", "location": "United States", "keywords": ["relapsing", "MRI"], "expected_terms": ["multiple sclerosis", "relapsing", "rrms"]},
    {"id": "C09", "specialty": "Pulmonology", "condition": "Asthma", "age": 29, "sex": "Female", "location": "United States", "keywords": ["eosinophilic", "inhaler"], "expected_terms": ["asthma", "eosinophilic", "inhaled"]},
    {"id": "C10", "specialty": "Pulmonology", "condition": "COPD", "age": 66, "sex": "Male", "location": "United States", "keywords": ["exacerbation", "FEV1"], "expected_terms": ["copd", "pulmonary", "fev1", "exacerbation"]},
    {"id": "C11", "specialty": "Rheumatology", "condition": "Rheumatoid Arthritis", "age": 51, "sex": "Female", "location": "United States", "keywords": ["methotrexate", "biologic"], "expected_terms": ["rheumatoid", "arthritis", "methotrexate"]},
    {"id": "C12", "specialty": "Gastroenterology", "condition": "Ulcerative Colitis", "age": 34, "sex": "Male", "location": "United States", "keywords": ["endoscopy", "remission"], "expected_terms": ["colitis", "ulcerative", "remission"]},
    {"id": "C13", "specialty": "Nephrology", "condition": "Chronic Kidney Disease", "age": 62, "sex": "Male", "location": "United States", "keywords": ["eGFR", "proteinuria"], "expected_terms": ["kidney", "renal", "egfr", "ckd"]},
    {"id": "C14", "specialty": "Psychiatry", "condition": "Major Depressive Disorder", "age": 41, "sex": "Female", "location": "United States", "keywords": ["SSRI", "treatment-resistant"], "expected_terms": ["depress", "mdd", "antidepressant"]},
    {"id": "C15", "specialty": "Oncology", "condition": "Prostate Cancer", "age": 69, "sex": "Male", "location": "United States", "keywords": ["PSA", "metastatic"], "expected_terms": ["prostate", "psa", "metastatic"]},
    {"id": "C16", "specialty": "Oncology", "condition": "Melanoma", "age": 57, "sex": "Male", "location": "United States", "keywords": ["immunotherapy", "PD-1"], "expected_terms": ["melanoma", "immunotherapy", "pd-1"]},
    {"id": "C17", "specialty": "Dermatology", "condition": "Atopic Dermatitis", "age": 24, "sex": "Female", "location": "United States", "keywords": ["EASI", "pruritus"], "expected_terms": ["dermatitis", "eczema", "pruritus", "easi"]},
    {"id": "C18", "specialty": "Endocrinology", "condition": "Obesity", "age": 45, "sex": "Female", "location": "United States", "keywords": ["BMI", "GLP-1"], "expected_terms": ["obesity", "weight", "bmi", "glp-1"]},
    {"id": "C19", "specialty": "Hematology", "condition": "Sickle Cell Disease", "age": 22, "sex": "Male", "location": "United States", "keywords": ["vaso-occlusive", "hemoglobin"], "expected_terms": ["sickle", "hemoglobin", "vaso-occlusive"]},
    {"id": "C20", "specialty": "Infectious Disease", "condition": "HIV", "age": 38, "sex": "Male", "location": "United States", "keywords": ["antiretroviral", "viral load"], "expected_terms": ["hiv", "antiretroviral", "viral"]},
]


def is_clinically_relevant(score: int, warnings: List[str], meta: Dict, expected_terms: List[str]) -> bool:
    hard_fail = any(
        ("Minimum age" in w) or ("Maximum age" in w) or ("Restricted to" in w)
        for w in warnings
    )
    if hard_fail or score < 65:
        return False
    blob = f"{meta['title']} {meta['conditions']} {meta['criteria']}".lower()
    return any(term.lower() in blob for term in expected_terms)


def run_benchmark() -> None:
    top1_hits = 0
    top5_hits = 0
    rows = []

    print(f"Running live ClinicalTrials.gov API v2 benchmark on {len(SYNTHETIC_CASES)} synthetic cases...\n")

    for case in SYNTHETIC_CASES:
        try:
            studies = search_trials(case["condition"], case["location"], page_size=25)
        except Exception as exc:
            print(f"[{case['id']}] API ERROR for {case['condition']}: {exc}")
            rows.append({
                "Case ID": case["id"],
                "Specialty": case["specialty"],
                "Condition": case["condition"],
                "Top-1 Hit": False,
                "Top-5 Hit": False,
                "Top-1 NCT": "ERROR",
                "Top-1 Score": 0,
                "Trials Evaluated": 0,
            })
            continue

        ranked = []
        for s in studies:
            score, reasons, warnings, meta = score_and_explain(
                s, case["age"], case["sex"], case["condition"], case["location"], case["keywords"]
            )
            relevant = is_clinically_relevant(score, warnings, meta, case["expected_terms"])
            ranked.append((score, relevant, meta))

        ranked.sort(key=lambda x: x[0], reverse=True)
        top5 = ranked[:5]

        t1 = bool(top5 and top5[0][1])
        t5 = any(item[1] for item in top5)

        top1_hits += int(t1)
        top5_hits += int(t5)

        top1_nct = top5[0][2]["nct_id"] if top5 else "NONE"
        top1_score = top5[0][0] if top5 else 0

        print(
            f"[{case['id']}] {case['condition']:<26} | "
            f"Top-1: {'PASS' if t1 else 'MISS'} ({top1_nct}, {top1_score}/100) | "
            f"Top-5: {'PASS' if t5 else 'MISS'}"
        )

        rows.append({
            "Case ID": case["id"],
            "Specialty": case["specialty"],
            "Condition": case["condition"],
            "Top-1 Hit": t1,
            "Top-5 Hit": t5,
            "Top-1 NCT": top1_nct,
            "Top-1 Score": top1_score,
            "Trials Evaluated": len(studies),
        })
        time.sleep(0.35)

    n = len(SYNTHETIC_CASES)
    print("\n" + "=" * 68)
    print(f"BENCHMARK SUMMARY ({n} Synthetic Cases)")
    print(f"Top-1 Accuracy : {top1_hits}/{n} ({100 * top1_hits / n:.1f}%)")
    print(f"Top-5 Accuracy : {top5_hits}/{n} ({100 * top5_hits / n:.1f}%)")
    print("=" * 68)

    out_path = Path("eval") / "benchmark_results.csv"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nSaved detailed results to {out_path.resolve()}")


if __name__ == "__main__":
    run_benchmark()

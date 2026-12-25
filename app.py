import re
from typing import Dict, List, Tuple
import requests
import pandas as pd
import streamlit as st

API_URL = "https://clinicaltrials.gov/api/v2/studies"


def parse_age_years(age_str: str) -> float | None:
    """Convert ClinicalTrials.gov age strings like '18 Years' or '6 Months' to years."""
    if not age_str:
        return None
    m = re.search(r"(\d+(?:\.\d+)?)\s*(Year|Month|Week|Day)", age_str, re.I)
    if not m:
        return None
    val = float(m.group(1))
    unit = m.group(2).lower()
    if unit.startswith("month"):
        return val / 12.0
    if unit.startswith("week"):
        return val / 52.0
    if unit.startswith("day"):
        return val / 365.0
    return val


@st.cache_data(ttl=900, show_spinner=False)
def search_trials(condition: str, location: str = "", page_size: int = 25) -> List[Dict]:
    """Query live ClinicalTrials.gov API v2 for RECRUITING studies."""
    params = {
        "query.cond": condition,
        "filter.overallStatus": "RECRUITING",
        "pageSize": page_size,
    }
    if location.strip():
        params["query.locn"] = location.strip()

    resp = requests.get(API_URL, params=params, timeout=20)
    resp.raise_for_status()
    return resp.json().get("studies", [])


def score_and_explain(
    study: Dict,
    patient_age: int,
    patient_sex: str,
    condition_query: str,
    location_query: str,
    keywords: List[str],
) -> Tuple[int, List[str], List[str], Dict]:
    """Score a trial (0-100) and generate plain-English eligibility explanations."""
    proto = study.get("protocolSection", {})
    ident = proto.get("identificationModule", {})
    elig = proto.get("eligibilityModule", {})
    cond_mod = proto.get("conditionsModule", {})
    design = proto.get("designModule", {})
    contacts = proto.get("contactsLocationsModule", {})
    sponsor = proto.get("sponsorCollaboratorsModule", {})

    nct_id = ident.get("nctId", "N/A")
    title = ident.get("briefTitle", "Untitled Study")
    phases = ", ".join(design.get("phases", [])) or "Not Applicable"
    conditions = ", ".join(cond_mod.get("conditions", []))
    criteria_text = elig.get("eligibilityCriteria", "") or ""
    trial_sex = (elig.get("sex") or "ALL").upper()
    min_age = parse_age_years(elig.get("minimumAge", ""))
    max_age = parse_age_years(elig.get("maximumAge", ""))
    lead_sponsor = sponsor.get("leadSponsor", {}).get("name", "Unknown")

    locations = contacts.get("locations", [])
    loc_strings = [
        ", ".join(filter(None, [l.get("city"), l.get("state"), l.get("country")]))
        for l in locations[:5]
    ]

    score = 0
    reasons: List[str] = []
    warnings: List[str] = []

    # 1. Age eligibility (30 pts)
    age_ok = True
    if min_age is not None and patient_age < min_age:
        age_ok = False
        warnings.append(f"Minimum age is {elig.get('minimumAge')} (patient is {patient_age}).")
    if max_age is not None and patient_age > max_age:
        age_ok = False
        warnings.append(f"Maximum age is {elig.get('maximumAge')} (patient is {patient_age}).")
    if age_ok:
        score += 30
        age_range = f"{elig.get('minimumAge', 'Any')} – {elig.get('maximumAge', 'Any')}"
        reasons.append(f"Age fits the trial window ({age_range}).")

    # 2. Sex eligibility (20 pts)
    if trial_sex == "ALL" or trial_sex == patient_sex.upper():
        score += 20
        reasons.append(f"Accepts {trial_sex.title()} participants.")
    else:
        warnings.append(f"Restricted to {trial_sex.title()} participants (patient is {patient_sex}).")

    # 3. Condition text match (25 pts)
    cond_l = conditions.lower()
    title_l = title.lower()
    q_terms = [t.strip().lower() for t in condition_query.split() if len(t.strip()) > 2]
    matched_cond = [t for t in q_terms if t in cond_l or t in title_l]
    if q_terms:
        cond_pts = round(25 * (len(matched_cond) / len(q_terms)))
        score += cond_pts
        if matched_cond:
            reasons.append(f"Matches condition terms: {', '.join(matched_cond)}.")
        else:
            warnings.append("Exact condition keyword not found in title/conditions.")
    else:
        score += 15

    # 4. Clinical keyword match against eligibility criteria (15 pts)
    crit_l = criteria_text.lower()
    if keywords:
        hits = [k for k in keywords if k.lower() in crit_l or k.lower() in title_l]
        kw_pts = round(15 * (len(hits) / len(keywords)))
        score += kw_pts
        if hits:
            reasons.append(f"Eligibility criteria mention: {', '.join(hits)}.")
        else:
            warnings.append("None of your extra clinical keywords appeared in the criteria text.")
    else:
        score += 15

    # 5. Location match (10 pts)
    if location_query.strip():
        loc_q = location_query.strip().lower()
        if any(loc_q in s.lower() for s in loc_strings):
            score += 10
            reasons.append(f"Has a recruiting site matching '{location_query}'.")
        else:
            warnings.append(f"No site in the first 5 listed locations matched '{location_query}'.")
    else:
        score += 10

    meta = {
        "nct_id": nct_id,
        "title": title,
        "phases": phases,
        "sponsor": lead_sponsor,
        "conditions": conditions,
        "locations": loc_strings,
        "criteria": criteria_text,
        "url": f"https://clinicaltrials.gov/study/{nct_id}",
    }
    return score, reasons, warnings, meta


# ---------------- UI ----------------
st.set_page_config(page_title="Clinical Trial Matching AI Agent", page_icon="🩺", layout="wide")
st.title("🩺 Clinical Trial Matching AI Agent")
st.caption(
    "Searches the live **ClinicalTrials.gov API v2** for recruiting trials, ranks the top 5 by eligibility, "
    "and explains each match in plain English. *Synthetic profiles only — not medical advice.*"
)

with st.sidebar:
    st.header("Synthetic Patient Profile")
    condition = st.text_input("Primary Condition", value="Type 2 Diabetes")
    age = st.number_input("Age (years)", min_value=0, max_value=120, value=54)
    sex = st.selectbox("Sex", ["Female", "Male"])
    location = st.text_input("Preferred Location (optional)", value="United States")
    extra_keywords = st.text_input(
        "Clinical Keywords (comma-separated)",
        value="metformin, HbA1c",
        help="Optional biomarkers, prior treatments, or comorbidities to score against eligibility criteria.",
    )
    run_btn = st.button("Match Recruiting Trials", type="primary", use_container_width=True)

if run_btn:
    if not condition.strip():
        st.error("Please enter a primary condition.")
        st.stop()

    keywords = [k.strip() for k in extra_keywords.split(",") if k.strip()]

    with st.spinner("Querying live ClinicalTrials.gov API v2..."):
        try:
            studies = search_trials(condition, location, page_size=25)
        except Exception as exc:
            st.error(f"Could not reach ClinicalTrials.gov API: {exc}")
            st.stop()

    if not studies:
        st.warning("No recruiting trials found. Try broadening the condition or clearing the location filter.")
        st.stop()

    ranked = []
    for s in studies:
        score, reasons, warnings, meta = score_and_explain(s, age, sex, condition, location, keywords)
        ranked.append((score, reasons, warnings, meta))

    ranked.sort(key=lambda x: x[0], reverse=True)
    top5 = ranked[:5]

    st.success(f"Evaluated {len(studies)} recruiting trials. Showing the top 5 matches.")

    summary_rows = [
        {
            "Rank": i + 1,
            "Score": f"{score}/100",
            "NCT ID": meta["nct_id"],
            "Phase": meta["phases"],
            "Trial Title": meta["title"],
        }
        for i, (score, _, _, meta) in enumerate(top5)
    ]
    st.dataframe(pd.DataFrame(summary_rows), hide_index=True, use_container_width=True)

    st.subheader("Plain-English Match Explanations")
    for i, (score, reasons, warnings, meta) in enumerate(top5, start=1):
        with st.expander(f"#{i} — {meta['title']} ({meta['nct_id']}) | Match Score: {score}/100", expanded=(i == 1)):
            col1, col2 = st.columns([2, 1])
            with col1:
                st.markdown("**Why this matched:**")
                for r in reasons:
                    st.markdown(f"- ✅ {r}")
                if warnings:
                    st.markdown("**Items to double-check:**")
                    for w in warnings:
                        st.markdown(f"- ⚠️ {w}")
            with col2:
                st.markdown(f"**Sponsor:** {meta['sponsor']}")
                st.markdown(f"**Phase:** {meta['phases']}")
                if meta["locations"]:
                    st.markdown("**Sample Sites:** " + " | ".join(meta["locations"][:3]))
                st.markdown(f"[View on ClinicalTrials.gov ↗]({meta['url']})")
            with st.expander("Raw Eligibility Criteria"):
                st.text(meta["criteria"] or "Not provided.")
else:
    st.info("Enter a synthetic patient profile in the sidebar and click **Match Recruiting Trials** to run.")


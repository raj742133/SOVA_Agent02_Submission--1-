import pandas as pd
import logging
import os
from datetime import datetime
from typing import Optional
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

R1_REQUEST_DATE_FIELD = os.getenv("R1_REQUEST_DATE_FIELD", "SO Submission Date")
R1_GAP_DAYS = int(os.getenv("R1_GAP_DAYS", "30"))
R5_MIN_WORD_COUNT = int(os.getenv("R5_MIN_WORD_COUNT", "50"))

REQUIRED_JD_KEYWORDS = ["skill", "experience", "role", "technology", "responsible"]


def _base_row(so_row: pd.Series, run_date: str) -> dict:
    return {
        "SO ID": so_row.get("SO ID", "N/A"),
        "Project Code": str(so_row.get("Project ID", "N/A")),
        "Customer Name": so_row.get("Customer Name", "N/A"),
        "Service Order Status": so_row.get("Status", "N/A"),
        "PSID of Hiring Manager": str(so_row.get("PSID of Hiring Manager", "N/A")),
        "Expected Billing Start Date": str(so_row.get("Start Date", "N/A"))[:10],
        "SO Creation Date": str(so_row.get("SO Creation Date", "N/A"))[:10],
        "SO Submission Date": str(so_row.get("SO Submission Date", "N/A"))[:10],
        "Hiring GeoLocation": so_row.get("Hiring Geo/Location", "N/A"),
        "Onsite/Offshore": so_row.get("Requirement Location", "N/A"),
        "Work Location Country": so_row.get("Country", "N/A"),
        "Work Location City": so_row.get("City Name", "N/A"),
        "SO ClusterGroup": so_row.get("SL/IND_CLUSTER", "N/A"),
        "Manager ClusterGroup": "N/A",
        "Budgeted CTC Currency": "N/A",
        "Recommended Currency": "N/A",
        "Job Title": so_row.get("Project Role", "N/A"),
        "Primary Skill Set": so_row.get("Primary Skill Description", "N/A"),
        "Description Quality Flag": "N/A",
        "Recommended Action": "N/A",
        "Validity Indicator": "INVALID",
        "Run Date": run_date,
    }


# ─── R1: Billing Start Date ────────────────────────────────────────────────

def run_r1(so_df: pd.DataFrame, run_date: str) -> list[dict]:
    exceptions = []
    for _, row in so_df.iterrows():
        billing = row.get("Start Date")
        request = row.get(R1_REQUEST_DATE_FIELD)

        if pd.isnull(billing) or pd.isnull(request):
            continue  # excluded per input validation rules

        gap = (billing - request).days

        flagged = False
        reason = ""
        if billing < request:
            flagged = True
            reason = f"Expected Billing Start Date ({billing.date()}) precedes request date ({request.date()})"
        elif gap < R1_GAP_DAYS:
            flagged = True
            reason = f"Gap of {gap} days is less than required {R1_GAP_DAYS} days (too tight)"

        if flagged:
            exc = _base_row(row, run_date)
            exc.update({
                "Rule ID": "R1",
                "Rule Name": "Billing Start Date",
                "Exception Reason": reason,
                "Severity": "High",
                "Recommended Action": "Review and update Expected Billing Start Date to allow at least 30 days lead time from SO request date.",
            })
            exceptions.append(exc)

    logger.info(f"R1: {len(exceptions)} exceptions")
    return exceptions


# ─── R2: Geo / Location Consistency ────────────────────────────────────────

def run_r2(so_df: pd.DataFrame, geo_policy: Optional[pd.DataFrame], run_date: str) -> tuple:
    if geo_policy is None:
        logger.warning("R2 skipped: geo_policy.csv not available")
        return [], True  # skipped=True

    # Build lookup: (HiringGeo, RequirementLocation) -> set of AllowedCountry
    policy_map = {}
    for _, row in geo_policy.iterrows():
        key = (str(row["HiringGeo"]).strip().upper(), str(row["RequirementLocation"]).strip().capitalize())
        policy_map.setdefault(key, set()).add(str(row["AllowedCountry"]).strip())

    exceptions = []
    for _, row in so_df.iterrows():
        geo = str(row.get("Hiring Geo/Location", "")).strip().upper()
        loc_type = str(row.get("Requirement Location", "")).strip().capitalize()
        country = str(row.get("Country", "")).strip()

        key = (geo, loc_type)
        if key not in policy_map:
            # No policy defined for this combination — skip this SO for R2
            continue

        allowed = policy_map[key]
        if country not in allowed:
            exc = _base_row(row, run_date)
            exc.update({
                "Rule ID": "R2",
                "Rule Name": "Geo / Location Consistency",
                "Exception Reason": (
                    f"Hiring Geo '{geo}' with '{loc_type}' type expects country in "
                    f"{allowed} but found '{country}'"
                ),
                "Severity": "Medium",
                "Recommended Action": "Verify and correct Work Location Country, Hiring GeoLocation, or Onsite/Offshore field.",
            })
            exceptions.append(exc)

    logger.info(f"R2: {len(exceptions)} exceptions")
    return exceptions, False


# ─── R3: Cluster Group Match ────────────────────────────────────────────────

def run_r3(so_df: pd.DataFrame, cluster_map: Optional[pd.DataFrame], run_date: str) -> tuple:
    if cluster_map is None:
        logger.warning("R3 skipped: cluster_map.csv not available")
        return [], True

    # Build PSID -> ManagerClusterGroup dict
    psid_cluster = {}
    for _, row in cluster_map.iterrows():
        psid_cluster[str(int(row["PSID"])).strip()] = str(row["ManagerClusterGroup"]).strip()

    exceptions = []
    for _, row in so_df.iterrows():
        psid = str(int(row["PSID of Hiring Manager"])) if pd.notna(row.get("PSID of Hiring Manager")) else None
        so_cluster = str(row.get("SL/IND_CLUSTER", "")).strip()

        if psid is None or psid not in psid_cluster:
            # Per SRS R3 rule: log config warning, skip — not a rule violation
            logger.warning(f"R3: PSID {psid} not in cluster map — skipping SO {row.get('SO ID')}")
            continue

        mgr_cluster = psid_cluster[psid]

        if so_cluster != mgr_cluster:
            exc = _base_row(row, run_date)
            exc["Manager ClusterGroup"] = mgr_cluster
            exc.update({
                "Rule ID": "R3",
                "Rule Name": "Cluster Group Match",
                "Exception Reason": (
                    f"SO ClusterGroup '{so_cluster}' does not match "
                    f"Hiring Manager's ClusterGroup '{mgr_cluster}' (PSID: {psid})"
                ),
                "Severity": "Medium",
                "Recommended Action": "Verify SO ClusterGroup assignment with the Hiring Manager and update if required.",
            })
            exceptions.append(exc)

    logger.info(f"R3: {len(exceptions)} exceptions")
    return exceptions, False


# ─── R4: Currency Mapping ────────────────────────────────────────────────────

def run_r4(so_df: pd.DataFrame, currency_map: Optional[pd.DataFrame], run_date: str) -> tuple:
    if currency_map is None:
        logger.warning("R4 skipped: currency_map.csv not available")
        return [], True

    # NOTE: SO data does not have a "Budgetted CTC Range Currency" column.
    # R4 is flagged for all SOs where Country is known but currency field is absent.
    # This will be fully operational once Samuel confirms the field name during KT.

    country_currency = {}
    for _, row in currency_map.iterrows():
        country_currency[str(row["Country"]).strip()] = str(row["ApprovedCurrency"]).strip()

    exceptions = []
    for _, row in so_df.iterrows():
        country = str(row.get("Country", "")).strip()
        # Actual currency field not present in current SO extract — mark as data gap
        actual_currency = str(row.get("Budgetted CTC Range Currency", "N/A")).strip()

        if actual_currency == "N/A" or actual_currency == "nan":
            # Cannot validate — field missing from SO extract
            # Per SRS: agent advises, does not overwrite
            recommended = country_currency.get(country, "N/A")
            if recommended != "N/A":
                exc = _base_row(row, run_date)
                exc["Budgeted CTC Currency"] = "NOT IN SO EXTRACT"
                exc["Recommended Currency"] = recommended
                exc.update({
                    "Rule ID": "R4",
                    "Rule Name": "Currency Mapping",
                    "Exception Reason": (
                        f"Budgeted CTC Currency field not present in SO extract. "
                        f"Based on Work Location Country '{country}', expected currency is '{recommended}'. "
                        f"Confirm field name with RM contact during KT."
                    ),
                    "Severity": "Medium",
                    "Recommended Action": f"Verify CTC currency field in SO system. Expected currency for {country}: {recommended}.",
                })
                exceptions.append(exc)
        else:
            recommended = country_currency.get(country, "N/A")
            if recommended != "N/A" and actual_currency != recommended:
                exc = _base_row(row, run_date)
                exc["Budgeted CTC Currency"] = actual_currency
                exc["Recommended Currency"] = recommended
                exc.update({
                    "Rule ID": "R4",
                    "Rule Name": "Currency Mapping",
                    "Exception Reason": (
                        f"Budgeted CTC Currency '{actual_currency}' does not match "
                        f"approved currency '{recommended}' for Work Location Country '{country}'"
                    ),
                    "Severity": "Medium",
                    "Recommended Action": f"Update Budgeted CTC Currency to '{recommended}' for country '{country}'.",
                })
                exceptions.append(exc)

    logger.info(f"R4: {len(exceptions)} exceptions (note: field may be missing from SO extract)")
    return exceptions, False


# ─── R5: JD Quality ─────────────────────────────────────────────────────────

def _assess_jd(description: str, job_title: str, skills: str, keywords: str) -> tuple[bool, str, str]:
    """Returns (is_poor, quality_flag, reason)"""
    desc = str(description).strip() if description and str(description) != "N/A" else ""
    title = str(job_title).strip() if job_title and str(job_title) != "N/A" else ""
    sk = str(skills).strip() if skills and str(skills) != "N/A" else ""
    kw = str(keywords).strip() if keywords and str(keywords) != "N/A" else ""

    reasons = []

    # Check description
    if not desc or desc == "N/A":
        reasons.append("Description field is missing")
        # Fall back to title + skills + keywords
        combined = f"{title} {sk} {kw}"
    else:
        combined = desc

    word_count = len(combined.split())

    if word_count < R5_MIN_WORD_COUNT:
        reasons.append(f"Combined JD content is too short ({word_count} words; minimum {R5_MIN_WORD_COUNT})")

    # Check presence of key role/skill/experience indicators
    combined_lower = combined.lower()
    missing_kw = []
    if not sk or sk == "N/A":
        missing_kw.append("Primary Skill Set missing")
    if not title or title == "N/A":
        missing_kw.append("Job Title missing")
    if not kw or kw == "N/A":
        missing_kw.append("Keywords missing")

    if missing_kw:
        reasons.extend(missing_kw)

    if reasons:
        flag = "POOR"
        if not desc or desc == "N/A":
            flag = "MISSING_DESCRIPTION"
        elif word_count < 10:
            flag = "TOO_SHORT"
        return True, flag, "; ".join(reasons)

    return False, "ACCEPTABLE", ""


def run_r5(so_df: pd.DataFrame, run_date: str) -> list[dict]:
    exceptions = []
    for _, row in so_df.iterrows():
        is_poor, flag, reason = _assess_jd(
            description=row.get("Description"),
            job_title=row.get("Project Role"),
            skills=row.get("Primary Skill Description"),
            keywords=row.get("Keywords"),
        )
        if is_poor:
            exc = _base_row(row, run_date)
            exc["Description Quality Flag"] = flag
            exc.update({
                "Rule ID": "R5",
                "Rule Name": "JD Quality",
                "Exception Reason": reason,
                "Severity": "Low",
                "Recommended Action": "Enrich the SO Description with role responsibilities, required skills, experience range, and technology stack. Minimum 50 words expected.",
            })
            exceptions.append(exc)

    logger.info(f"R5: {len(exceptions)} exceptions")
    return exceptions

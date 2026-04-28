import pandas as pd
import logging
from typing import Tuple, List

logger = logging.getLogger(__name__)

DATE_COLS_SO = ["SO Creation Date", "SO Submission Date", "Start Date"]
REQUIRED_SO_COLS = [
    "SO ID", "Status", "SO Creation Date", "SO Submission Date",
    "Start Date", "Hiring Geo/Location", "Requirement Location",
    "Country", "City Name", "SL/IND_CLUSTER", "PSID of Hiring Manager",
    "Customer Name", "Project ID", "Description", "Project Role",
    "Primary Skill Description", "Keywords", "Technology"
]


def clean_so(df: pd.DataFrame) -> Tuple[pd.DataFrame, list, list]:
    """
    Clean and validate SO dataframe.
    Returns: (cleaned_df, rejected_so_ids, warnings)
    """
    warnings = []
    rejected = []

    # Check required columns
    missing_cols = [c for c in REQUIRED_SO_COLS if c not in df.columns]
    if missing_cols:
        raise ValueError(f"Missing mandatory SO columns: {missing_cols}")

    # Strip whitespace from string columns
    str_cols = df.select_dtypes(include="object").columns
    df[str_cols] = df[str_cols].apply(lambda col: col.str.strip() if col.dtype == "object" else col)

    # Reject rows with null SO ID
    null_so = df[df["SO ID"].isnull()]
    if not null_so.empty:
        rejected.extend(null_so.index.tolist())
        warnings.append(f"{len(null_so)} rows rejected: null SO ID")
        df = df[df["SO ID"].notna()].copy()

    # Normalize SO ID to string
    df["SO ID"] = df["SO ID"].astype(str).str.strip()

    # Parse date fields — rows with unparseable dates excluded from R1
    for col in DATE_COLS_SO:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], errors="coerce", dayfirst=False)
            bad = df[df[col].isnull() & df["SO ID"].notna()]
            if not bad.empty:
                warnings.append(f"{len(bad)} rows have unparseable '{col}' — excluded from R1")

    # Normalize text fields
    df["Status"] = df["Status"].str.strip()
    df["Requirement Location"] = df["Requirement Location"].str.strip().str.capitalize()
    df["Country"] = df["Country"].str.strip()
    df["Hiring Geo/Location"] = df["Hiring Geo/Location"].str.strip().str.upper()
    df["SL/IND_CLUSTER"] = df["SL/IND_CLUSTER"].str.strip()

    # Only process Active / OnHold-TA records
    active_statuses = ["Active", "OnHold-TA"]
    inactive = df[~df["Status"].isin(active_statuses)]
    if not inactive.empty:
        warnings.append(f"{len(inactive)} rows skipped: status not in {active_statuses}")
        df = df[df["Status"].isin(active_statuses)].copy()

    # Fill N/A for key nullable fields
    for col in ["Description", "Keywords", "Primary Skill Description", "Project Role"]:
        if col in df.columns:
            df[col] = df[col].fillna("N/A")

    logger.info(f"SO cleaning done: {len(df)} valid rows, {len(rejected)} rejected")
    return df, rejected, warnings


def clean_ris(df: pd.DataFrame) -> Tuple[pd.DataFrame, list]:
    """
    Clean RIS dataframe. Returns (cleaned_df, warnings)
    """
    warnings = []

    # Strip whitespace
    str_cols = df.select_dtypes(include="object").columns
    df[str_cols] = df[str_cols].apply(lambda col: col.str.strip() if col.dtype == "object" else col)

    # Normalize PSID columns
    if "Project Mgr PSID" in df.columns:
        df["Project Mgr PSID"] = pd.to_numeric(df["Project Mgr PSID"], errors="coerce")
        null_psid = df["Project Mgr PSID"].isnull().sum()
        if null_psid:
            warnings.append(f"RIS: {null_psid} rows with null Project Mgr PSID")

    if "SL/IND_CLUSTER" in df.columns:
        df["SL/IND_CLUSTER"] = df["SL/IND_CLUSTER"].str.strip()

    logger.info(f"RIS cleaning done: {len(df)} rows")
    return df, warnings

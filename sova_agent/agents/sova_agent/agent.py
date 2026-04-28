import pandas as pd
import logging
import os
from datetime import datetime
from dotenv import load_dotenv

from typing import Optional
from .cleaner import clean_so, clean_ris
from .rules import run_r1, run_r2, run_r3, run_r4, run_r5
from .reporter import generate_report

load_dotenv()
logger = logging.getLogger(__name__)

CLUSTER_MAP_PATH = os.getenv("CLUSTER_MAP_PATH", "config/cluster_map.csv")
CURRENCY_MAP_PATH = os.getenv("CURRENCY_MAP_PATH", "config/currency_map.csv")
GEO_POLICY_PATH = os.getenv("GEO_POLICY_PATH", "config/geo_policy.csv")


def _load_ref(path: str, name: str) -> Optional[pd.DataFrame]:
    if not os.path.exists(path):
        logger.warning(f"{name} not found at '{path}' — dependent rule will be skipped")
        return None
    try:
        df = pd.read_csv(path)
        logger.info(f"{name} loaded: {len(df)} rows")
        return df
    except Exception as e:
        logger.warning(f"Failed to load {name}: {e} — dependent rule will be skipped")
        return None


def run_agent(so_bytes: bytes, ris_bytes: bytes, so_filename: str, ris_filename: str, output_dir: str = "/tmp") -> dict:
    run_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    logs = []
    skipped_rules = []
    all_exceptions = []

    def log(msg, level="INFO"):
        logger.info(msg)
        logs.append({"level": level, "message": msg})

    # ── Load inputs ──────────────────────────────────────────────────────────
    try:
        so_raw = pd.read_excel(so_bytes, dtype=str)
        log(f"SO file loaded: {len(so_raw)} rows")
    except Exception as e:
        raise ValueError(f"Failed to read SO file: {e}")

    try:
        ris_raw = pd.read_excel(ris_bytes, dtype=str)
        log(f"RIS file loaded: {len(ris_raw)} rows")
    except Exception as e:
        raise ValueError(f"Failed to read RIS file: {e}")

    # ── Clean ────────────────────────────────────────────────────────────────
    so_df, rejected, so_warnings = clean_so(so_raw)
    for w in so_warnings:
        log(w, "WARNING")

    ris_df, ris_warnings = clean_ris(ris_raw)
    for w in ris_warnings:
        log(w, "WARNING")

    total_sos = len(so_df)
    log(f"After cleaning: {total_sos} valid SO rows, {len(rejected)} rejected")

    # ── Load reference files ─────────────────────────────────────────────────
    geo_policy = _load_ref(GEO_POLICY_PATH, "Geo Policy Map")
    cluster_map = _load_ref(CLUSTER_MAP_PATH, "Cluster Map")
    currency_map = _load_ref(CURRENCY_MAP_PATH, "Currency Map")

    # ── Run Rules ────────────────────────────────────────────────────────────
    r1 = run_r1(so_df, run_date)
    all_exceptions.extend(r1)
    log(f"R1 (Billing Start Date): {len(r1)} exceptions")

    r2, r2_skipped = run_r2(so_df, geo_policy, run_date)
    all_exceptions.extend(r2)
    if r2_skipped:
        skipped_rules.append("R2")
        log("R2 skipped: geo_policy.csv missing", "WARNING")
    else:
        log(f"R2 (Geo/Location): {len(r2)} exceptions")

    r3, r3_skipped = run_r3(so_df, cluster_map, run_date)
    all_exceptions.extend(r3)
    if r3_skipped:
        skipped_rules.append("R3")
        log("R3 skipped: cluster_map.csv missing", "WARNING")
    else:
        log(f"R3 (Cluster Group): {len(r3)} exceptions")

    r4, r4_skipped = run_r4(so_df, currency_map, run_date)
    all_exceptions.extend(r4)
    if r4_skipped:
        skipped_rules.append("R4")
        log("R4 skipped: currency_map.csv missing", "WARNING")
    else:
        log(f"R4 (Currency): {len(r4)} exceptions")

    r5 = run_r5(so_df, run_date)
    all_exceptions.extend(r5)
    log(f"R5 (JD Quality): {len(r5)} exceptions")

    # ── Generate Report ──────────────────────────────────────────────────────
    output_path = generate_report(all_exceptions, run_date, output_dir)
    log(f"Report generated: {output_path}")

    return {
        "run_date": run_date,
        "so_file": so_filename,
        "ris_file": ris_filename,
        "total_sos": total_sos,
        "rejected_rows": len(rejected),
        "total_exceptions": len(all_exceptions),
        "r1_count": len(r1),
        "r2_count": len(r2),
        "r3_count": len(r3),
        "r4_count": len(r4),
        "r5_count": len(r5),
        "skipped_rules": skipped_rules,
        "output_path": output_path,
        "logs": logs,
        "exceptions": all_exceptions,
    }

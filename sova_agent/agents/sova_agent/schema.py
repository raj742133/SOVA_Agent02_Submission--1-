from pydantic import BaseModel
from typing import Optional, List


class RunSummary(BaseModel):
    run_date: str
    so_file: str
    ris_file: str
    total_sos: int
    rejected_rows: int
    total_exceptions: int
    r1_count: int
    r2_count: int
    r3_count: int
    r4_count: int
    r5_count: int
    skipped_rules: List[str]
    output_path: str


class LogEntry(BaseModel):
    level: str
    message: str


class ValidationResponse(BaseModel):
    summary: RunSummary
    logs: List[LogEntry]
    exceptions: List[dict]


class HealthResponse(BaseModel):
    status: str
    version: str = "1.0"
    agent: str = "SOVA"

import pandas as pd
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter
from datetime import datetime
import os

SEVERITY_COLORS = {
    "High": "FFCCCC",
    "Medium": "FFF2CC",
    "Low": "E2EFDA",
}

OUTPUT_COLUMNS = [
    "SO ID", "Project Code", "Customer Name", "Service Order Status",
    "Rule ID", "Rule Name", "Exception Reason", "Severity",
    "PSID of Hiring Manager",
    "Expected Billing Start Date", "SO Creation Date", "SO Submission Date",
    "Hiring GeoLocation", "Onsite/Offshore", "Work Location Country", "Work Location City",
    "SO ClusterGroup", "Manager ClusterGroup",
    "Budgeted CTC Currency", "Recommended Currency",
    "Job Title", "Primary Skill Set", "Description Quality Flag",
    "Recommended Action", "Validity Indicator", "Run Date",
]


def generate_report(exceptions: list[dict], run_date: str, output_dir: str = "/tmp") -> str:
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"SOVA_ValidityReport_{timestamp}.xlsx"
    filepath = os.path.join(output_dir, filename)

    if not exceptions:
        df = pd.DataFrame(columns=OUTPUT_COLUMNS)
    else:
        df = pd.DataFrame(exceptions)
        for col in OUTPUT_COLUMNS:
            if col not in df.columns:
                df[col] = "N/A"
        df = df[OUTPUT_COLUMNS]

    # Fill blanks with N/A per SRS
    df = df.fillna("N/A")
    df = df.replace("", "N/A")
    df = df.replace("nan", "N/A")
    df = df.replace("NaT", "N/A")

    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "SOVA_Exceptions"

    # Header style
    header_font = Font(name="Arial", bold=True, color="FFFFFF", size=10)
    header_fill = PatternFill("solid", start_color="4472C4")
    header_align = Alignment(horizontal="center", vertical="center", wrap_text=True)
    thin = Side(border_style="thin", color="AAAAAA")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)

    # Write headers
    for col_idx, col_name in enumerate(OUTPUT_COLUMNS, start=1):
        cell = ws.cell(row=1, column=col_idx, value=col_name)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = header_align
        cell.border = border

    # Write data rows
    for row_idx, row in df.iterrows():
        severity = str(row.get("Severity", ""))
        row_fill_color = SEVERITY_COLORS.get(severity, "FFFFFF")
        row_fill = PatternFill("solid", start_color=row_fill_color)

        for col_idx, col_name in enumerate(OUTPUT_COLUMNS, start=1):
            val = row[col_name]
            cell = ws.cell(row=row_idx + 2, column=col_idx, value=str(val))
            cell.font = Font(name="Arial", size=9)
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            cell.border = border
            cell.fill = row_fill

    # Auto column widths
    for col_idx, col_name in enumerate(OUTPUT_COLUMNS, start=1):
        col_letter = get_column_letter(col_idx)
        max_len = max(len(col_name), 15)
        ws.column_dimensions[col_letter].width = min(max_len + 2, 45)

    ws.row_dimensions[1].height = 35
    ws.freeze_panes = "A2"

    # Summary sheet
    ws2 = wb.create_sheet("Summary")
    summary_data = [
        ["SOVA Validity Report — Summary", ""],
        ["Run Date", run_date],
        ["Total Exceptions", len(df)],
        ["", ""],
        ["Rule", "Exception Count"],
    ]
    rule_counts = df["Rule ID"].value_counts().to_dict() if not df.empty else {}
    for r in ["R1", "R2", "R3", "R4", "R5"]:
        summary_data.append([r, rule_counts.get(r, 0)])

    for row in summary_data:
        ws2.append(row)

    ws2["A1"].font = Font(name="Arial", bold=True, size=12)

    wb.save(filepath)
    return filepath

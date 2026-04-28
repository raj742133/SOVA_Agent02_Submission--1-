# SOVA — SO Validity Agent
**ITC Infotech Hackathon 2026 | Agent 02 | Rule-Based**

Automatically validates Staffing Orders against 5 business rules (R1–R5), flags exceptions, and generates a structured Excel validity report.

---

## Project Structure

```
sova_agent/
├── agents/
│   └── sova_agent/
│       ├── __init__.py
│       ├── agent.py         # Orchestrator — runs all rules
│       ├── cleaner.py       # Data cleaning for SO and RIS
│       ├── rules.py         # R1–R5 rule engine
│       ├── reporter.py      # Excel report generator
│       ├── schema.py        # Pydantic models
│       └── database.py      # SQLAlchemy models + DB setup
├── config/
│   ├── cluster_map.csv      # PSID → ClusterGroup (R3) — update with real data
│   ├── currency_map.csv     # Country → ApprovedCurrency (R4)
│   └── geo_policy.csv       # HiringGeo + Onsite/Offshore → AllowedCountry (R2)
├── ui/
│   └── app.py               # Streamlit frontend
├── api.py                   # FastAPI backend
├── server.py                # Uvicorn entrypoint
├── schema.sql               # PostgreSQL DDL
├── requirements.txt
├── .env                     # Configuration (copy and edit)
└── README.md
```

---

## Setup

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure environment
Copy `.env` and update values:
```bash
cp .env .env.local
```

Key settings in `.env`:
```
DATABASE_URL=postgresql://postgres:password@localhost:5432/sova_db
R1_REQUEST_DATE_FIELD=SO Submission Date    # Confirm with Samuel Anandkumar
R1_GAP_DAYS=30
R5_MIN_WORD_COUNT=50
```

### 3. Initialize PostgreSQL
```bash
# Create database
psql -U postgres -c "CREATE DATABASE sova_db;"

# Run schema
psql -U postgres -d sova_db -f schema.sql
```

### 4. Update reference config files
Replace sample data in `config/` with real mappings from Samuel Anandkumar:

| File | Used By | What to add |
|---|---|---|
| `config/cluster_map.csv` | R3 | Real PSID → ClusterGroup mapping |
| `config/currency_map.csv` | R4 | Country → ApprovedCurrency |
| `config/geo_policy.csv` | R2 | Valid HiringGeo + Onsite/Offshore → Country combos |

---

## Running the Agent

### Start FastAPI backend (port 8000)
```bash
cd sova_agent
python server.py
```

### Start Streamlit frontend (port 8501)
```bash
cd sova_agent
streamlit run ui/app.py
```

Then open: **http://localhost:8501**

---

## Rules Summary

| Rule | Name | Severity | Ref File Needed |
|---|---|---|---|
| R1 | Billing Start Date | High | None |
| R2 | Geo / Location Consistency | Medium | geo_policy.csv |
| R3 | Cluster Group Match | Medium | cluster_map.csv |
| R4 | Currency Mapping | Medium | currency_map.csv |
| R5 | JD Quality | Low | None |

**Graceful degradation:** If a reference file is missing, the dependent rule is skipped with a logged warning — no crash.

---

## Output

Report saved as: `SOVA_ValidityReport_YYYYMMDD_HHMMSS.xlsx`
- Sheet `SOVA_Exceptions` — one row per exception per rule
- Sheet `Summary` — exception counts by rule
- Color coded: 🔴 High (red), 🟡 Medium (yellow), 🟢 Low (green)

---

## Known Limitations (per SRS §7.3)

- **R4**: `Budgetted CTC Range Currency` column not present in current SO extract — confirm field name with Samuel Anandkumar during KT
- **R1**: Authoritative request date field configurable via `R1_REQUEST_DATE_FIELD` env var — confirm with Samuel
- **R2/R3**: Sample reference CSVs provided; replace with real data for accurate results
- Agent is **advisory only** — it flags and advises, never modifies SO records

---

## Submission

Zip as: `TeamName_Agent02_SOVA_Submission.zip`

Include: source code, README.md, all three config CSVs, and the validity report from the test dataset.

---

## RM Contact
For KT and field-level clarifications: **Samuel Anandkumar** via official hackathon channel.

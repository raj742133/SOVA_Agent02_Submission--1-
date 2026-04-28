import streamlit as st
import requests
import pandas as pd
import os
from io import BytesIO

API_BASE = os.getenv("SOVA_API_URL", "http://localhost:8000")

st.set_page_config(
    page_title="SOVA — SO Validity Agent",
    page_icon="✅",
    layout="wide",
)

# ── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.image("https://upload.wikimedia.org/wikipedia/commons/thumb/4/4e/ITC_Infotech_logo.svg/320px-ITC_Infotech_logo.svg.png", width=160)
    st.markdown("## SOVA")
    st.markdown("**SO Validity Agent**")
    st.markdown("ITC Infotech Hackathon 2026 · Agent 02")
    st.divider()
    st.markdown("**Rules Implemented**")
    st.markdown("🔴 R1 — Billing Start Date")
    st.markdown("🟡 R2 — Geo / Location Consistency")
    st.markdown("🟡 R3 — Cluster Group Match")
    st.markdown("🟡 R4 — Currency Mapping")
    st.markdown("🟢 R5 — JD Quality")
    st.divider()
    page = st.radio("Navigation", ["▶ Run Validation", "📋 History"])

SEVERITY_COLOR = {"High": "🔴", "Medium": "🟡", "Low": "🟢"}

# ── Run Validation Page ───────────────────────────────────────────────────────
if page == "▶ Run Validation":
    st.title("✅ SO Validity Agent (SOVA)")
    st.markdown("Upload the **SO Ageing** and **RIS** Excel files to validate Staffing Orders against R1–R5 business rules.")

    col1, col2 = st.columns(2)
    with col1:
        so_file = st.file_uploader("📂 SO Ageing File (.xlsx)", type=["xlsx"], key="so_upload")
    with col2:
        ris_file = st.file_uploader("📂 RIS File (.xlsx)", type=["xlsx"], key="ris_upload")

    if so_file and ris_file:
        st.success(f"Files ready — **{so_file.name}** & **{ris_file.name}**")

        if st.button("🚀 Run Validation", type="primary", use_container_width=True):
            with st.spinner("Running SOVA validation..."):
                try:
                    response = requests.post(
                        f"{API_BASE}/validate",
                        files={
                            "so_file": (so_file.name, so_file.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
                            "ris_file": (ris_file.name, ris_file.getvalue(), "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
                        },
                        timeout=120,
                    )
                    if response.status_code == 200:
                        data = response.json()
                        summary = data["summary"]
                        exceptions = data["exceptions"]
                        logs = data["logs"]

                        st.success("✅ Validation complete!")

                        # ── Summary KPIs ───────────────────────────────────
                        st.markdown("### 📊 Run Summary")
                        k1, k2, k3, k4, k5, k6 = st.columns(6)
                        k1.metric("Total SOs", summary["total_sos"])
                        k2.metric("Total Exceptions", summary["total_exceptions"])
                        k3.metric("🔴 R1 (High)", summary["r1_count"])
                        k4.metric("🟡 R2 (Med)", summary["r2_count"])
                        k5.metric("🟡 R3 (Med)", summary["r3_count"])
                        k6.metric("🟡 R4 (Med)", summary["r4_count"])

                        col_r5, col_skip, col_rej = st.columns(3)
                        col_r5.metric("🟢 R5 (Low)", summary["r5_count"])
                        col_skip.metric("Skipped Rules", ", ".join(summary["skipped_rules"]) or "None")
                        col_rej.metric("Rejected Rows", summary["rejected_rows"])

                        if summary["skipped_rules"]:
                            st.warning(
                                f"⚠️ Rules skipped due to missing reference files: **{', '.join(summary['skipped_rules'])}**. "
                                "Upload the config CSVs to the `config/` folder and rerun."
                            )

                        # ── Exceptions Table ───────────────────────────────
                        if exceptions:
                            st.markdown("### 🚨 Exceptions")

                            rule_filter = st.multiselect(
                                "Filter by Rule",
                                options=["R1", "R2", "R3", "R4", "R5"],
                                default=["R1", "R2", "R3", "R4", "R5"],
                            )
                            severity_filter = st.multiselect(
                                "Filter by Severity",
                                options=["High", "Medium", "Low"],
                                default=["High", "Medium", "Low"],
                            )

                            df = pd.DataFrame(exceptions)
                            filtered = df[
                                df["Rule ID"].isin(rule_filter) &
                                df["Severity"].isin(severity_filter)
                            ]

                            display_cols = [
                                "SO ID", "Customer Name", "Rule ID", "Rule Name",
                                "Severity", "Exception Reason", "Recommended Action",
                                "Expected Billing Start Date", "Work Location Country",
                                "SO ClusterGroup", "Description Quality Flag",
                            ]
                            display_cols = [c for c in display_cols if c in filtered.columns]

                            st.dataframe(
                                filtered[display_cols].reset_index(drop=True),
                                use_container_width=True,
                                height=400,
                            )
                            st.caption(f"Showing {len(filtered)} of {len(df)} exceptions")
                        else:
                            st.info("✅ No exceptions found — all SOs passed validation.")

                        # ── Download ───────────────────────────────────────
                        st.markdown("### 📥 Download Report")
                        report_filename = os.path.basename(summary["output_path"])
                        dl_url = f"{API_BASE}/download/{report_filename}"
                        try:
                            dl_response = requests.get(dl_url, timeout=30)
                            if dl_response.status_code == 200:
                                st.download_button(
                                    label="⬇️ Download SOVA_ValidityReport.xlsx",
                                    data=dl_response.content,
                                    file_name=report_filename,
                                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                    use_container_width=True,
                                    type="primary",
                                )
                        except Exception:
                            st.error("Could not fetch report file from backend.")

                        # ── Logs ───────────────────────────────────────────
                        with st.expander("🪵 Agent Logs", expanded=False):
                            for entry in logs:
                                icon = "⚠️" if entry["level"] == "WARNING" else "ℹ️"
                                st.text(f"{icon} {entry['message']}")

                    else:
                        st.error(f"Validation failed: {response.status_code} — {response.json().get('detail', 'Unknown error')}")

                except requests.exceptions.ConnectionError:
                    st.error("❌ Cannot connect to backend. Make sure the FastAPI server is running on port 8000.")
                except Exception as e:
                    st.error(f"Unexpected error: {e}")
    else:
        st.info("👆 Upload both files above to begin validation.")

# ── History Page ──────────────────────────────────────────────────────────────
elif page == "📋 History":
    st.title("📋 Validation Run History")

    try:
        resp = requests.get(f"{API_BASE}/history", timeout=10)
        if resp.status_code == 200:
            history = resp.json()
            if not history:
                st.info("No validation runs recorded yet.")
            else:
                for run in history:
                    with st.expander(f"Run #{run['id']} — {run['run_timestamp']} | {run['so_file_name']} | {run['total_exceptions']} exceptions"):
                        c1, c2, c3, c4, c5, c6 = st.columns(6)
                        c1.metric("Total SOs", run["total_sos"])
                        c2.metric("R1", run["r1_count"])
                        c3.metric("R2", run["r2_count"])
                        c4.metric("R3", run["r3_count"])
                        c5.metric("R4", run["r4_count"])
                        c6.metric("R5", run["r5_count"])
                        if run["skipped_rules"]:
                            st.warning(f"Skipped: {run['skipped_rules']}")
                        if run["output_file"] and run["output_file"] != "N/A":
                            dl_resp = requests.get(f"{API_BASE}/download/{run['output_file']}", timeout=15)
                            if dl_resp.status_code == 200:
                                st.download_button(
                                    f"⬇️ Download {run['output_file']}",
                                    data=dl_resp.content,
                                    file_name=run["output_file"],
                                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                                    key=f"dl_{run['id']}",
                                )
        else:
            st.warning("Could not load history from backend.")
    except requests.exceptions.ConnectionError:
        st.error("❌ Cannot connect to backend.")
    except Exception as e:
        st.error(f"Error: {e}")

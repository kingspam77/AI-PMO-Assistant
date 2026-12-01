import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_FILE = BASE_DIR / "database" / "pmo.db"


@st.cache_data(ttl=30)
def load_data():
    with sqlite3.connect(DATABASE_FILE) as connection:
        projects = connection.execute("""
            SELECT
                project_id,
                project_name,
                business_unit,
                project_manager,
                approved_budget,
                actual_spend,
                planned_progress,
                actual_progress,
                health_status,
                target_date
            FROM projects
            ORDER BY project_name
        """).fetchall()

        milestones = connection.execute("""
            SELECT
                m.milestone_name,
                p.project_name,
                m.forecast_date,
                m.status,
                m.completion
            FROM milestones m
            JOIN projects p ON p.project_id = m.project_id
            ORDER BY m.forecast_date
        """).fetchall()

        raid_items = connection.execute("""
            SELECT
                r.raid_id,
                r.raid_type,
                r.description,
                r.severity,
                r.owner,
                r.due_date,
                r.status,
                p.project_name,
                r.mitigation,
                r.impact,
                r.approval_status
            FROM raid r
            JOIN projects p ON p.project_id = r.project_id
            ORDER BY
                CASE r.severity
                    WHEN 'CRITICAL' THEN 1
                    WHEN 'HIGH' THEN 2
                    WHEN 'MEDIUM' THEN 3
                    ELSE 4
                END,
                r.due_date
        """).fetchall()

    return projects, milestones, raid_items


st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@500;600;700;800&display=swap');

:root {
    --navy: #14263D;
    --teal: #0D9488;
    --muted: #64748B;
    --line: #E2E8F0;
    --surface: #FFFFFF;
}

html, body, [class*="css"] {
    font-family: 'DM Sans', sans-serif;
}
.stApp {
    background: #F5F8FC;
    color: var(--navy);
}
h1, h2, h3 {
    font-family: 'Manrope', sans-serif !important;
    color: var(--navy) !important;
    letter-spacing: -0.03em;
}
h1 {
    font-size: 3.1rem !important;
    font-weight: 800 !important;
    text-align: center !important;
    margin: 0.25rem auto 1.8rem auto !important;
}
h2, h3 {
    font-weight: 700 !important;
}
h1 + h3 { margin-top: 1.15rem !important; }
[data-testid="stMetric"] {
    background: var(--surface); border: 1px solid var(--line); border-radius: 14px;
    padding: 18px 20px; min-height: 118px; height: 100%; box-sizing: border-box;
    box-shadow: 0 3px 12px rgba(20, 38, 61, 0.04);
}
[data-testid="stMetricLabel"] {
    color: var(--muted);
    font-weight: 600;
}
[data-testid="stMetricValue"] {
    color: var(--navy);
    font-family: 'Manrope', sans-serif;
    font-weight: 800;
    font-size: clamp(1.15rem, 1.7vw, 1.65rem);
    white-space: nowrap;
}
[data-testid="stMetricDelta"] { white-space: nowrap; }
.inline-metric { background: linear-gradient(135deg, var(--card-bg, #FFFFFF), #FFFFFF 90%); border: 1px solid var(--card-border, #E2E8F0); border-left: 5px solid var(--card-accent, #174F86); border-radius: 14px; padding: 18px 20px; min-height: 118px; height: 100%; margin-bottom: 10px; box-sizing: border-box; box-shadow: 0 3px 12px rgba(20,38,61,.04); }
.inline-metric-label { color: #475569; font: 600 .9rem 'DM Sans', sans-serif; margin-bottom: 12px; }
.inline-metric-line { display: flex; align-items: baseline; gap: 10px; flex-wrap: nowrap; white-space: nowrap; }
.inline-metric-value { color: #14263D; font: 800 clamp(1.05rem, 1.6vw, 1.55rem) 'Manrope', sans-serif; letter-spacing: -.03em; }
.inline-metric-note { font: 700 clamp(.62rem, .8vw, .76rem) 'DM Sans', sans-serif; padding: 4px 7px; border-radius: 999px; display: inline-flex; align-items: center; gap: 3px; }
.inline-metric-note.good { color: #176B35; background: #E7F6EC; }
.inline-metric-note.warn { color: #8A5300; background: #FFF4D6; }
.inline-metric-note.bad { color: #A3221B; background: #FDE8E7; }
@media (max-width: 900px) {
    [data-testid="stMetric"] { min-height: 108px; padding: 14px; }
}
[data-testid="stDataFrame"] {
    border: 1px solid var(--line);
    border-radius: 12px;
    overflow: hidden;
}
[data-testid="stDataFrame"] [role="columnheader"] {
    background: #174F86 !important;
    color: #FFFFFF !important;
    font-weight: 700 !important;
}
hr {
    border-color: var(--line);
}
.stSelectbox > label {
    color: var(--navy);
    font-weight: 700;
}
div[data-testid="stMarkdownContainer"] p {
    line-height: 1.6;
}
</style>
""", unsafe_allow_html=True)

def show_table(rows, status_columns=()):
    frame = pd.DataFrame(rows)
    if frame.empty:
        st.info("No records to display.")
        return
    palette = {
        "GREEN": ("#E7F6EC", "#176B35"), "AMBER": ("#FFF4D6", "#8A5300"), "RED": ("#FDE8E7", "#A3221B"),
        "COMPLETED": ("#E7F6EC", "#176B35"), "IN_PROGRESS": ("#E8F1FB", "#174F86"), "NOT_STARTED": ("#F1F5F9", "#475569"), "DELAYED": ("#FDE8E7", "#A3221B"),
        "LOW": ("#E7F6EC", "#176B35"), "MEDIUM": ("#FFF4D6", "#8A5300"), "HIGH": ("#FDE8E7", "#A3221B"), "CRITICAL": ("#6B1720", "#FFFFFF"),
        "OPEN": ("#FFF4D6", "#8A5300"), "RESOLVED": ("#E7F6EC", "#176B35"), "CLOSED": ("#E7F6EC", "#176B35"),
        "PENDING": ("#FFF4D6", "#8A5300"), "APPROVED": ("#E7F6EC", "#176B35"), "REJECTED": ("#FDE8E7", "#A3221B"), "DEFERRED": ("#F1F5F9", "#475569"),
    }
    def cell_style(value):
        key = str(value).upper().replace(" ", "_")
        if key in palette:
            bg, fg = palette[key]
            return f"background-color: {bg}; color: {fg}; font-weight: 700;"
        return ""
    styled = frame.style
    columns = [c for c in status_columns if c in frame.columns]
    if columns:
        styled = styled.map(cell_style, subset=columns)
    # Interactive dataframes are canvas-rendered; CSS cannot reliably recolor their headers.
    styled = styled.set_table_styles([
        {"selector": "th", "props": [("background-color", "#174F86"), ("color", "#FFFFFF"), ("font-weight", "700"), ("padding", "10px 12px"), ("border", "1px solid #D9E3EF")]},
        {"selector": "td", "props": [("padding", "9px 12px"), ("border-bottom", "1px solid #E2E8F0")]},
    ], overwrite=False)
    st.table(styled)

st.title("🏦 Apex Financial Group")
st.subheader("📊 Portfolio Delivery Dashboard")

try:
    projects, milestones, raid_items = load_data()
except sqlite3.Error as error:
    st.error(f"Could not read the PMO database: {error}")
    st.stop()

if not projects:
    st.info("No projects found. Load project data into the database first.")
    st.stop()

total_budget = sum(row[4] or 0 for row in projects)
total_spend = sum(row[5] or 0 for row in projects)
avg_progress = sum(row[7] or 0 for row in projects) / len(projects)
red_projects = sum(row[8] == "RED" for row in projects)
open_raid = sum(row[6] != "CLOSED" for row in raid_items)

# Portfolio health and schedule position are calculated from current actual vs planned progress.
progress_gap = avg_progress - (sum(r[6] or 0 for r in projects) / len(projects))
rag_label = "🟢 GREEN" if progress_gap >= -5 else "🟠 AMBER" if progress_gap >= -10 else "🔴 RED"
schedule_label = "🟢 ON TRACK" if progress_gap >= -5 else "🟠 WATCH" if progress_gap >= -10 else "🔴 BEHIND"
budget_color = "🟢 WITHIN BUDGET" if total_spend <= total_budget else "🔴 OVER BUDGET"
def metric_card(column, label, value, icon, bg, border, accent, note=None, note_tone="good"):
    note_html = f'<span class="inline-metric-note {note_tone}">{note}</span>' if note else ""
    column.markdown(
        f'<div class="inline-metric" style="--card-bg:{bg};--card-border:{border};--card-accent:{accent}">'
        f'<div class="inline-metric-label">{icon} &nbsp;{label}</div>'
        f'<div class="inline-metric-line"><span class="inline-metric-value">{value}</span>{note_html}</div></div>',
        unsafe_allow_html=True,
    )

metric_row_one = st.columns(3)
metric_row_two = st.columns(3)
metric_card(metric_row_one[0], "Projects", str(len(projects)), "📁", "#EAF3FF", "#C8DCF7", "#3478C8")
rag_icon = "🟢" if "GREEN" in rag_label else "🟠" if "AMBER" in rag_label else "🔴"
rag_bg, rag_border, rag_accent = ("#EAF7EF", "#C6E8D0", "#31945B") if "GREEN" in rag_label else ("#FFF6E4", "#F1D99C", "#D59A26") if "AMBER" in rag_label else ("#FDEDEC", "#F2C7C4", "#D44F48")
metric_card(metric_row_one[1], "Portfolio RAG", rag_label.replace("🟢 ", "").replace("🟠 ", "").replace("🔴 ", ""), rag_icon, rag_bg, rag_border, rag_accent)
schedule_tone = "good" if progress_gap >= 0 else "warn" if progress_gap >= -10 else "bad"
schedule_bg, schedule_border, schedule_accent = ("#EAF7EF", "#C6E8D0", "#31945B") if schedule_tone == "good" else ("#FFF6E4", "#F1D99C", "#D59A26") if schedule_tone == "warn" else ("#FDEDEC", "#F2C7C4", "#D44F48")
metric_card(metric_row_one[2], "Schedule progress", f"{avg_progress:.0f}%", "🗓️", schedule_bg, schedule_border, schedule_accent, f'{"↑" if progress_gap >= 0 else "↓"} {progress_gap:+.0f} pts vs plan', schedule_tone)
metric_card(metric_row_two[0], "Approved budget", f"${total_budget / 1_000_000:.2f}M", "💼", "#F2EEFF", "#DDD3FA", "#8061C9")
budget_tone = "good" if total_spend <= total_budget else "bad"
metric_card(metric_row_two[1], "Actual spend", f"${total_spend / 1_000_000:.2f}M", "💳", "#EAF7EF" if budget_tone == "good" else "#FDEDEC", "#C6E8D0" if budget_tone == "good" else "#F2C7C4", "#31945B" if budget_tone == "good" else "#D44F48", f'{"🟢" if budget_tone == "good" else "🔴"} {"Under budget" if budget_tone == "good" else "Over budget"}', budget_tone)
metric_card(metric_row_two[2], "Open CRAAID", str(open_raid), "🧭", "#E7F7F7", "#C2E8E7", "#249A96")

st.divider()
st.subheader("📁 Project portfolio")
project_rows = [{
    "Project": row[1], "Business unit": row[2], "Project manager": row[3],
    "Health": row[8], "Planned progress": f"{row[6]:.0f}%", "Actual progress": f"{row[7]:.0f}%",
    "Schedule variance": f"{(row[7] or 0) - (row[6] or 0):+.0f} pts",
    "Budget": f"${row[4]:,.0f}", "Spend": f"${row[5]:,.0f}", "Target date": row[9],
} for row in projects]
show_table(project_rows, status_columns=("Health",))

st.divider()
st.subheader("🗓️ Milestones")
show_table([{"Milestone":r[0],"Project":r[1],"Forecast":r[2],"Status":r[3],"Complete":f"{r[4]:.0f}%"} for r in milestones], status_columns=("Status",))

st.divider()
st.page_link("pages/02_CRAAID_Register.py", label="Open CRAAID register", icon="🧭")
st.caption("Portfolio progress uses actual delivery progress. Schedule position compares actual progress with planned progress; it is a progress-based indicator, not a date-based schedule forecast.")

st.divider()
st.subheader("Project details")

project_names = {row[1]: row[0] for row in projects}
selected_project = st.selectbox("Choose a project", list(project_names))
selected_project_id = project_names[selected_project]

with sqlite3.connect(DATABASE_FILE) as connection:
    status_updates = connection.execute("""
        SELECT reporting_date, progress, commentary, confidence, submitted_by
        FROM status_updates
        WHERE project_id = ?
        ORDER BY reporting_date DESC
    """, (selected_project_id,)).fetchall()

    project_milestones = connection.execute("""
        SELECT milestone_name, baseline_date, forecast_date, completion, status
        FROM milestones
        WHERE project_id = ?
        ORDER BY forecast_date
    """, (selected_project_id,)).fetchall()

    project_raid = connection.execute("""
        SELECT raid_type, description, severity, owner, due_date, status, mitigation, impact, approval_status
        FROM raid
        WHERE project_id = ?
        ORDER BY due_date
    """, (selected_project_id,)).fetchall()

    project_dependencies = connection.execute("""
        SELECT
            source.project_name,
            dependent.project_name,
            d.description,
            d.impact,
            d.owner,
            d.status
        FROM dependencies d
        JOIN projects source ON source.project_id = d.source_project_id
        JOIN projects dependent ON dependent.project_id = d.dependent_project_id
        WHERE d.source_project_id = ? OR d.dependent_project_id = ?
    """, (selected_project_id, selected_project_id)).fetchall()

    project_decisions = connection.execute("""
        SELECT decision_required, decision_owner, due_date, outcome, status
        FROM decisions
        WHERE project_id = ?
        ORDER BY due_date
    """, (selected_project_id,)).fetchall()

st.markdown("### 📝 Status updates")
show_table([{"Reporting date":r[0],"Progress":f"{r[1]:.0f}%" if r[1] is not None else "","Commentary":r[2],"Confidence":r[3],"Submitted by":r[4]} for r in status_updates], status_columns=("Confidence",))

st.markdown("### 🗓️ Milestones")
show_table([{"Milestone":r[0],"Baseline":r[1],"Forecast":r[2],"Complete":f"{r[3]:.0f}%","Status":r[4]} for r in project_milestones], status_columns=("Status",))

st.markdown("### 🔴 Risks and Issues")
show_table([{"Category":r[0],"Description":r[1],"Severity":r[2] or "—","Owner":r[3] or "—","Due":r[4] or "—","Status":r[5],"Response":r[6] or "—"} for r in project_raid if r[0] in ("RISK","ISSUE")], status_columns=("Severity","Status"))

st.markdown("### 🔄 Change Requests")
show_table([{"Description":r[1],"Impact":r[7] or "—","Approval":r[8] or "PENDING","Owner":r[3] or "—","Due":r[4] or "—","Status":r[5]} for r in project_raid if r[0] == "CHANGE_REQUEST"], status_columns=("Approval","Status"))

st.markdown("### 💡 Assumptions")
show_table([{"Description":r[1],"Owner":r[3] or "—","Due":r[4] or "—","Status":r[5],"Response":r[6] or "—"} for r in project_raid if r[0] == "ASSUMPTION"], status_columns=("Status",))

st.markdown("### ✅ Action Items")
show_table([{"Action":r[1],"Owner":r[3] or "—","Due":r[4] or "—","Status":r[5],"Update":r[6] or "—"} for r in project_raid if r[0] == "ACTION"], status_columns=("Status",))

st.markdown("### 🔗 Dependencies")
show_table([{"Source project":r[0],"Dependent project":r[1],"Description":r[2],"Impact":r[3],"Owner":r[4],"Status":r[5]} for r in project_dependencies], status_columns=("Status",))

st.markdown("### 🗳️ Decisions")
show_table([{"Decision required":r[0],"Owner":r[1],"Due":r[2],"Outcome":r[3],"Status":r[4]} for r in project_decisions], status_columns=("Status",))

st.divider()
st.page_link("pages/02_CRAAID_Register.py", label="Manage CRAAID items", icon="✏️")

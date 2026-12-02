import sqlite3
import uuid
from pathlib import Path
from datetime import date

import pandas as pd
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_FILE = BASE_DIR / "database" / "pmo.db"


def ensure_risk_columns():
    """Upgrade an existing local/demo database without replacing its records."""
    with sqlite3.connect(DATABASE_FILE) as connection:
        columns = {row[1] for row in connection.execute("PRAGMA table_info(raid)")}
        additions = {
            "probability": "INTEGER CHECK (probability BETWEEN 1 AND 5)",
            "impact_rating": "INTEGER CHECK (impact_rating BETWEEN 1 AND 5)",
            "residual_probability": "INTEGER CHECK (residual_probability BETWEEN 1 AND 5)",
            "residual_impact_rating": "INTEGER CHECK (residual_impact_rating BETWEEN 1 AND 5)",
            "risk_trend": "TEXT CHECK (risk_trend IN ('INCREASING','STABLE','DECREASING','NEW'))",
            "cost_impact": "REAL",
            "schedule_impact_days": "INTEGER",
            "next_review_date": "TEXT",
        }
        for name, definition in additions.items():
            if name not in columns:
                connection.execute(f"ALTER TABLE raid ADD COLUMN {name} {definition}")
        milestone_columns = {row[1] for row in connection.execute("PRAGMA table_info(milestones)")}
        if "actual_date" not in milestone_columns:
            connection.execute("ALTER TABLE milestones ADD COLUMN actual_date TEXT")
        project_columns = {row[1] for row in connection.execute("PRAGMA table_info(projects)")}
        if "forecast_finish" not in project_columns:
            connection.execute("ALTER TABLE projects ADD COLUMN forecast_finish TEXT")
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS project_baseline_changes (
                change_id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                prior_baseline_finish TEXT,
                new_baseline_finish TEXT NOT NULL,
                prior_forecast_finish TEXT,
                new_forecast_finish TEXT,
                change_reason TEXT NOT NULL,
                requested_by TEXT NOT NULL,
                approved_by TEXT,
                approval_status TEXT NOT NULL DEFAULT 'PROPOSED'
                    CHECK (approval_status IN ('PROPOSED','APPROVED','REJECTED')),
                recorded_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS project_benefits (
                benefit_id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                benefit_name TEXT NOT NULL,
                measure_unit TEXT NOT NULL,
                baseline_value REAL NOT NULL,
                target_value REAL NOT NULL,
                actual_value REAL,
                benefit_owner TEXT,
                target_date TEXT,
                direction TEXT NOT NULL DEFAULT 'HIGHER' CHECK (direction IN ('HIGHER','LOWER')),
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE
            );
        """)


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
                start_date,
                target_date,
                forecast_finish
            FROM projects
            ORDER BY project_name
        """).fetchall()

        milestones = connection.execute("""
            SELECT
                m.milestone_name,
                p.project_name,
                m.baseline_date,
                m.forecast_date,
                m.actual_date,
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
                r.approval_status,
                r.probability,
                r.impact_rating,
                r.residual_probability,
                r.residual_impact_rating,
                r.risk_trend,
                r.cost_impact,
                r.schedule_impact_days,
                r.next_review_date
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
        "LOW": ("#E7F6EC", "#176B35"), "MEDIUM": ("#FFF4D6", "#8A5300"), "MODERATE": ("#FFF4D6", "#8A5300"), "HIGH": ("#FDE8E7", "#A3221B"), "CRITICAL": ("#6B1720", "#FFFFFF"),
        "INCREASING": ("#FDE8E7", "#A3221B"), "STABLE": ("#E8F1FB", "#174F86"), "DECREASING": ("#E7F6EC", "#176B35"),
        "OPEN": ("#FFF4D6", "#8A5300"), "RESOLVED": ("#E7F6EC", "#176B35"), "CLOSED": ("#E7F6EC", "#176B35"),
        "PENDING": ("#FFF4D6", "#8A5300"), "PROPOSED": ("#FFF4D6", "#8A5300"), "APPROVED": ("#E7F6EC", "#176B35"), "REJECTED": ("#FDE8E7", "#A3221B"), "DEFERRED": ("#F1F5F9", "#475569"),
        "TARGET MET": ("#E7F6EC", "#176B35"), "IMPROVING": ("#E8F1FB", "#174F86"), "AT BASELINE": ("#FFF4D6", "#8A5300"), "MOVING AWAY": ("#FDE8E7", "#A3221B"), "NOT REPORTED": ("#F1F5F9", "#475569"), "CHECK TARGET": ("#FFF4D6", "#8A5300"),
    }
    def cell_style(value):
        key = str(value).upper().replace(" ", "_")
        match = next((token for token in ("CRITICAL", "HIGH", "MODERATE", "LOW", "DECREASING", "STABLE", "INCREASING") if token in key), key)
        if match in palette:
            bg, fg = palette[match]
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
st.markdown('<div style="text-align:center;color:#64748B;font-size:1rem;margin-top:-1.35rem;margin-bottom:1.2rem">A demo project by <strong>Saurabh Shahane</strong>, showcasing AI capabilities in PMO reporting</div>', unsafe_allow_html=True)
st.subheader("📊 Portfolio Delivery Dashboard")

try:
    ensure_risk_columns()
    projects, milestones, raid_items = load_data()
except sqlite3.Error as error:
    st.error(f"Could not read the PMO database: {error}")
    st.stop()

if not projects:
    st.info("No projects found. Load project data into the database first.")
    st.stop()

total_budget = sum(row[4] or 0 for row in projects)
total_spend = sum(row[5] or 0 for row in projects)
red_projects = sum(row[8] == "RED" for row in projects)
amber_projects = sum(row[8] == "AMBER" for row in projects)
open_raid = sum(row[6] != "CLOSED" for row in raid_items)
project_starts = [date.fromisoformat(row[9]) for row in projects if row[9]]
project_finishes = [date.fromisoformat(row[11] or row[10]) for row in projects if row[11] or row[10]]
portfolio_start = min(project_starts) if project_starts else None
portfolio_finish = max(project_finishes) if project_finishes else None
today = date.today()
overdue_projects = sum(bool(row[11] or row[10]) and date.fromisoformat(row[11] or row[10]) < today and (row[7] or 0) < 100 for row in projects)
unscored_risks = sum(row[1] == "RISK" and (row[11] is None or row[12] is None) for row in raid_items)
scored_risks = [row for row in raid_items if row[1] == "RISK" and row[11] is not None and row[12] is not None]

def risk_band(score):
    return "CRITICAL" if score >= 15 else "HIGH" if score >= 10 else "MODERATE" if score >= 5 else "LOW"

def benefit_state(actual, baseline, target, direction):
    if actual is None:
        return "NOT REPORTED"
    attainment = (actual - baseline) / (target - baseline) if direction == "HIGHER" and target != baseline else (baseline - actual) / (baseline - target) if direction == "LOWER" and target != baseline else None
    if attainment is None:
        return "TARGET MET" if actual == target else "CHECK TARGET"
    return "TARGET MET" if attainment >= 1 else "IMPROVING" if attainment > 0 else "AT BASELINE" if attainment == 0 else "MOVING AWAY"

# Progress gap is separate from schedule finish variance; dates are reported in calendar days.
finish_variances = [(date.fromisoformat(row[11]) - date.fromisoformat(row[10])).days for row in projects if row[10] and row[11]]
average_finish_variance = round(sum(finish_variances) / len(finish_variances)) if finish_variances else None
late_forecasts = sum(days > 0 for days in finish_variances)
rag_label = "🔴 RED" if red_projects else "🟠 AMBER" if amber_projects else "🟢 GREEN"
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
schedule_tone = "warn" if average_finish_variance is None else "good" if average_finish_variance <= 0 else "warn" if average_finish_variance <= 30 else "bad"
schedule_bg, schedule_border, schedule_accent = ("#EAF7EF", "#C6E8D0", "#31945B") if schedule_tone == "good" else ("#FFF6E4", "#F1D99C", "#D59A26") if schedule_tone == "warn" else ("#FDEDEC", "#F2C7C4", "#D44F48")
variance_text = f"{average_finish_variance:+d} days" if average_finish_variance is not None else "Not forecast"
variance_note = f"{late_forecasts} of {len(finish_variances)} forecasted projects late" if finish_variances else "Set forecast finish dates"
metric_card(metric_row_one[2], "Schedule variance", variance_text, "🗓️", schedule_bg, schedule_border, schedule_accent, variance_note, schedule_tone)
metric_card(metric_row_two[0], "Approved budget", f"${total_budget / 1_000_000:.2f}M", "💼", "#F2EEFF", "#DDD3FA", "#8061C9")
budget_used = total_spend / total_budget * 100 if total_budget else 0
budget_tone = "warn" if budget_used >= 85 else "good"
metric_card(metric_row_two[1], "Spend to date", f"${total_spend / 1_000_000:.2f}M", "💳", "#EAF7EF" if budget_tone == "good" else "#FFF6E4", "#C6E8D0" if budget_tone == "good" else "#F1D99C", "#31945B" if budget_tone == "good" else "#D59A26", f"{budget_used:.0f}% of approved", budget_tone)
metric_card(metric_row_two[2], "Open CRAAID", str(open_raid), "🧭", "#E7F7F7", "#C2E8E7", "#249A96")

period_label = f"{portfolio_start:%d %b %Y} – {portfolio_finish:%d %b %Y}" if portfolio_start and portfolio_finish else "Project dates incomplete"
st.caption(f"🗓️ **Portfolio delivery window:** {period_label} · Derived from the earliest project start and latest current forecast (or target) finish · Reporting date: {today:%d %b %Y}")
late_names = [row[1] for row in projects if (row[11] or row[10]) and date.fromisoformat(row[11] or row[10]) < today and (row[7] or 0) < 100]
if late_names:
    st.warning(f"{len(late_names)} project(s) are past target finish and not complete: " + ", ".join(late_names))
with sqlite3.connect(DATABASE_FILE) as connection:
    overdue_decisions = connection.execute("SELECT COUNT(*) FROM decisions WHERE status='PENDING' AND due_date < ?", (today.isoformat(),)).fetchone()[0]
    overdue_actions = connection.execute("SELECT COUNT(*) FROM raid WHERE raid_type='ACTION' AND status!='CLOSED' AND due_date < ?", (today.isoformat(),)).fetchone()[0]
    latest_update = connection.execute("SELECT MAX(reporting_date) FROM status_updates").fetchone()[0]
attention = st.columns(4)
attention[0].metric("Projects past forecast / target", overdue_projects, delta="Finish needs recovery" if overdue_projects else "None")
attention[1].metric("Overdue decisions", overdue_decisions, delta="Needs sponsor action" if overdue_decisions else "None")
attention[2].metric("Overdue actions", overdue_actions, delta="Past due" if overdue_actions else "None")
attention[3].metric("Latest status report", latest_update or "No updates", delta=f"As of {today:%d %b}" if latest_update else "Data missing")

st.divider()
st.subheader("📁 Project portfolio")
project_rows = [{
    "Project": row[1], "Business unit": row[2], "Project manager": row[3],
    "Health": row[8], "Start date": row[9] or "—", "Baseline finish": row[10] or "—", "Forecast finish": row[11] or row[10] or "—",
    "Date position": (f"{(date.fromisoformat(row[11] or row[10]) - today).days} days left" if (row[11] or row[10]) and date.fromisoformat(row[11] or row[10]) >= today else f"{(today - date.fromisoformat(row[11] or row[10])).days} days overdue" if (row[11] or row[10]) and (row[7] or 0) < 100 else "Complete") ,
    "Finish variance": f"{(date.fromisoformat(row[11])-date.fromisoformat(row[10])).days:+d} days" if row[10] and row[11] else "Not forecast",
    "Planned progress": f"{row[6]:.0f}%", "Actual progress": f"{row[7]:.0f}%",
    "Progress gap (pts)": f"{(row[7] or 0) - (row[6] or 0):+.0f}",
    "Budget": f"${row[4]:,.0f}", "Spend": f"${row[5]:,.0f}",
} for row in projects]
show_table(project_rows, status_columns=("Health",))

st.divider()
st.subheader("🧭 Portfolio timeline")
if portfolio_start and portfolio_finish:
    span_days = max((portfolio_finish - portfolio_start).days, 1)
    tick_dates = [portfolio_start + (portfolio_finish - portfolio_start) * fraction for fraction in (0, .25, .5, .75, 1)]
    tick_html = "".join(f'<span style="text-align:center">{tick:%b %Y}</span>' for tick in tick_dates)
    st.markdown(f'<div style="margin-left:230px;display:grid;grid-template-columns:repeat(5,1fr);color:#64748B;font-size:.76rem;margin-bottom:8px">{tick_html}</div>', unsafe_allow_html=True)
    legend = '<div style="display:flex;gap:18px;align-items:center;font-size:.8rem;color:#475569;margin-bottom:14px"><span><i style="display:inline-block;width:18px;height:8px;background:#174F86;border-radius:4px;margin-right:6px"></i>Approved baseline</span><span><i style="display:inline-block;width:9px;height:9px;background:#D44F48;border-radius:50%;margin-right:6px"></i>Forecast finish</span><span><i style="display:inline-block;height:14px;border-left:2px solid #111827;margin:0 6px 0 2px"></i>Today</span></div>'
    st.markdown(legend, unsafe_allow_html=True)
    for row in projects:
        if not row[9] or not (row[11] or row[10]):
            continue
        start = date.fromisoformat(row[9]); baseline = date.fromisoformat(row[10]) if row[10] else date.fromisoformat(row[11]); forecast = date.fromisoformat(row[11]) if row[11] else baseline
        left = max(0, min(100, (start - portfolio_start).days / span_days * 100))
        baseline_width = max(0.5, min(100-left, (baseline - start).days / span_days * 100))
        forecast_pos = max(0, min(100, (forecast - portfolio_start).days / span_days * 100))
        today_pos = max(0, min(100, (today - portfolio_start).days / span_days * 100))
        delta_days = (forecast - baseline).days
        delta_color = "#D44F48" if delta_days > 0 else "#31945B" if delta_days < 0 else "#64748B"
        if row[11]:
            label = f"Baseline {baseline:%d %b} · Forecast {forecast:%d %b} ({delta_days:+d}d)"
            variance_left = min((baseline - portfolio_start).days, (forecast - portfolio_start).days) / span_days * 100
            variance_html = f'<i style="position:absolute;left:{variance_left:.2f}%;width:{abs(delta_days)/span_days*100:.2f}%;height:4px;top:9px;background:{delta_color}"></i>'
            forecast_html = f'<i style="position:absolute;left:{forecast_pos:.2f}%;top:5px;width:12px;height:12px;background:{delta_color};border:2px solid #FFF;border-radius:50%;box-shadow:0 0 0 1px {delta_color};transform:translateX(-50%)"></i>'
        else:
            label = f"Baseline {baseline:%d %b} · Forecast not set"
            variance_html = forecast_html = ""
        st.markdown(f'<div style="display:grid;grid-template-columns:220px minmax(180px,1fr) 270px;gap:12px;align-items:center;margin:12px 0"><div style="font-weight:650;color:#14263D">{row[1]}</div><div style="height:22px;background:#F0F4F8;border-radius:11px;position:relative;overflow:hidden"><i style="position:absolute;left:{left:.2f}%;width:{baseline_width:.2f}%;height:10px;top:6px;background:#174F86;border-radius:6px"></i>{variance_html}{forecast_html}<i style="position:absolute;left:{today_pos:.2f}%;top:0;height:22px;border-left:2px solid #111827"></i></div><div style="font-size:.75rem;color:{delta_color};font-weight:700;white-space:nowrap">{label}</div></div>', unsafe_allow_html=True)
    st.caption("Blue bar = approved start-to-finish baseline. Dot = current forecast finish. Red means forecast late; green means forecast early. Variance is shown in calendar days.")

st.divider()
st.subheader("🎯 Portfolio benefits")
with sqlite3.connect(DATABASE_FILE) as connection:
    portfolio_benefits = connection.execute("""
        SELECT p.project_name,b.benefit_name,b.measure_unit,b.baseline_value,b.target_value,
               b.actual_value,b.benefit_owner,b.target_date,b.direction
        FROM project_benefits b JOIN projects p ON p.project_id=b.project_id
        ORDER BY p.project_name,b.benefit_name
    """).fetchall()
if portfolio_benefits:
    tracked_count=len(portfolio_benefits)
    measured_count=sum(row[5] is not None for row in portfolio_benefits)
    achieved_count=sum(benefit_state(row[5],row[3],row[4],row[8])=="TARGET MET" for row in portfolio_benefits)
    benefit_metrics=st.columns(3)
    benefit_metrics[0].metric("Benefits tracked",tracked_count)
    benefit_metrics[1].metric("Benefits with actuals",measured_count)
    benefit_metrics[2].metric("Targets achieved",achieved_count)
    show_table([{"Project":row[0],"Benefit measure":row[1],"Baseline":f"{row[3]:g} {row[2]}","Target":f"{row[4]:g} {row[2]}","Actual":f"{row[5]:g} {row[2]}" if row[5] is not None else "Not reported","Owner":row[6] or "Unassigned","Target date":row[7] or "—","Status":benefit_state(row[5],row[3],row[4],row[8])} for row in portfolio_benefits],status_columns=("Status",))
else:
    st.info("No benefit measures are recorded yet. Add agreed baseline and target values in Project details; the portfolio view will then show progress across projects.")

st.divider()
st.subheader("⚠️ Risk exposure")
if scored_risks:
    matrix = pd.DataFrame(0, index=range(5, 0, -1), columns=range(1, 6))
    for item in scored_risks:
        matrix.loc[item[12], item[11]] += 1
    matrix.index.name = "Impact ↓ / Probability →"
    matrix.columns = [f"P{col}" for col in matrix.columns]
    def matrix_style(value, row_index, col_index):
        score = row_index * col_index
        bg = "#FDE8E7" if score >= 15 else "#FDECC8" if score >= 10 else "#FFF7D6" if score >= 5 else "#E7F6EC"
        return f"background-color:{bg};color:#14263D;font-weight:700;text-align:center"
    styled_matrix = matrix.style.apply(lambda row: [matrix_style(v, int(row.name), int(c[1:])) for c,v in row.items()], axis=1)
    left, right = st.columns([1, 1.5])
    left.markdown("**Probability × impact · 1–5 scale**")
    left.dataframe(styled_matrix, use_container_width=True)
    left.caption("Bands: 1–4 Low · 5–9 Moderate · 10–14 High · 15–25 Critical")
    risk_rows=[]
    for item in scored_risks:
        inherent=item[11]*item[12]
        residual=item[13]*item[14] if item[13] is not None and item[14] is not None else None
        risk_rows.append({"Risk":item[2],"Project":item[7],"P×I":f"{item[11]}×{item[12]} = {inherent}","Rating":risk_band(inherent),"Residual":f"{residual} · {risk_band(residual)}" if residual is not None else "Not assessed","Trend":(item[15] or "NOT SET").replace("_"," ")})
    with right:
        show_table(risk_rows, status_columns=("Rating","Trend"))
else:
    st.info("No risks have probability and impact ratings yet. Add ratings in the CRAAID Register to populate the portfolio risk matrix.")
if unscored_risks:
    st.caption(f"{unscored_risks} open or active risk(s) still need probability and impact ratings. Scores are never inferred from severity.")

st.divider()
st.subheader("🗓️ Milestones")
show_table([{"Milestone":r[0],"Project":r[1],"Baseline":r[2] or "—","Forecast":r[3] or "—","Actual":r[4] or "—","Slip":f"{(date.fromisoformat(r[3])-date.fromisoformat(r[2])).days:+d} days" if r[2] and r[3] else "—","Status":r[5],"Complete":f"{r[6]:.0f}%"} for r in milestones], status_columns=("Status",))

st.divider()
st.page_link("pages/02_CRAAID_Register.py", label="Open CRAAID register", icon="🧭")
st.caption("Schedule variance is the difference between forecast and approved finish dates, shown in calendar days. Progress gap is separate and shown in percentage points in the project table.")

st.divider()
st.subheader("Project details")

project_names = {row[1]: row[0] for row in projects}
selected_project = st.selectbox("Choose a project", list(project_names))
selected_project_id = project_names[selected_project]
selected_project_row = next(row for row in projects if row[0] == selected_project_id)
with st.expander("Propose a finish-date baseline change"):
    with st.form("project_baseline_change_form"):
        c1,c2=st.columns(2)
        baseline_input=c1.date_input("New approved baseline finish",value=date.fromisoformat(selected_project_row[10]) if selected_project_row[10] else today)
        forecast_input=c2.date_input("Current forecast finish",value=date.fromisoformat(selected_project_row[11]) if selected_project_row[11] else (date.fromisoformat(selected_project_row[10]) if selected_project_row[10] else today))
        reason=st.text_area("Reason and delivery impact")
        requested_by=st.text_input("Requested by",value="Saurabh Shahane")
        c3,c4=st.columns(2)
        approval_status=c3.selectbox("Change status",["PROPOSED","APPROVED","REJECTED"])
        approved_by=c4.text_input("Approved by",value="Saurabh Shahane" if approval_status=="APPROVED" else "")
        if st.form_submit_button("Save baseline change"):
            if not reason.strip() or not requested_by.strip():
                st.error("Add a reason and requester.")
            elif approval_status=="APPROVED" and not approved_by.strip():
                st.error("Record who approved the baseline change.")
            elif forecast_input < baseline_input:
                st.error("Forecast finish must be the same day as or later than the approved baseline finish.")
            else:
                with sqlite3.connect(DATABASE_FILE) as connection:
                    connection.execute("INSERT INTO project_baseline_changes (change_id,project_id,prior_baseline_finish,new_baseline_finish,prior_forecast_finish,new_forecast_finish,change_reason,requested_by,approved_by,approval_status) VALUES (?,?,?,?,?,?,?,?,?,?)",(f"BCH-{uuid.uuid4().hex[:10].upper()}",selected_project_id,selected_project_row[10],baseline_input.isoformat(),selected_project_row[11],forecast_input.isoformat(),reason.strip(),requested_by.strip(),approved_by.strip() or None,approval_status))
                    if approval_status=="APPROVED":
                        connection.execute("UPDATE projects SET target_date=?,forecast_finish=?,last_updated=? WHERE project_id=?",(baseline_input.isoformat(),forecast_input.isoformat(),today.isoformat(),selected_project_id))
                st.cache_data.clear()
                st.success("Approved changes are active. Proposed or rejected changes are recorded in the history without changing the active dates.")
                st.rerun()

with sqlite3.connect(DATABASE_FILE) as connection:
    status_updates = connection.execute("""
        SELECT reporting_date, progress, commentary, confidence, submitted_by
        FROM status_updates
        WHERE project_id = ?
        ORDER BY reporting_date DESC
    """, (selected_project_id,)).fetchall()

    project_milestones = connection.execute("""
    SELECT milestone_name, baseline_date, forecast_date, actual_date, completion, status
        FROM milestones
        WHERE project_id = ?
        ORDER BY forecast_date
    """, (selected_project_id,)).fetchall()

    project_raid = connection.execute("""
        SELECT raid_type, description, severity, owner, due_date, status, mitigation, impact, approval_status,
               probability, impact_rating, residual_probability, residual_impact_rating, risk_trend,
               cost_impact, schedule_impact_days, next_review_date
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

    baseline_history = connection.execute("""
        SELECT prior_baseline_finish,new_baseline_finish,prior_forecast_finish,new_forecast_finish,
               change_reason,requested_by,approved_by,approval_status,recorded_at
        FROM project_baseline_changes WHERE project_id=? ORDER BY recorded_at DESC
    """, (selected_project_id,)).fetchall()

    project_benefits = connection.execute("""
        SELECT benefit_id,benefit_name,measure_unit,baseline_value,target_value,actual_value,
               benefit_owner,target_date,direction,updated_at
        FROM project_benefits WHERE project_id=? ORDER BY benefit_name
    """, (selected_project_id,)).fetchall()

st.markdown("### 📝 Status updates")
show_table([{"Reporting date":r[0],"Progress":f"{r[1]:.0f}%" if r[1] is not None else "","Commentary":r[2],"Confidence":r[3],"Submitted by":r[4]} for r in status_updates], status_columns=("Confidence",))

st.markdown("### 🧾 Baseline change history")
show_table([{"Recorded":r[8],"Baseline change":f"{r[0] or '—'} → {r[1]}","Forecast change":f"{r[2] or '—'} → {r[3] or '—'}","Reason":r[4],"Requested by":r[5],"Approved by":r[6] or "—","Status":r[7]} for r in baseline_history], status_columns=("Status",))

st.markdown("### 🎯 Benefits tracking")
if project_benefits:
    benefit_rows=[]
    for benefit in project_benefits:
        baseline,target,actual=benefit[3],benefit[4],benefit[5]
        state=benefit_state(actual,baseline,target,benefit[8])
        benefit_rows.append({"Benefit":benefit[1],"Measure":benefit[2],"Baseline":baseline,"Target":target,"Actual":actual if actual is not None else "Not reported","Owner":benefit[6] or "Unassigned","Target date":benefit[7] or "—","Status":state})
    show_table(benefit_rows,status_columns=("Status",))
else:
    st.info("No benefit measures are recorded for this project yet. Add the agreed baseline and target; actual values can be updated as evidence becomes available.")

benefit_choices={"＋ Add a benefit":None}
benefit_choices.update({f"{row[1]} · {row[0]}":row for row in project_benefits})
benefit_choice=st.selectbox("Benefit record",list(benefit_choices),key="benefit_record_choice")
selected_benefit=benefit_choices[benefit_choice]
with st.form("project_benefit_form"):
    b1,b2=st.columns(2)
    benefit_name=b1.text_input("Benefit measure",value=selected_benefit[1] if selected_benefit else "")
    benefit_unit=b2.text_input("Unit (e.g. %, hours, $)",value=selected_benefit[2] if selected_benefit else "")
    b3,b4,b5=st.columns(3)
    benefit_baseline=b3.number_input("Baseline",value=float(selected_benefit[3]) if selected_benefit else 0.0)
    benefit_target=b4.number_input("Target",value=float(selected_benefit[4]) if selected_benefit else 0.0)
    has_actual=b5.checkbox("Actual measured",value=selected_benefit[5] is not None if selected_benefit else False)
    benefit_actual=st.number_input("Actual value",value=float(selected_benefit[5]) if selected_benefit and selected_benefit[5] is not None else 0.0,disabled=not has_actual)
    b6,b7,b8=st.columns(3)
    benefit_direction=b6.selectbox("Success means value is",["HIGHER","LOWER"],index=["HIGHER","LOWER"].index(selected_benefit[8]) if selected_benefit else 0,format_func=lambda x:"Higher" if x=="HIGHER" else "Lower")
    benefit_owner=b7.text_input("Benefit owner",value=selected_benefit[6] or "" if selected_benefit else "")
    benefit_due=b8.date_input("Target date",value=date.fromisoformat(selected_benefit[7]) if selected_benefit and selected_benefit[7] else today)
    if st.form_submit_button("Save benefit measure",type="primary"):
        if not benefit_name.strip() or not benefit_unit.strip():
            st.error("Enter a benefit measure and its unit.")
        else:
            benefit_id=selected_benefit[0] if selected_benefit else f"BEN-{uuid.uuid4().hex[:10].upper()}"
            with sqlite3.connect(DATABASE_FILE) as connection:
                connection.execute("INSERT INTO project_benefits (benefit_id,project_id,benefit_name,measure_unit,baseline_value,target_value,actual_value,benefit_owner,target_date,direction,updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP) ON CONFLICT(benefit_id) DO UPDATE SET benefit_name=excluded.benefit_name,measure_unit=excluded.measure_unit,baseline_value=excluded.baseline_value,target_value=excluded.target_value,actual_value=excluded.actual_value,benefit_owner=excluded.benefit_owner,target_date=excluded.target_date,direction=excluded.direction,updated_at=CURRENT_TIMESTAMP",(benefit_id,selected_project_id,benefit_name.strip(),benefit_unit.strip(),benefit_baseline,benefit_target,benefit_actual if has_actual else None,benefit_owner.strip() or None,benefit_due.isoformat(),benefit_direction))
            st.success("Benefit measure saved.")
            st.rerun()

st.markdown("### 🗓️ Milestones")
show_table([{"Milestone":r[0],"Baseline":r[1] or "—","Forecast":r[2] or "—","Actual completion":r[3] or "—","Slip":f"{(date.fromisoformat(r[2])-date.fromisoformat(r[1])).days:+d} days" if r[1] and r[2] else "—","Complete":f"{r[4]:.0f}%","Status":r[5]} for r in project_milestones], status_columns=("Status",))
with st.expander("Record a milestone actual completion date"):
    open_milestones=[r for r in project_milestones if r[5] == "COMPLETED"]
    if open_milestones:
        with st.form("milestone_actual_form"):
            milestone_by_name={f"{r[0]} · baseline {r[1] or 'not set'}":r for r in open_milestones}
            chosen=st.selectbox("Completed milestone",list(milestone_by_name))
            existing_actual=milestone_by_name[chosen][3]
            actual_date=st.text_input("Actual completion date (YYYY-MM-DD)",value=existing_actual or "")
            if st.form_submit_button("Save actual date"):
                try:
                    parsed=date.fromisoformat(actual_date.strip())
                    with sqlite3.connect(DATABASE_FILE) as connection:
                        connection.execute("UPDATE milestones SET actual_date=? WHERE project_id=? AND milestone_name=?",(parsed.isoformat(),selected_project_id,milestone_by_name[chosen][0]))
                    st.success("Milestone actual date saved.")
                    st.rerun()
                except ValueError:
                    st.error("Enter a valid date in YYYY-MM-DD format.")
    else:
        st.info("Mark a milestone complete before recording its actual completion date.")

st.markdown("### 🔴 Risks and Issues")
show_table([{"Category":r[0],"Description":r[1],"Severity":r[2] or "—","Risk score":f"{r[9]}×{r[10]} = {r[9]*r[10]} ({risk_band(r[9]*r[10])})" if r[9] and r[10] else "Not scored","Residual score":f"{r[11]*r[12]} ({risk_band(r[11]*r[12])})" if r[11] and r[12] else "Not assessed","Trend":(r[13] or "—").replace("_"," "),"Owner":r[3] or "—","Due":r[4] or "—","Status":r[5],"Response":r[6] or "—"} for r in project_raid if r[0] in ("RISK","ISSUE")], status_columns=("Severity","Status"))

st.markdown("### 🔄 Change Requests")
show_table([{"Description":r[1],"Narrative impact":r[7] or "—","Cost impact":f"${r[14]:,.0f}" if r[14] is not None else "—","Schedule impact":f"{r[15]:+d} days" if r[15] is not None else "—","Approval":r[8] or "PENDING","Owner":r[3] or "—","Due":r[4] or "—","Status":r[5]} for r in project_raid if r[0] == "CHANGE_REQUEST"], status_columns=("Approval","Status"))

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

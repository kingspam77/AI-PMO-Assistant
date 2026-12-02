import json
import os
import sqlite3
from pathlib import Path

import streamlit as st
from groq import Groq

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_FILE = BASE_DIR / "database" / "pmo.db"
MODEL_ID = "openai/gpt-oss-20b"

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@600;700;800&display=swap');
.copilot-hero { background: linear-gradient(120deg,#14263D,#174F86 68%,#0D9488); padding: 1.5rem 1.8rem; border-radius: 18px; color: white; margin-bottom: 1.1rem; }
.copilot-hero h1 { font-family: Manrope,sans-serif; color:white; margin:0 0 .35rem 0; }
.copilot-hero p { color:#E6F1FA; margin:0; font-family:'DM Sans',sans-serif; }
div[data-testid="stChatMessage"] { border:1px solid #E2E8F0; border-radius:14px; }
</style>
<div class="copilot-hero"><h1>✨ AI PMO Copilot</h1>
<p>Ask portfolio questions and get answers grounded in project, schedule, risk, baseline-change and benefits records.</p></div>
""", unsafe_allow_html=True)


def get_api_key():
    try:
        return st.secrets.get("GROQ_API_KEY") or os.getenv("GROQ_API_KEY")
    except Exception:
        return os.getenv("GROQ_API_KEY")


def load_projects():
    with sqlite3.connect(DATABASE_FILE) as connection:
        connection.row_factory = sqlite3.Row
        return [dict(row) for row in connection.execute(
            "SELECT * FROM projects ORDER BY project_name"
        )]


def load_evidence(project_id=None):
    with sqlite3.connect(DATABASE_FILE) as connection:
        connection.row_factory = sqlite3.Row
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS project_baseline_changes (
                change_id TEXT PRIMARY KEY, project_id TEXT NOT NULL,
                prior_baseline_finish TEXT, new_baseline_finish TEXT NOT NULL,
                prior_forecast_finish TEXT, new_forecast_finish TEXT,
                change_reason TEXT NOT NULL, requested_by TEXT NOT NULL,
                approved_by TEXT,
                approval_status TEXT NOT NULL DEFAULT 'PROPOSED'
                    CHECK (approval_status IN ('PROPOSED','APPROVED','REJECTED')),
                recorded_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE
            );
            CREATE TABLE IF NOT EXISTS project_benefits (
                benefit_id TEXT PRIMARY KEY, project_id TEXT NOT NULL,
                benefit_name TEXT NOT NULL, measure_unit TEXT NOT NULL,
                baseline_value REAL NOT NULL, target_value REAL NOT NULL,
                actual_value REAL, benefit_owner TEXT, target_date TEXT,
                direction TEXT NOT NULL DEFAULT 'HIGHER' CHECK (direction IN ('HIGHER','LOWER')),
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE
            );
        """)
        if project_id:
            projects = connection.execute(
                "SELECT * FROM projects WHERE project_id=?", (project_id,)
            ).fetchall()
            milestones = connection.execute(
                "SELECT m.*,p.project_name FROM milestones m JOIN projects p USING(project_id) WHERE m.project_id=? ORDER BY m.forecast_date",
                (project_id,),
            ).fetchall()
            craaid = connection.execute(
                "SELECT r.*,p.project_name FROM raid r JOIN projects p USING(project_id) WHERE r.project_id=? ORDER BY r.due_date",
                (project_id,),
            ).fetchall()
            updates = connection.execute(
                "SELECT u.*,p.project_name FROM status_updates u JOIN projects p USING(project_id) WHERE u.project_id=? ORDER BY u.reporting_date DESC",
                (project_id,),
            ).fetchall()
            decisions = connection.execute(
                "SELECT d.*,p.project_name FROM decisions d JOIN projects p USING(project_id) WHERE d.project_id=? ORDER BY d.due_date",
                (project_id,),
            ).fetchall()
            dependencies = connection.execute(
                "SELECT d.*,s.project_name AS source_name,t.project_name AS dependent_name FROM dependencies d JOIN projects s ON s.project_id=d.source_project_id JOIN projects t ON t.project_id=d.dependent_project_id WHERE d.source_project_id=? OR d.dependent_project_id=?",
                (project_id, project_id),
            ).fetchall()
            benefits = connection.execute(
                "SELECT b.*,p.project_name FROM project_benefits b JOIN projects p USING(project_id) WHERE b.project_id=? ORDER BY b.benefit_name",
                (project_id,),
            ).fetchall()
            baseline_changes = connection.execute(
                "SELECT h.*,p.project_name FROM project_baseline_changes h JOIN projects p USING(project_id) WHERE h.project_id=? ORDER BY h.recorded_at DESC",
                (project_id,),
            ).fetchall()
        else:
            projects = connection.execute("SELECT * FROM projects ORDER BY project_name").fetchall()
            milestones = connection.execute(
                "SELECT m.*,p.project_name FROM milestones m JOIN projects p USING(project_id) ORDER BY m.forecast_date"
            ).fetchall()
            craaid = connection.execute(
                "SELECT r.*,p.project_name FROM raid r JOIN projects p USING(project_id) ORDER BY r.due_date"
            ).fetchall()
            updates = connection.execute(
                "SELECT u.*,p.project_name FROM status_updates u JOIN projects p USING(project_id) ORDER BY u.reporting_date DESC"
            ).fetchall()
            decisions = connection.execute(
                "SELECT d.*,p.project_name FROM decisions d JOIN projects p USING(project_id) ORDER BY d.due_date"
            ).fetchall()
            dependencies = connection.execute(
                "SELECT d.*,s.project_name AS source_name,t.project_name AS dependent_name FROM dependencies d JOIN projects s ON s.project_id=d.source_project_id JOIN projects t ON t.project_id=d.dependent_project_id"
            ).fetchall()
            benefits = connection.execute(
                "SELECT b.*,p.project_name FROM project_benefits b JOIN projects p USING(project_id) ORDER BY p.project_name,b.benefit_name"
            ).fetchall()
            baseline_changes = connection.execute(
                "SELECT h.*,p.project_name FROM project_baseline_changes h JOIN projects p USING(project_id) ORDER BY h.recorded_at DESC"
            ).fetchall()

    evidence = []
    for rows, id_key, kind in (
        (projects, "project_id", "Project"),
        (milestones, "milestone_id", "Milestone"),
        (craaid, "raid_id", "CRAAID"),
        (updates, "update_id", "Status update"),
        (decisions, "decision_id", "Decision"),
        (dependencies, "dependency_id", "Cross-project dependency"),
        (benefits, "benefit_id", "Benefit measure"),
        (baseline_changes, "change_id", "Baseline change"),
    ):
        for result in rows:
            row = dict(result)
            evidence.append({"source": row[id_key], "type": kind, "data": row})
    return evidence


def answer_question(question, evidence):
    context = json.dumps(evidence, ensure_ascii=False, default=str)
    messages = [
        {"role": "system", "content": (
            "You are an AI PMO analyst. Use only the supplied PMO records. "
            "If they do not contain an answer, say so. Never invent facts, dates, owners, "
            "budgets or status. Be concise and cite key claims with exact source IDs in "
            "square brackets, for example [PRJ-001] or [RAID-001]."
        )},
        {"role": "user", "content": f"PMO records (JSON):\n{context}\n\nQuestion: {question}"},
    ]
    client = Groq(api_key=get_api_key())
    completion = client.chat.completions.create(
        model=MODEL_ID,
        messages=messages,
        max_completion_tokens=350,
        temperature=0.2,
    )
    return completion.choices[0].message.content.strip()


try:
    projects = load_projects()
except (sqlite3.Error, OSError) as error:
    st.error(f"The demo project database could not be loaded: {error}")
    st.stop()

if not projects:
    st.info("There are no project records to ask about yet.")
    st.stop()

options = {"Entire portfolio": None}
options.update({project["project_name"]: project["project_id"] for project in projects})
selected = st.selectbox("Focus", list(options.keys()))
selected_id = options[selected]
st.caption("AI answers use Groq’s hosted free tier. The selected PMO records and your question are sent to Groq to generate each answer. Free-tier rate limits apply.")

suggestions = [
    "Which projects need management attention, and why?",
    "What are the most urgent open risks, issues and decisions?",
    "Which outcomes are we tracking, and what approved baseline changes were made?",
]
columns = st.columns(3)
for index, prompt in enumerate(suggestions):
    if columns[index].button(prompt, use_container_width=True):
        st.session_state["copilot_question"] = prompt

question = st.chat_input("Ask about projects, budget, progress, milestones or CRAAID…")
question = st.session_state.pop("copilot_question", None) or question

if question:
    evidence = load_evidence(selected_id)
    with st.chat_message("user"):
        st.write(question)
    with st.chat_message("assistant", avatar="✨"):
        if not get_api_key():
            st.warning("AI setup is not finished. Add GROQ_API_KEY in Streamlit Community Cloud → App settings → Secrets.")
        else:
            with st.spinner("Reviewing project records…"):
                try:
                    response = answer_question(question, evidence)
                    st.markdown(response or "I couldn't form an answer from the available records.")
                except Exception as error:
                    st.error(f"The hosted model could not answer this time ({type(error).__name__}). Please try again in a moment.")
                    st.caption("The free inference tier has request limits. Please try again later if you have reached one.")
    with st.expander(f"Records available to the copilot ({len(evidence)})"):
        st.dataframe(
            [{"Source": row["source"], "Record type": row["type"], "Record details": json.dumps(row["data"], ensure_ascii=False, default=str)} for row in evidence],
            use_container_width=True,
            hide_index=True,
        )
else:
    st.info("Choose a suggested question or ask your own. The copilot uses the selected project’s records and shows the source records it received.")

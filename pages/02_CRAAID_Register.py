import sqlite3, uuid
from pathlib import Path
import pandas as pd
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_FILE = BASE_DIR / "database" / "pmo.db"
CATEGORIES = ["CHANGE_REQUEST", "RISK", "ASSUMPTION", "ACTION", "ISSUE", "DEPENDENCY"]
STATUSES = ["OPEN", "IN_PROGRESS", "CLOSED"]
SEVERITIES = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
APPROVALS = ["PENDING", "APPROVED", "REJECTED", "DEFERRED"]

st.markdown("""<style>
.craaid-table td { white-space: normal !important; overflow-wrap: anywhere !important; word-break: normal !important; vertical-align: top !important; }
.craaid-table th { white-space: normal !important; }
.craaid-table table { width: 100%; table-layout: fixed; }
</style>""", unsafe_allow_html=True)

def render_craaid_table(rows):
    frame = pd.DataFrame(rows)
    palette = {
        "LOW": ("#E7F6EC", "#176B35"), "MEDIUM": ("#FFF4D6", "#8A5300"),
        "HIGH": ("#FDE8E7", "#A3221B"), "CRITICAL": ("#6B1720", "#FFFFFF"),
        "OPEN": ("#FFF4D6", "#8A5300"), "IN_PROGRESS": ("#E8F1FB", "#174F86"),
        "CLOSED": ("#E7F6EC", "#176B35"), "PENDING": ("#FFF4D6", "#8A5300"),
        "APPROVED": ("#E7F6EC", "#176B35"), "REJECTED": ("#FDE8E7", "#A3221B"),
        "DEFERRED": ("#F1F5F9", "#475569"),
    }
    def style_value(value):
        key=str(value).upper().replace(" ","_")
        if key in palette:
            bg,fg=palette[key]
            return f"background-color:{bg};color:{fg};font-weight:700;white-space:normal;overflow-wrap:anywhere;"
        return "white-space:normal;overflow-wrap:anywhere;"
    styled=frame.style
    color_cols=[c for c in ("Priority","Status","Approval") if c in frame.columns]
    if color_cols: styled=styled.map(style_value,subset=color_cols)
    styled=styled.set_table_styles([
        {"selector":"th","props":[("background-color","#174F86"),("color","#FFFFFF"),("font-weight","700"),("padding","10px 12px"),("border","1px solid #D9E3EF"),("white-space","normal")]},
        {"selector":"td","props":[("padding","9px 12px"),("border-bottom","1px solid #E2E8F0"),("white-space","normal"),("overflow-wrap","anywhere"),("vertical-align","top")]},
        {"selector":"table","props":[("width","100%"),("table-layout","fixed")]},
    ],overwrite=False)
    st.markdown('<div class="craaid-table">',unsafe_allow_html=True)
    st.table(styled)
    st.markdown('</div>',unsafe_allow_html=True)

st.title("🧭 CRAAID Register")
st.caption("Change Requests · Risks · Assumptions · Action Items · Issues · Dependencies")
st.caption("Use the Portfolio Dashboard link in the sidebar to return to the portfolio view.")

with sqlite3.connect(DATABASE_FILE) as connection:
    projects = connection.execute("SELECT project_id, project_name FROM projects ORDER BY project_name").fetchall()
    entries = connection.execute("""SELECT r.raid_id,r.project_id,r.raid_type,r.description,r.severity,r.owner,r.due_date,r.status,r.mitigation,r.impact,r.approval_status,p.project_name FROM raid r JOIN projects p ON p.project_id=r.project_id ORDER BY CASE r.severity WHEN 'CRITICAL' THEN 1 WHEN 'HIGH' THEN 2 WHEN 'MEDIUM' THEN 3 ELSE 4 END,r.due_date""").fetchall()

m1,m2,m3=st.columns(3)
m1.metric("Total entries",len(entries))
m2.metric("Open / in progress",sum(r[7] != "CLOSED" for r in entries))
m3.metric("Pending change approvals",sum(r[2]=="CHANGE_REQUEST" and (r[10] or "PENDING")=="PENDING" for r in entries))
register_tab,update_tab,add_tab=st.tabs(["📋 Register","✏️ Update an item","＋ Add an item"])
with register_tab:
    f=st.columns(4)
    ft=f[0].selectbox("Category",["All"]+sorted({r[2] for r in entries}))
    fp=f[1].selectbox("Project",["All"]+sorted({r[11] for r in entries}))
    fo=f[2].selectbox("Owner",["All"]+sorted({r[5] or "Unassigned" for r in entries}))
    fs=f[3].selectbox("Status",["All"]+sorted({r[7] for r in entries}))
    q=st.text_input("Search",placeholder="Description, impact, owner…")
    visible=[r for r in entries if (ft=="All" or r[2]==ft) and (fp=="All" or r[11]==fp) and (fo=="All" or (r[5] or "Unassigned")==fo) and (fs=="All" or r[7]==fs) and (not q or q.casefold() in " ".join(str(v or "") for v in r).casefold())]
    rows=[{"ID":r[0],"Category":r[2].replace("CHANGE_REQUEST","CHANGE REQUEST").replace("ACTION","ACTION ITEM"),"Project":r[11],"Description":r[3],"Priority":r[4] or "—","Owner":r[5] or "—","Due":r[6] or "—","Status":r[7],"Impact":r[9] or "—","Approval":r[10] or "—"} for r in visible]
    if rows: render_craaid_table(rows)
    else: st.info("No entries match these filters.")
    st.caption(f"Showing {len(visible)} of {len(entries)} entries. Use the Update an item tab to edit a record.")
with update_tab:
    if not entries: st.info("No CRAAID items to update yet.")
    else:
        labels={f"{r[2].replace('_',' ').title()} · {r[3][:75]} [{r[0]}]":r for r in entries}
        selected=st.selectbox("Choose item",list(labels),key="update_entry_id")
        e=labels[selected]
        with st.form("update_craaid_form"):
            c1,c2=st.columns(2)
            status=c1.selectbox("Status",STATUSES,index=STATUSES.index(e[7]),key="upd_status")
            severity=c2.selectbox("Priority / severity",SEVERITIES,index=SEVERITIES.index(e[4] or "MEDIUM"),key="upd_severity")
            owner=st.text_input("Owner",e[5] or "",key="upd_owner")
            due=st.text_input("Due date (YYYY-MM-DD)",e[6] or "",key="upd_due")
            impact=st.text_area("Impact",e[9] or "",key="upd_impact")
            approval=st.selectbox("Change approval",APPROVALS,index=APPROVALS.index(e[10] or "PENDING"),key="upd_approval")
            response=st.text_area("Response / mitigation",e[8] or "",key="upd_response")
            if st.form_submit_button("Save changes",type="primary"):
                with sqlite3.connect(DATABASE_FILE) as connection:
                    connection.execute("UPDATE raid SET status=?,severity=?,owner=?,due_date=?,impact=?,approval_status=?,mitigation=? WHERE raid_id=?",(status,severity,owner.strip() or None,due.strip() or None,impact.strip() or None,approval if e[2]=="CHANGE_REQUEST" else None,response.strip() or None,e[0]))
                st.success("CRAAID item updated.")
                st.rerun()
with add_tab:
    project_map={name:pid for pid,name in projects}
    with st.form("add_craaid_form",clear_on_submit=True):
        left,right=st.columns(2)
        category=left.selectbox("Category",CATEGORIES,format_func=lambda x:x.replace("_"," ").title())
        project=left.selectbox("Project",list(project_map))
        description=left.text_area("Description",max_chars=1000)
        owner=left.text_input("Owner")
        severity=right.selectbox("Priority / severity",SEVERITIES)
        due=right.date_input("Due date")
        status=right.selectbox("Status",STATUSES)
        impact=right.text_area("Impact (required for change requests)",max_chars=1000)
        approval=right.selectbox("Approval",APPROVALS) if category=="CHANGE_REQUEST" else None
        response=right.text_area("Response / mitigation",max_chars=1000)
        if st.form_submit_button("＋ Save CRAAID item",type="primary"):
            if not description.strip(): st.error("Enter a description.")
            elif category=="CHANGE_REQUEST" and not impact.strip(): st.error("Enter the change impact.")
            else:
                with sqlite3.connect(DATABASE_FILE) as connection:
                    connection.execute("INSERT INTO raid (raid_id,project_id,raid_type,description,severity,owner,due_date,status,mitigation,impact,approval_status) VALUES (?,?,?,?,?,?,?,?,?,?,?)",(f"CRA-{uuid.uuid4().hex[:8].upper()}",project_map[project],category,description.strip(),severity,owner.strip() or None,due.isoformat(),status,response.strip() or None,impact.strip() or None,approval))
                st.success("CRAAID item added.")
                st.rerun()

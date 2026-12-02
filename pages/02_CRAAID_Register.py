import sqlite3, uuid
from datetime import date
from pathlib import Path
import pandas as pd
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_FILE = BASE_DIR / "database" / "pmo.db"
CATEGORIES = ["CHANGE_REQUEST", "RISK", "ASSUMPTION", "ACTION", "ISSUE", "DEPENDENCY"]
STATUSES = ["OPEN", "IN_PROGRESS", "CLOSED"]
SEVERITIES = ["LOW", "MEDIUM", "HIGH", "CRITICAL"]
APPROVALS = ["PENDING", "APPROVED", "REJECTED", "DEFERRED"]
RISK_TRENDS = ["NEW", "INCREASING", "STABLE", "DECREASING"]


def ensure_risk_columns(connection):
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


def risk_band(score):
    return "CRITICAL" if score >= 15 else "HIGH" if score >= 10 else "MODERATE" if score >= 5 else "LOW"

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
        "MODERATE": ("#FFF4D6", "#8A5300"), "INCREASING": ("#FDE8E7", "#A3221B"),
        "DECREASING": ("#E7F6EC", "#176B35"), "STABLE": ("#E8F1FB", "#174F86"),
        "OPEN": ("#FFF4D6", "#8A5300"), "IN_PROGRESS": ("#E8F1FB", "#174F86"),
        "CLOSED": ("#E7F6EC", "#176B35"), "PENDING": ("#FFF4D6", "#8A5300"),
        "APPROVED": ("#E7F6EC", "#176B35"), "REJECTED": ("#FDE8E7", "#A3221B"),
        "DEFERRED": ("#F1F5F9", "#475569"),
    }
    def style_value(value):
        key=str(value).upper().replace(" ","_")
        match = next((token for token in ("CRITICAL", "HIGH", "MODERATE", "LOW", "DECREASING", "STABLE", "INCREASING") if token in key), key)
        if match in palette:
            bg,fg=palette[match]
            return f"background-color:{bg};color:{fg};font-weight:700;white-space:normal;overflow-wrap:anywhere;"
        return "white-space:normal;overflow-wrap:anywhere;"
    styled=frame.style
    color_cols=[c for c in ("Priority","Residual","Trend","Status","Approval") if c in frame.columns]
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
    ensure_risk_columns(connection)
    projects = connection.execute("SELECT project_id, project_name FROM projects ORDER BY project_name").fetchall()
    entries = connection.execute("""SELECT r.raid_id,r.project_id,r.raid_type,r.description,r.severity,r.owner,r.due_date,r.status,r.mitigation,r.impact,r.approval_status,p.project_name,r.probability,r.impact_rating,r.residual_probability,r.residual_impact_rating,r.risk_trend,r.cost_impact,r.schedule_impact_days,r.next_review_date FROM raid r JOIN projects p ON p.project_id=r.project_id ORDER BY CASE r.severity WHEN 'CRITICAL' THEN 1 WHEN 'HIGH' THEN 2 WHEN 'MEDIUM' THEN 3 ELSE 4 END,r.due_date""").fetchall()

m1,m2,m3=st.columns(3)
m1.metric("Total entries",len(entries))
m2.metric("Open / in progress",sum(r[7] != "CLOSED" for r in entries))
m3.metric("Pending change approvals",sum(r[2]=="CHANGE_REQUEST" and (r[10] or "PENDING")=="PENDING" for r in entries))
st.caption("Risk exposure is calculated as probability × impact on a 1–5 scale. Rating bands: 1–4 Low · 5–9 Moderate · 10–14 High · 15–25 Critical. Residual ratings reflect exposure after response actions.")
register_tab,update_tab,add_tab=st.tabs(["📋 Register","✏️ Update an item","＋ Add an item"])
with register_tab:
    f=st.columns(4)
    ft=f[0].selectbox("Category",["All"]+sorted({r[2] for r in entries}))
    fp=f[1].selectbox("Project",["All"]+sorted({r[11] for r in entries}))
    fo=f[2].selectbox("Owner",["All"]+sorted({r[5] or "Unassigned" for r in entries}))
    fs=f[3].selectbox("Status",["All"]+sorted({r[7] for r in entries}))
    q=st.text_input("Search",placeholder="Description, impact, owner…")
    visible=[r for r in entries if (ft=="All" or r[2]==ft) and (fp=="All" or r[11]==fp) and (fo=="All" or (r[5] or "Unassigned")==fo) and (fs=="All" or r[7]==fs) and (not q or q.casefold() in " ".join(str(v or "") for v in r).casefold())]
    rows=[]
    for r in visible:
        score = r[12]*r[13] if r[2]=="RISK" and r[12] is not None and r[13] is not None else None
        residual = r[14]*r[15] if r[2]=="RISK" and r[14] is not None and r[15] is not None else None
        rows.append({"ID":r[0],"Category":r[2].replace("CHANGE_REQUEST","CHANGE REQUEST").replace("ACTION","ACTION ITEM"),"Project":r[11],"Description":r[3],"Priority":f"{score} · {risk_band(score)}" if score is not None else ("Needs rating" if r[2]=="RISK" else r[4] or "—"),"Residual":f"{residual} · {risk_band(residual)}" if residual is not None else ("Not assessed" if r[2]=="RISK" else "—"),"Trend":(r[16] or "—").replace("_"," ") if r[2]=="RISK" else "—","Next review":(r[19] or "—") if r[2]=="RISK" else "—","Owner":r[5] or "—","Due":r[6] or "—","Status":r[7],"Impact":r[9] or "—","Cost impact":f"${r[17]:,.0f}" if r[17] is not None else "—","Schedule impact":f"{r[18]:+d}d" if r[18] is not None else "—","Approval":r[10] or "—"})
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
            if e[2] == "RISK":
                st.markdown("**Risk assessment · 1 = very low, 5 = very high**")
                p1,p2=st.columns(2)
                probability=p1.selectbox("Inherent probability",[None,1,2,3,4,5],index=[None,1,2,3,4,5].index(e[12]),format_func=lambda x:"Not assessed" if x is None else str(x),key="upd_probability")
                impact_rating=p2.selectbox("Inherent impact",[None,1,2,3,4,5],index=[None,1,2,3,4,5].index(e[13]),format_func=lambda x:"Not assessed" if x is None else str(x),key="upd_impact_rating")
                p3,p4=st.columns(2)
                residual_probability=p3.selectbox("Residual probability",[None,1,2,3,4,5],index=[None,1,2,3,4,5].index(e[14]),format_func=lambda x:"Not assessed" if x is None else str(x),key="upd_residual_probability")
                residual_impact=p4.selectbox("Residual impact",[None,1,2,3,4,5],index=[None,1,2,3,4,5].index(e[15]),format_func=lambda x:"Not assessed" if x is None else str(x),key="upd_residual_impact")
                risk_trend=st.selectbox("Risk trend",[None]+RISK_TRENDS,index=([None]+RISK_TRENDS).index(e[16]),format_func=lambda x:"Not set" if x is None else x.title(),key="upd_risk_trend")
                next_review=st.date_input("Next review date",value=date.fromisoformat(e[19]) if e[19] else date.today(),key="upd_review_date")
            elif e[2] == "CHANGE_REQUEST":
                ci1,ci2=st.columns(2)
                cost_impact=ci1.number_input("Estimated cost impact ($)",value=float(e[17] or 0),step=10000.0,key="upd_cr_cost")
                schedule_impact=ci2.number_input("Schedule impact (days)",value=int(e[18] or 0),step=1,key="upd_cr_days")
            response=st.text_area("Response / mitigation",e[8] or "",key="upd_response")
            if st.form_submit_button("Save changes",type="primary"):
                with sqlite3.connect(DATABASE_FILE) as connection:
                    ensure_risk_columns(connection)
                    connection.execute("UPDATE raid SET status=?,severity=?,owner=?,due_date=?,impact=?,approval_status=?,mitigation=?,probability=?,impact_rating=?,residual_probability=?,residual_impact_rating=?,risk_trend=?,cost_impact=?,schedule_impact_days=?,next_review_date=? WHERE raid_id=?",(status,severity,owner.strip() or None,due.strip() or None,impact.strip() or None,approval if e[2]=="CHANGE_REQUEST" else None,response.strip() or None,probability if e[2]=="RISK" else None,impact_rating if e[2]=="RISK" else None,residual_probability if e[2]=="RISK" else None,residual_impact if e[2]=="RISK" else None,risk_trend if e[2]=="RISK" else None,cost_impact if e[2]=="CHANGE_REQUEST" else None,schedule_impact if e[2]=="CHANGE_REQUEST" else None,next_review.isoformat() if e[2]=="RISK" else None,e[0]))
                st.cache_data.clear()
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
        if category == "CHANGE_REQUEST":
            ci1,ci2=st.columns(2)
            cost_impact=ci1.number_input("Estimated cost impact ($)",min_value=0.0,step=10000.0,key="new_cr_cost")
            schedule_impact=ci2.number_input("Schedule impact (days)",min_value=-365,max_value=365,step=1,key="new_cr_days")
        if category == "RISK":
            st.markdown("**Risk assessment · 1 = very low, 5 = very high**")
            rp1,rp2=st.columns(2)
            probability=rp1.selectbox("Probability",[1,2,3,4,5],index=2,key="new_probability")
            impact_rating=rp2.selectbox("Impact rating",[1,2,3,4,5],index=2,key="new_impact_rating")
            rr1,rr2=st.columns(2)
            residual_probability=rr1.selectbox("Residual probability after response",[None,1,2,3,4,5],index=0,format_func=lambda x:"Not assessed" if x is None else str(x),key="new_residual_probability")
            residual_impact=rr2.selectbox("Residual impact after response",[None,1,2,3,4,5],index=0,format_func=lambda x:"Not assessed" if x is None else str(x),key="new_residual_impact")
            risk_trend=st.selectbox("Risk trend",RISK_TRENDS,index=0,key="new_risk_trend")
            next_review=st.date_input("Next review date",key="new_review_date")
        approval=right.selectbox("Approval",APPROVALS) if category=="CHANGE_REQUEST" else None
        response=right.text_area("Response / mitigation",max_chars=1000)
        if st.form_submit_button("＋ Save CRAAID item",type="primary"):
            if not description.strip(): st.error("Enter a description.")
            elif category=="CHANGE_REQUEST" and not impact.strip(): st.error("Enter the change impact.")
            else:
                with sqlite3.connect(DATABASE_FILE) as connection:
                    ensure_risk_columns(connection)
                    connection.execute("INSERT INTO raid (raid_id,project_id,raid_type,description,severity,owner,due_date,status,mitigation,impact,approval_status,probability,impact_rating,residual_probability,residual_impact_rating,risk_trend,cost_impact,schedule_impact_days,next_review_date) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",(f"CRA-{uuid.uuid4().hex[:8].upper()}",project_map[project],category,description.strip(),severity,owner.strip() or None,due.isoformat(),status,response.strip() or None,impact.strip() or None,approval,probability if category=="RISK" else None,impact_rating if category=="RISK" else None,residual_probability if category=="RISK" else None,residual_impact if category=="RISK" else None,risk_trend if category=="RISK" else None,cost_impact if category=="CHANGE_REQUEST" else None,schedule_impact if category=="CHANGE_REQUEST" else None,next_review.isoformat() if category=="RISK" else None))
                st.cache_data.clear()
                st.success("CRAAID item added.")
                st.rerun()

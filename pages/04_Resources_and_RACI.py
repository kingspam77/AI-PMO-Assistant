import sqlite3
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent.parent
DB = BASE_DIR / "database" / "pmo.db"
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))
from database.resource_bootstrap import ensure_resource_model


ensure_resource_model(DB)

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@600;700;800&display=swap');
.stApp{background:#F5F8FC;color:#14263D;font-family:'DM Sans',sans-serif}
h1,h2,h3{font-family:'Manrope',sans-serif!important;color:#14263D!important;letter-spacing:-.025em}
h1{font-size:2.65rem!important;font-weight:800!important;text-align:center;margin:.2rem auto .4rem!important}
[data-testid="stMetric"]{background:#fff;border:1px solid #DCE6F0;border-radius:15px;padding:17px 19px;min-height:110px;box-shadow:0 4px 14px #14263d0a}
[data-testid="stMetricLabel"]{color:#64748B;font-weight:600}[data-testid="stMetricValue"]{color:#14263D;font-family:'Manrope',sans-serif;font-weight:800}
[data-testid="stDataFrame"]{border:1px solid #DCE6F0;border-radius:12px;overflow:hidden}
[data-testid="stDataFrame"] [role="columnheader"]{background:#174F86!important;color:#fff!important;font-weight:700!important}
.hero{text-align:center;color:#64748B;margin:0 auto 1.15rem;font-size:1rem}
.note{background:#EAF3FF;border:1px solid #C8DCF7;border-left:5px solid #3478C8;border-radius:12px;padding:13px 16px;color:#29415F;margin:.5rem 0 1rem}
</style>
""",unsafe_allow_html=True)
st.title("Resource & Accountability Plan")
st.markdown('<div class="hero">Portfolio demand, team capacity and clear decision ownership</div>',unsafe_allow_html=True)
st.markdown('<div class="note"><strong>Demo planning data.</strong> People, available hours and forward demand are fictional examples for showcasing portfolio resource planning.</div>',unsafe_allow_html=True)

with sqlite3.connect(DB) as con:
    projects=pd.read_sql_query("SELECT project_id,project_name,start_date,target_date FROM projects ORDER BY project_name",con)
    people=pd.read_sql_query("SELECT resource_id,display_name,role_title,team,location,skills,weekly_capacity_hours FROM resources ORDER BY role_title,display_name",con)
    capacity=pd.read_sql_query("SELECT * FROM resource_capacity",con)
    allocation=pd.read_sql_query("SELECT * FROM resource_allocations",con)
    demand=pd.read_sql_query("SELECT * FROM role_demand",con)
    raci=pd.read_sql_query("SELECT a.project_id,a.work_package,a.resource_id,a.responsibility,r.display_name,r.role_title FROM raci_entries a JOIN resources r USING(resource_id)",con)

if projects.empty:
    st.error("Add projects before using resource planning.")
    st.stop()
project_map=dict(zip(projects.project_name,projects.project_id))
project_choice=st.selectbox("Project",["Portfolio view",*project_map.keys()])
pid=project_map.get(project_choice)
periods=sorted(capacity.period_start.unique())
default=periods.index("2027-01-01") if "2027-01-01" in periods else 0
period=st.selectbox("Planning month",periods,index=default,format_func=lambda x:pd.Timestamp(x).strftime("%B %Y"))

pdemand=demand[demand.period_start==period]
palloc=allocation[allocation.period_start==period]
if pid:
    pdemand=pdemand[pdemand.project_id==pid]
    palloc=palloc[palloc.project_id==pid]
pcap=capacity[capacity.period_start==period].merge(people,on="resource_id",how="left")
role_assigned=palloc.merge(people[["resource_id","role_title"]],on="resource_id").groupby("role_title",as_index=False).allocated_hours.sum()
role_capacity=pcap.groupby("role_title",as_index=False).available_hours.sum()
summary=pdemand.groupby("role_title",as_index=False).demand_hours.sum().merge(role_assigned,on="role_title",how="left").merge(role_capacity,on="role_title",how="left").fillna(0)
summary["uncovered_hours"]=summary.demand_hours-summary.allocated_hours
summary["coverage"]=((summary.allocated_hours/summary.demand_hours.replace(0,pd.NA))*100).fillna(0).round()
praci=raci if pid is None else raci[raci.project_id==pid]
checks=[]
for _,g in praci.groupby(["project_id","work_package"]):
    c=g.responsibility.tolist()
    checks.append(c.count("A")==1 and "R" in c)
raci_pct=round(sum(checks)/len(checks)*100) if checks else 0
demand_total=float(pdemand.demand_hours.sum())
assigned_total=float(palloc.allocated_hours.sum())
uncovered=max(0,demand_total-assigned_total)

m=st.columns(4)
m[0].metric("Role demand",f"{demand_total:,.0f} h","Forecast effort")
m[1].metric("Named assignments",f"{assigned_total:,.0f} h",f"{assigned_total/demand_total*100 if demand_total else 0:.0f}% demand covered")
m[2].metric("Uncovered demand",f"{uncovered:,.0f} h","Demand less assigned")
m[3].metric("RACI clarity",f"{raci_pct}%",f"{sum(checks)} of {len(checks)} work packages complete")

tab_capacity,tab_raci,tab_people=st.tabs(["📊 Demand & capacity","🧭 RACI matrix","👥 People & skills"])
with tab_capacity:
    st.subheader("Role demand vs available capacity")
    st.caption("Time-phased hours expose demand, named assignments, available role capacity and remaining coverage gap.")
    if summary.empty:
        st.info("No forecast role demand for this project and month.")
    else:
        display=summary.rename(columns={"role_title":"Role","demand_hours":"Demand (h)","allocated_hours":"Assigned (h)","available_hours":"Available capacity (h)","uncovered_hours":"Uncovered (h)","coverage":"Coverage"})
        st.dataframe(display[["Role","Demand (h)","Assigned (h)","Available capacity (h)","Uncovered (h)","Coverage"]],hide_index=True,use_container_width=True,column_config={"Coverage":st.column_config.ProgressColumn("Coverage",min_value=0,max_value=100,format="%d%%"),"Uncovered (h)":st.column_config.NumberColumn(format="%.0f h")})
        st.bar_chart(display.set_index("Role")[["Demand (h)","Assigned (h)","Available capacity (h)"]],color=["#3478C8","#0D9488","#A8B8CC"],height=300)
    st.subheader("Individual allocation & availability")
    alloc_person=palloc.groupby("resource_id",as_index=False).allocated_hours.sum()
    individual=pcap.merge(alloc_person,on="resource_id",how="left").fillna({"allocated_hours":0})
    individual["utilization"]=(individual.allocated_hours/individual.available_hours.replace(0,pd.NA)*100).fillna(0).round()
    individual["signal"]=individual.apply(lambda r:"Over capacity" if r.allocated_hours>r.available_hours else "Available",axis=1)
    people_table=individual[["display_name","role_title","team","available_hours","allocated_hours","utilization","signal"]].rename(columns={"display_name":"Resource","role_title":"Role","team":"Team","available_hours":"Available (h)","allocated_hours":"Assigned (h)","utilization":"Utilization","signal":"Capacity signal"})
    st.dataframe(people_table,hide_index=True,use_container_width=True,column_config={"Utilization":st.column_config.ProgressColumn("Utilization",min_value=0,max_value=120,format="%d%%"),"Available (h)":st.column_config.NumberColumn(format="%.0f h"),"Assigned (h)":st.column_config.NumberColumn(format="%.0f h")})
    too_busy=int((individual.allocated_hours>individual.available_hours).sum())
    if too_busy: st.warning(f"{too_busy} resource(s) exceed available hours for this month. Review the assignment mix before committing the plan.")
    st.caption("Coverage = named assigned hours ÷ forecast role demand. Utilization = assigned hours ÷ available hours. Uncovered demand = demand − assignments. These are planning indicators, not universal targets; tune capacity calendars and thresholds to local policy.")

with tab_raci:
    st.subheader("Responsibility assignment matrix")
    st.caption("A work package should have exactly one Accountable owner and at least one Responsible role.")
    if praci.empty:
        st.info("No RACI entries are available.")
    else:
        wide=praci.pivot_table(index=["project_id","work_package"],columns="display_name",values="responsibility",aggfunc="first",fill_value="")
        names=projects.set_index("project_id").project_name.to_dict()
        wide.index=wide.index.set_levels(wide.index.levels[0].map(names),level=0)
        wide.index.names=["Project","Work package"]
        palette={"A":"background-color:#DDD3FA;color:#5836A3;font-weight:800","R":"background-color:#DCEBFA;color:#174F86;font-weight:800","C":"background-color:#FFF0CF;color:#8A5A00;font-weight:700","I":"background-color:#E9EEF4;color:#526274;font-weight:700"}
        st.dataframe(wide.style.map(lambda v:palette.get(v,"")),use_container_width=True,height=min(560,130+len(wide)*42))
        st.markdown("**A** Accountable　 **R** Responsible　 **C** Consulted　 **I** Informed")
        validation=[]
        for (project_id,package),group in praci.groupby(["project_id","work_package"]):
            codes=group.responsibility.tolist()
            status="Complete" if codes.count("A")==1 and "R" in codes else ("Needs one Accountable" if codes.count("A")!=1 else "Needs a Responsible")
            validation.append({"Project":names.get(project_id,project_id),"Work package":package,"Accountable":codes.count("A"),"Responsible":codes.count("R"),"RACI check":status})
        st.dataframe(pd.DataFrame(validation),hide_index=True,use_container_width=True)

with tab_people:
    st.subheader("Resource directory")
    st.caption("Illustrative demo profiles. Weekly hours are nominal capacity before leave and other non-project commitments.")
    st.dataframe(people[["display_name","role_title","team","location","skills","weekly_capacity_hours"]].rename(columns={"display_name":"Resource","role_title":"Role","team":"Team","location":"Location","skills":"Skills","weekly_capacity_hours":"Weekly capacity (h)"}),hide_index=True,use_container_width=True)
    st.subheader("Portfolio capacity outlook")
    outlook=demand.groupby("period_start",as_index=False).demand_hours.sum().merge(capacity.groupby("period_start",as_index=False).available_hours.sum(),on="period_start",how="left")
    outlook=outlook.rename(columns={"period_start":"Month","demand_hours":"Forecast demand (h)","available_hours":"Listed capacity (h)"}).set_index("Month")
    st.area_chart(outlook,color=["#3478C8","#0D9488"],height=260)
    st.caption("Listed capacity is the demo team planning envelope; forecast demand is the sum of portfolio role estimates.")

st.divider()
st.caption("Metric design reflects PMI portfolio demand-versus-capacity and skill planning practices, plus U.S. GAO guidance to load schedules with resources and use that view to surface resource conflicts. All example people and hours are synthetic.")

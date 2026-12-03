import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent.parent
DB = BASE_DIR / "database" / "pmo.db"


def ensure_model():
    """Add resource planning tables and one clearly fictional demo dataset."""
    with sqlite3.connect(DB) as con:
        con.execute("PRAGMA foreign_keys=ON")
        con.executescript("""
        CREATE TABLE IF NOT EXISTS resources (
            resource_id TEXT PRIMARY KEY, display_name TEXT NOT NULL,
            role_title TEXT NOT NULL, team TEXT, location TEXT, skills TEXT,
            weekly_capacity_hours REAL NOT NULL DEFAULT 40,
            is_demo INTEGER NOT NULL DEFAULT 1 CHECK(is_demo IN (0,1))
        );
        CREATE TABLE IF NOT EXISTS resource_capacity (
            resource_id TEXT NOT NULL, period_start TEXT NOT NULL,
            available_hours REAL NOT NULL CHECK(available_hours>=0),
            leave_hours REAL NOT NULL DEFAULT 0 CHECK(leave_hours>=0),
            PRIMARY KEY(resource_id,period_start),
            FOREIGN KEY(resource_id) REFERENCES resources(resource_id) ON DELETE CASCADE
        );
        CREATE TABLE IF NOT EXISTS resource_allocations (
            allocation_id TEXT PRIMARY KEY, resource_id TEXT NOT NULL,
            project_id TEXT NOT NULL, period_start TEXT NOT NULL,
            allocated_hours REAL NOT NULL CHECK(allocated_hours>=0),
            FOREIGN KEY(resource_id) REFERENCES resources(resource_id) ON DELETE CASCADE,
            FOREIGN KEY(project_id) REFERENCES projects(project_id) ON DELETE CASCADE,
            UNIQUE(resource_id,project_id,period_start)
        );
        CREATE TABLE IF NOT EXISTS role_demand (
            demand_id TEXT PRIMARY KEY, project_id TEXT NOT NULL,
            period_start TEXT NOT NULL, role_title TEXT NOT NULL,
            demand_hours REAL NOT NULL CHECK(demand_hours>=0),
            FOREIGN KEY(project_id) REFERENCES projects(project_id) ON DELETE CASCADE,
            UNIQUE(project_id,period_start,role_title)
        );
        CREATE TABLE IF NOT EXISTS raci_entries (
            raci_id TEXT PRIMARY KEY, project_id TEXT NOT NULL,
            work_package TEXT NOT NULL, resource_id TEXT NOT NULL,
            responsibility TEXT NOT NULL CHECK(responsibility IN ('R','A','C','I')),
            UNIQUE(project_id,work_package,resource_id),
            FOREIGN KEY(project_id) REFERENCES projects(project_id) ON DELETE CASCADE,
            FOREIGN KEY(resource_id) REFERENCES resources(resource_id) ON DELETE CASCADE
        );
        CREATE INDEX IF NOT EXISTS idx_resource_allocations_period ON resource_allocations(period_start,project_id);
        CREATE INDEX IF NOT EXISTS idx_role_demand_period ON role_demand(period_start,project_id);
        CREATE INDEX IF NOT EXISTS idx_raci_project ON raci_entries(project_id,work_package);
        """)
        if con.execute("SELECT COUNT(*) FROM resources").fetchone()[0]:
            return
        people = [
            ("RES-001","Maya Patel","Executive Sponsor","Retail Banking","New York","Investment decisions; customer strategy",4),
            ("RES-002","Alex Chen","Project Manager","Retail Banking","New York","Delivery governance; vendor management; planning",40),
            ("RES-003","Daniel Brooks","Product Owner","Data & Analytics","Chicago","Data products; prioritization; controls",40),
            ("RES-004","Nina Kapoor","Business Analyst","Transformation","Toronto","Journey design; requirements; process mapping",40),
            ("RES-005","Samira Khan","Solution Architect","Enterprise Architecture","London","API architecture; cloud; security patterns",40),
            ("RES-006","Priya Shah","Project Manager","Technology","Bengaluru","Delivery governance; data platform; stakeholder alignment",40),
            ("RES-007","Noah Singh","Data Engineer","Technology","Bengaluru","SQL; ETL; data observability",40),
            ("RES-008","Arjun Mehta","QA & Test Lead","Quality Engineering","Bengaluru","Test strategy; automation; release assurance",40),
            ("RES-009","Jordan Lee","Project Manager","Payments","Singapore","Delivery governance; resilience; controls",40),
            ("RES-010","Evan Brooks","Site Reliability Engineer","Platform Operations","London","SRE; monitoring; incident response",40),
            ("RES-011","Olivia Grant","Executive Sponsor","Payments","New York","Payments strategy; risk appetite",4),
            ("RES-012","Grace Kim","Change & Adoption Lead","Transformation","Toronto","Stakeholder readiness; communications; training",40),
            ("RES-013","Kabir Rao","Data Engineering Lead","Technology","Bengaluru","Data platforms; pipelines; data quality",40),
            ("RES-014","Taylor Morgan","Resilience Lead","Payments","Singapore","Disaster recovery; resilience testing; controls",40),
        ]
        con.executemany("INSERT INTO resources VALUES (?,?,?,?,?,?,?,1)", people)
        months = pd.date_range("2026-12-01","2027-12-01",freq="MS")
        capacity = [(p[0],m.strftime("%Y-%m-%d"),(16 if p[0] in ("RES-001","RES-011") else 160)-(8 if m.month in (1,7) and p[0] not in ("RES-001","RES-011") else 0),8 if m.month in (1,7) and p[0] not in ("RES-001","RES-011") else 0) for p in people for m in months]
        con.executemany("INSERT INTO resource_capacity VALUES (?,?,?,?)",capacity)
        profiles = {
            "PRJ-001":[("Project Manager",24,"RES-002"),("Product Owner",32,"RES-003"),("Business Analyst",72,"RES-004"),("Solution Architect",28,"RES-005"),("Data Engineer",200,"RES-007"),("QA & Test Lead",72,"RES-008"),("Change & Adoption Lead",48,"RES-012"),("Executive Sponsor",8,"RES-001")],
            "PRJ-002":[("Project Manager",20,"RES-006"),("Product Owner",40,"RES-003"),("Business Analyst",40,"RES-004"),("Solution Architect",24,"RES-005"),("Data Engineering Lead",100,"RES-013"),("Data Engineer",120,"RES-007"),("QA & Test Lead",40,"RES-008")],
            "PRJ-003":[("Project Manager",28,"RES-009"),("Solution Architect",24,"RES-005"),("QA & Test Lead",88,"RES-008"),("Resilience Lead",96,"RES-014"),("Site Reliability Engineer",128,"RES-010"),("Change & Adoption Lead",24,"RES-012"),("Executive Sponsor",8,"RES-011")],
        }
        project_dates = dict(con.execute("SELECT project_id,target_date FROM projects"))
        demands, allocations = [], []
        for pid, profile in profiles.items():
            if pid not in project_dates:
                continue
            final_month = pd.Timestamp(project_dates[pid]).to_period("M")
            for month in months:
                if month.to_period("M") > final_month or (pid=="PRJ-002" and month.strftime("%Y-%m")!="2026-12"):
                    continue
                period=month.strftime("%Y-%m-%d")
                for i,(role,hours,rid) in enumerate(profile,1):
                    key=f"{pid}-{month:%Y%m}-{i}"
                    demands.append((f"DEM-{key}",pid,period,role,hours))
                    assigned=round(hours*.82) if role in ("Data Engineer","Site Reliability Engineer") else hours
                    allocations.append((f"ALC-{key}",rid,pid,period,assigned))
        con.executemany("INSERT INTO role_demand VALUES (?,?,?,?,?)",demands)
        con.executemany("INSERT INTO resource_allocations VALUES (?,?,?,?,?)",allocations)
        work = {
            "PRJ-001":[("Customer journey & requirements",{"RES-004":"R","RES-002":"A","RES-003":"C","RES-001":"I"}),("Target architecture & controls",{"RES-005":"R","RES-002":"A","RES-007":"C","RES-001":"I"}),("Identity vendor integration",{"RES-007":"R","RES-002":"A","RES-005":"C","RES-008":"C","RES-001":"I"}),("Pilot testing & assurance",{"RES-008":"R","RES-002":"A","RES-003":"C","RES-004":"C","RES-001":"I"}),("Pilot readiness & adoption",{"RES-012":"R","RES-002":"A","RES-003":"C","RES-001":"I"}),("Funding & scope decisions",{"RES-002":"R","RES-001":"A","RES-003":"C","RES-012":"I"})],
            "PRJ-002":[("Data product priorities",{"RES-003":"R","RES-006":"A","RES-004":"C","RES-002":"I"}),("Platform architecture",{"RES-005":"R","RES-013":"A","RES-007":"C","RES-003":"I"}),("Domain migration & quality",{"RES-007":"R","RES-013":"A","RES-008":"C","RES-003":"I"}),("Migration test & acceptance",{"RES-008":"R","RES-003":"A","RES-013":"C","RES-004":"C"}),("Operational handover",{"RES-013":"R","RES-006":"A","RES-010":"C","RES-003":"I"})],
            "PRJ-003":[("Resilience requirements",{"RES-014":"R","RES-009":"A","RES-011":"C","RES-010":"C"}),("Network & recovery architecture",{"RES-005":"R","RES-009":"A","RES-010":"C","RES-011":"I"}),("Resilience test execution",{"RES-010":"R","RES-009":"A","RES-008":"C","RES-002":"I"}),("Production cutover readiness",{"RES-008":"R","RES-009":"A","RES-014":"C","RES-010":"C","RES-011":"I"}),("Funding & risk decisions",{"RES-009":"R","RES-011":"A","RES-014":"C","RES-010":"I"})],
        }
        entries=[]
        for pid,packages in work.items():
            for i,(label,assignments) in enumerate(packages,1):
                entries.extend((f"RACI-{pid}-{i}-{rid}",pid,label,rid,code) for rid,code in assignments.items())
        con.executemany("INSERT INTO raci_entries VALUES (?,?,?,?,?)",entries)


ensure_model()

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

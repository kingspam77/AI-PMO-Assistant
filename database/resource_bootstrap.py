import sqlite3

import pandas as pd


def ensure_resource_model(database_file):
    """Add resource planning tables and one clearly fictional demo dataset."""
    with sqlite3.connect(database_file) as con:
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

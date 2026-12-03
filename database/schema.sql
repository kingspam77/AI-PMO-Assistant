
PRAGMA foreign_keys = ON;

-- 1. PROJECTS
CREATE TABLE IF NOT EXISTS projects (
    project_id TEXT PRIMARY KEY,
    project_name TEXT NOT NULL,
    business_unit TEXT,
    sponsor TEXT,
    project_manager TEXT,
    approved_budget REAL NOT NULL DEFAULT 0,
    actual_spend REAL NOT NULL DEFAULT 0,
    planned_progress REAL NOT NULL DEFAULT 0,
    actual_progress REAL NOT NULL DEFAULT 0,
    health_status TEXT NOT NULL DEFAULT 'AMBER'
        CHECK (health_status IN ('GREEN', 'AMBER', 'RED')),
    start_date TEXT,
    target_date TEXT,
    forecast_finish TEXT,
    last_updated TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
);

-- 2. MILESTONES
CREATE TABLE IF NOT EXISTS milestones (
    milestone_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    milestone_name TEXT NOT NULL,
    baseline_date TEXT,
    forecast_date TEXT,
    actual_date TEXT,
    completion REAL NOT NULL DEFAULT 0
        CHECK (completion BETWEEN 0 AND 100),
    status TEXT NOT NULL DEFAULT 'NOT_STARTED'
        CHECK (status IN (
            'NOT_STARTED', 'IN_PROGRESS',
            'COMPLETED', 'DELAYED'
        )),
    FOREIGN KEY (project_id)
        REFERENCES projects(project_id)
        ON DELETE CASCADE
);

-- 3. RAID REGISTER
CREATE TABLE IF NOT EXISTS raid (
    raid_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    raid_type TEXT NOT NULL
        CHECK (raid_type IN (
            'CHANGE_REQUEST', 'RISK', 'ASSUMPTION', 'ACTION', 'ISSUE', 'DEPENDENCY'
        )),
    description TEXT NOT NULL,
    severity TEXT
        CHECK (severity IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL')),
    owner TEXT,
    due_date TEXT,
    status TEXT NOT NULL DEFAULT 'OPEN'
        CHECK (status IN ('OPEN', 'IN_PROGRESS', 'CLOSED')),
    mitigation TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
    impact TEXT,
    approval_status TEXT CHECK (approval_status IN ('PENDING', 'APPROVED', 'REJECTED', 'DEFERRED')),
    probability INTEGER CHECK (probability BETWEEN 1 AND 5),
    impact_rating INTEGER CHECK (impact_rating BETWEEN 1 AND 5),
    residual_probability INTEGER CHECK (residual_probability BETWEEN 1 AND 5),
    residual_impact_rating INTEGER CHECK (residual_impact_rating BETWEEN 1 AND 5),
    risk_trend TEXT CHECK (risk_trend IN ('INCREASING', 'STABLE', 'DECREASING', 'NEW')),
    cost_impact REAL,
    schedule_impact_days INTEGER,
    next_review_date TEXT,
    FOREIGN KEY (project_id)
        REFERENCES projects(project_id)
        ON DELETE CASCADE
);

-- 4. PROJECT STATUS UPDATES
CREATE TABLE IF NOT EXISTS status_updates (
    update_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    reporting_date TEXT NOT NULL,
    progress REAL CHECK (progress BETWEEN 0 AND 100),
    commentary TEXT,
    confidence TEXT
        CHECK (confidence IN ('HIGH', 'MEDIUM', 'LOW')),
    submitted_by TEXT,
    FOREIGN KEY (project_id)
        REFERENCES projects(project_id)
        ON DELETE CASCADE
);

-- 5. CROSS-PROJECT DEPENDENCIES
CREATE TABLE IF NOT EXISTS dependencies (
    dependency_id TEXT PRIMARY KEY,
    source_project_id TEXT NOT NULL,
    dependent_project_id TEXT NOT NULL,
    description TEXT NOT NULL,
    impact TEXT,
    owner TEXT,
    status TEXT NOT NULL DEFAULT 'OPEN'
        CHECK (status IN ('OPEN', 'IN_PROGRESS', 'RESOLVED')),
    FOREIGN KEY (source_project_id)
        REFERENCES projects(project_id),
    FOREIGN KEY (dependent_project_id)
        REFERENCES projects(project_id),
    CHECK (source_project_id <> dependent_project_id)
);

-- 6. MANAGEMENT DECISIONS
CREATE TABLE IF NOT EXISTS decisions (
    decision_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    decision_required TEXT NOT NULL,
    decision_owner TEXT,
    due_date TEXT,
    outcome TEXT,
    status TEXT NOT NULL DEFAULT 'PENDING'
        CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED', 'DEFERRED')),
    FOREIGN KEY (project_id)
        REFERENCES projects(project_id)
        ON DELETE CASCADE
);

-- 7. BASELINE CHANGE HISTORY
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
        CHECK (approval_status IN ('PROPOSED', 'APPROVED', 'REJECTED')),
    recorded_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE
);

-- 8. BENEFITS REGISTER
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
    direction TEXT NOT NULL DEFAULT 'HIGHER' CHECK (direction IN ('HIGHER', 'LOWER')),
    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE
);

-- 9. RESOURCE CAPACITY, PROJECT ALLOCATIONS, ROLE DEMAND AND RACI
CREATE TABLE IF NOT EXISTS resources (
    resource_id TEXT PRIMARY KEY,
    display_name TEXT NOT NULL,
    role_title TEXT NOT NULL,
    team TEXT,
    location TEXT,
    skills TEXT,
    weekly_capacity_hours REAL NOT NULL DEFAULT 40,
    is_demo INTEGER NOT NULL DEFAULT 1 CHECK (is_demo IN (0, 1))
);

CREATE TABLE IF NOT EXISTS resource_capacity (
    resource_id TEXT NOT NULL,
    period_start TEXT NOT NULL,
    available_hours REAL NOT NULL CHECK (available_hours >= 0),
    leave_hours REAL NOT NULL DEFAULT 0 CHECK (leave_hours >= 0),
    PRIMARY KEY (resource_id, period_start),
    FOREIGN KEY (resource_id) REFERENCES resources(resource_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS resource_allocations (
    allocation_id TEXT PRIMARY KEY,
    resource_id TEXT NOT NULL,
    project_id TEXT NOT NULL,
    period_start TEXT NOT NULL,
    allocated_hours REAL NOT NULL CHECK (allocated_hours >= 0),
    FOREIGN KEY (resource_id) REFERENCES resources(resource_id) ON DELETE CASCADE,
    FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE,
    UNIQUE (resource_id, project_id, period_start)
);

CREATE TABLE IF NOT EXISTS role_demand (
    demand_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    period_start TEXT NOT NULL,
    role_title TEXT NOT NULL,
    demand_hours REAL NOT NULL CHECK (demand_hours >= 0),
    FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE,
    UNIQUE (project_id, period_start, role_title)
);

CREATE TABLE IF NOT EXISTS raci_entries (
    raci_id TEXT PRIMARY KEY,
    project_id TEXT NOT NULL,
    work_package TEXT NOT NULL,
    resource_id TEXT NOT NULL,
    responsibility TEXT NOT NULL CHECK (responsibility IN ('R', 'A', 'C', 'I')),
    UNIQUE (project_id, work_package, resource_id),
    FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE,
    FOREIGN KEY (resource_id) REFERENCES resources(resource_id) ON DELETE CASCADE
);

-- INDEXES FOR COMMON PMO QUERIES
CREATE INDEX IF NOT EXISTS idx_milestones_project
    ON milestones(project_id);

CREATE INDEX IF NOT EXISTS idx_raid_project_status
    ON raid(project_id, status);

CREATE INDEX IF NOT EXISTS idx_updates_project_date
    ON status_updates(project_id, reporting_date);

CREATE INDEX IF NOT EXISTS idx_dependencies_source
    ON dependencies(source_project_id);

CREATE INDEX IF NOT EXISTS idx_dependencies_dependent
    ON dependencies(dependent_project_id);

CREATE INDEX IF NOT EXISTS idx_decisions_project_status
    ON decisions(project_id, status);

CREATE INDEX IF NOT EXISTS idx_baseline_changes_project
    ON project_baseline_changes(project_id, recorded_at);

CREATE INDEX IF NOT EXISTS idx_project_benefits_project
    ON project_benefits(project_id);

CREATE INDEX IF NOT EXISTS idx_resource_allocations_period
    ON resource_allocations(period_start, project_id);
CREATE INDEX IF NOT EXISTS idx_role_demand_period
    ON role_demand(period_start, project_id);
CREATE INDEX IF NOT EXISTS idx_raci_project
    ON raci_entries(project_id, work_package);

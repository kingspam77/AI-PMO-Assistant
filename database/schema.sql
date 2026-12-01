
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
PRAGMA foreign_keys = ON;
BEGIN TRANSACTION;

INSERT INTO projects (
    project_id, project_name, business_unit, sponsor, project_manager,
    approved_budget, actual_spend, planned_progress, actual_progress,
    health_status, start_date, target_date, forecast_finish, last_updated
) VALUES
('PRJ-001', 'Digital Onboarding Modernization', 'Retail Banking', 'Maya Patel', 'Alex Chen', 1800000, 620000, 55, 48, 'AMBER', '2026-01-15', '2027-09-30', '2027-10-31', '2026-12-02'),
('PRJ-002', 'Enterprise Data Platform', 'Technology', 'Daniel Brooks', 'Priya Shah', 3200000, 1450000, 60, 62, 'GREEN', '2026-02-01', '2026-12-15', NULL, '2026-12-01'),
('PRJ-003', 'Payments Resilience Upgrade', 'Payments', 'Olivia Grant', 'Jordan Lee', 2400000, 1300000, 58, 42, 'RED', '2026-01-20', '2027-11-30', '2027-12-15', '2026-12-02');

INSERT INTO project_baseline_changes (
    change_id, project_id, prior_baseline_finish, new_baseline_finish,
    prior_forecast_finish, new_forecast_finish, change_reason,
    requested_by, approved_by, approval_status, recorded_at
) VALUES
('BCH-REBASE-001', 'PRJ-001', '2026-10-30', '2027-09-30', NULL, '2027-10-31', 'Demo rebaseline requested to move the project finish into H2 2027; remaining milestone dates were aligned.', 'Saurabh Shahane', 'Saurabh Shahane', 'APPROVED', '2026-12-02 00:00:00'),
('BCH-REBASE-003', 'PRJ-003', '2026-09-30', '2027-11-30', NULL, '2027-12-15', 'Demo rebaseline requested to move the project finish into H2 2027; remaining milestone dates were aligned.', 'Saurabh Shahane', 'Saurabh Shahane', 'APPROVED', '2026-12-02 00:00:00');

INSERT INTO milestones (
    milestone_id, project_id, milestone_name, baseline_date, forecast_date, completion, status
) VALUES
('MS-001', 'PRJ-001', 'Customer journey design approved', '2026-05-15', '2026-05-15', 100, 'COMPLETED'),
('MS-002', 'PRJ-001', 'Pilot launch', '2027-07-31', '2027-08-31', 65, 'IN_PROGRESS'),
('MS-003', 'PRJ-002', 'Data foundation available', '2026-06-30', '2026-06-28', 100, 'COMPLETED'),
('MS-004', 'PRJ-002', 'First business domain migration', '2026-10-15', '2026-10-15', 80, 'IN_PROGRESS'),
('MS-005', 'PRJ-003', 'Resilience testing complete', '2027-08-31', '2027-09-30', 45, 'IN_PROGRESS'),
('MS-006', 'PRJ-003', 'Production cutover', '2027-11-15', '2027-12-15', 0, 'NOT_STARTED');

INSERT INTO raid (
    raid_id, project_id, raid_type, description, severity, owner, due_date, status, mitigation
) VALUES
('RAID-001', 'PRJ-001', 'RISK', 'Identity verification vendor integration may delay pilot readiness', 'HIGH', 'Alex Chen', '2026-12-12', 'IN_PROGRESS', 'Run daily vendor checkpoints and prepare a fallback verification route.'),
('RAID-002', 'PRJ-002', 'ISSUE', 'Two source systems have inconsistent customer identifiers', 'MEDIUM', 'Priya Shah', '2026-12-18', 'OPEN', 'Complete mapping workshop and agree a survivorship rule.'),
('RAID-003', 'PRJ-003', 'DEPENDENCY', 'Network capacity approval is required before resilience testing', 'CRITICAL', 'Jordan Lee', '2026-12-08', 'OPEN', 'Escalate capacity decision to the infrastructure steering group.');

INSERT INTO status_updates (
    update_id, project_id, reporting_date, progress, commentary, confidence, submitted_by
) VALUES
('UPD-001', 'PRJ-001', '2026-12-01', 48, 'Design is complete. Pilot preparation is progressing, with vendor integration on the critical path.', 'MEDIUM', 'Alex Chen'),
('UPD-002', 'PRJ-002', '2026-12-01', 62, 'Platform foundation is stable. The first domain migration is slightly ahead of plan.', 'HIGH', 'Priya Shah'),
('UPD-003', 'PRJ-003', '2026-12-01', 42, 'Testing is behind plan because network capacity approval remains outstanding.', 'LOW', 'Jordan Lee');

INSERT INTO dependencies (
    dependency_id, source_project_id, dependent_project_id, description, impact, owner, status
) VALUES
('DEP-001', 'PRJ-002', 'PRJ-001', 'Customer data platform APIs required by onboarding journeys', 'Pilot scope may be reduced if APIs are late', 'Priya Shah', 'IN_PROGRESS'),
('DEP-002', 'PRJ-002', 'PRJ-003', 'Shared monitoring data feed required for resilience dashboards', 'Operational readiness could slip', 'Priya Shah', 'OPEN');

INSERT INTO decisions (
    decision_id, project_id, decision_required, decision_owner, due_date, outcome, status
) VALUES
('DEC-001', 'PRJ-001', 'Approve fallback identity verification approach for pilot', 'Maya Patel', '2026-12-12', NULL, 'PENDING'),
('DEC-002', 'PRJ-003', 'Approve additional network capacity for resilience testing', 'Olivia Grant', '2026-12-08', NULL, 'PENDING');

COMMIT;

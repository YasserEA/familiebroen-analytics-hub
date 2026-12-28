-- FAMILIEBROEN ANALYTICS HUB: PRIVACY-PRESERVING VIEWS FOR POWER BI
CREATE OR REPLACE VIEW vw_pbi_partner_summary AS
SELECT partner_org, district, role, COUNT(*) AS raw_count,
       CASE WHEN COUNT() < 5 THEN NULL ELSE COUNT() END AS published_participant_count,
       CASE WHEN COUNT(*) < 5 THEN 'Suppressed (<5)' ELSE 'Published' END AS privacy_status
FROM clean_participants GROUP BY partner_org, district, role;

CREATE OR REPLACE VIEW vw_pbi_outcome_kpis AS
SELECT partner_org, role, COUNT(*) AS total_enrolled,
       COUNT(CASE WHEN completion_status = 'Completed' THEN 1 END) AS completed_count,
       COUNT(CASE WHEN completion_status = 'Dropped_Out' THEN 1 END) AS dropout_count,
       CASE WHEN COUNT(CASE WHEN completion_status = 'Completed' THEN 1 END) < 5 THEN NULL
            ELSE ROUND(100.0 * SUM(CASE WHEN improved_flag = 1 THEN 1 ELSE 0 END) / NULLIF(COUNT(CASE WHEN completion_status = 'Completed' THEN 1 END), 0), 1)
       END AS pct_improved_published,
       CASE WHEN COUNT(CASE WHEN completion_status = 'Completed' THEN 1 END) < 5 THEN 'Suppressed (<5)' ELSE 'Published' END AS privacy_status
FROM clean_assessments GROUP BY partner_org, role;

CREATE OR REPLACE VIEW vw_pbi_adult_transitions AS
SELECT partner_org, norwegian_level, COUNT(*) AS adult_count,
       CASE WHEN COUNT() < 5 THEN NULL ELSE ROUND(100.0 * SUM(transitioned_within_6m) / COUNT(), 1) END AS pct_transitioned_6m_published,
       CASE WHEN COUNT(*) < 5 THEN NULL ELSE ROUND(CAST(AVG(competence_gap_score) AS NUMERIC), 2) END AS avg_competence_gap_published,
       CASE WHEN COUNT(*) < 5 THEN 'Suppressed (<5)' ELSE 'Published' END AS privacy_status
FROM clean_adult_transitions GROUP BY partner_org, norwegian_level;

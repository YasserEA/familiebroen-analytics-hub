-- FAMILIEBROEN ANALYTICS HUB: DATA VALIDATION & CLEANING PIPELINE
DROP TABLE IF EXISTS data_quality_error_log CASCADE;
CREATE TABLE data_quality_error_log (
    error_id SERIAL PRIMARY KEY,
    source_table VARCHAR(50),
    record_id VARCHAR(50),
    error_type VARCHAR(100),
    error_details TEXT,
    logged_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

INSERT INTO data_quality_error_log (source_table, record_id, error_type, error_details)
SELECT 'raw_participants', pseudonym_id, 'DUPLICATE_RECORD', 'Duplicate pseudonym_id detected during ingestion'
FROM (SELECT pseudonym_id, ROW_NUMBER() OVER (PARTITION BY pseudonym_id ORDER BY enrollment_date) AS rn FROM raw_participants) sub WHERE rn > 1;

INSERT INTO data_quality_error_log (source_table, record_id, error_type, error_details)
SELECT 'raw_participants', COALESCE(pseudonym_id, 'UNKNOWN'), 'MISSING_CRITICAL_VALUE', 'Null value found in partner_org or age'
FROM raw_participants WHERE partner_org IS NULL OR age IS NULL;

INSERT INTO data_quality_error_log (source_table, record_id, error_type, error_details)
SELECT 'raw_participants', pseudonym_id, 'INVALID_AGE_RANGE', CONCAT('Age value out of valid range: ', age)
FROM raw_participants WHERE age IS NOT NULL AND (age < 5 OR age > 100);

INSERT INTO data_quality_error_log (source_table, record_id, error_type, error_details)
SELECT 'raw_assessments', assessment_id, 'SCORE_OUT_OF_RANGE', CONCAT('Score outside 1-10 scale (pre=', pre_score, ', post=', post_score, ')')
FROM raw_assessments WHERE (pre_score IS NOT NULL AND (pre_score < 1 OR pre_score > 10)) OR (post_score IS NOT NULL AND (post_score < 1 OR post_score > 10));

DROP TABLE IF EXISTS clean_participants CASCADE;
CREATE TABLE clean_participants AS
WITH deduplicated AS (SELECT *, ROW_NUMBER() OVER (PARTITION BY pseudonym_id ORDER BY enrollment_date) AS rn FROM raw_participants)
SELECT pseudonym_id, partner_org, role, CAST(age AS INTEGER) AS age, gender, district, CAST(enrollment_date AS DATE) AS enrollment_date
FROM deduplicated WHERE rn = 1 AND partner_org IS NOT NULL AND age IS NOT NULL AND age BETWEEN 5 AND 100;
ALTER TABLE clean_participants ADD PRIMARY KEY (pseudonym_id);

DROP TABLE IF EXISTS clean_assessments CASCADE;
CREATE TABLE clean_assessments AS
SELECT a.assessment_id, a.pseudonym_id, p.partner_org, a.role, a.pre_score, a.post_score,
       ROUND(CAST((a.post_score - a.pre_score) AS NUMERIC), 2) AS score_change,
       CASE WHEN a.post_score IS NOT NULL AND (a.post_score - a.pre_score) > 0 THEN 1 WHEN a.post_score IS NOT NULL THEN 0 ELSE NULL END AS improved_flag,
       a.completion_status
FROM raw_assessments a INNER JOIN clean_participants p ON a.pseudonym_id = p.pseudonym_id
WHERE (a.pre_score BETWEEN 1 AND 10) AND (a.post_score IS NULL OR a.post_score BETWEEN 1 AND 10);
ALTER TABLE clean_assessments ADD PRIMARY KEY (assessment_id);

DROP TABLE IF EXISTS clean_adult_transitions CASCADE;
CREATE TABLE clean_adult_transitions AS
SELECT t.followup_id, t.pseudonym_id, p.partner_org, p.age, p.gender, p.district,
       t.attendance_rate, t.norwegian_level, t.competence_gap_score,
       t.transitioned_within_6m, t.months_to_transition, t.event_observed
FROM raw_adult_transitions t INNER JOIN clean_participants p ON t.pseudonym_id = p.pseudonym_id
WHERE t.attendance_rate BETWEEN 0 AND 1 AND t.competence_gap_score BETWEEN 1 AND 5;
ALTER TABLE clean_adult_transitions ADD PRIMARY KEY (followup_id);

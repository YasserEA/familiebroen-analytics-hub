# Familiebroen Analytics Hub — End-to-End Social Impact & Statistical Pipeline

An end-to-end data engineering, quality auditing, and statistical modelling solution designed for the *Grønland–Tøyen Familiebroen* initiative in Oslo. This project demonstrates a reproducible workflow from pseudonymized synthetic data ingestion to privacy-preserving reporting.

## Architecture & Tech Stack
* *Data Generation & Statistical Modelling:* Python (pandas, numpy, scipy, statsmodels, lifelines, SQLAlchemy)
* *Relational Database & Quality Auditing:* PostgreSQL + SQL (managed via DBeaver)
* *Privacy Compliance (GDPR):* Pseudonymized participant identifiers (FB-XXXX) and automated Small Cell Suppression (n < 5)
* *BI & Visualization Layer:* Power BI Executive Dashboard & privacy-preserving SQL views (vw_pbi_*)

## Project Structure
text
familiebroen-analytics-hub/
├── data/raw/                     # Raw synthetic CSV exports for auditability
├── sql/
│   ├── 01_data_validation.sql    # Automated data quality checks & clean table generation
│   └── 02_powerbi_views.sql      # Privacy-preserving views (n < 5 suppression)
├── src/
│   ├── 01_generate_data.py       # Synthetic relational dataset generator with injected anomalies
│   └── 02_statistical_modelling.py # KPI evaluation, paired t-tests, Logistic Regression & Survival Analysis
├── outputs/                      # Exported KPI summaries, Odds Ratios, and Kaplan-Meier tables
├── dashboard/                    # Power BI (.pbix) file and dashboard preview
├── requirements.txt
└── README.md


## Key Analytical Highlights
1. *Automated Data Quality Auditing (sql/01_data_validation.sql):* Detects and isolates duplicate IDs, missing critical fields, out-of-range ages, and invalid assessment scores into data_quality_error_log before populating clean tables.
2. *Outcome KPIs & Attrition Tracking:* Evaluates Student improvement (>= 60% target), Parent knowledge gain (>= 70% target), and Adult 6-month transition to employment/education (>= 30% target) with explicit numerators, denominators, and dropout rates.
3. *Conditional Statistical Modelling (N >= 100):* Automatically executes multivariable *Logistic Regression* (Odds Ratios for transition predictors) and *Kaplan-Meier Survival Analysis* (Log-Rank comparison across Norwegian proficiency levels A1–A2 vs B1–B2).
4. *Small Cell Suppression (n < 5):* SQL views and DAX measures automatically suppress counts and percentages for subgroups smaller than 5 individuals to prevent indirect re-identification.

## Power BI Executive Dashboard
![Familiebroen Analytics Dashboard](dashboard/dashboard_preview.png)

## How to Run
1. Create a PostgreSQL database named familiebroen_db.
2. Install dependencies: pip install -r requirements.txt
3. Update PostgreSQL credentials in src/01_generate_data.py and src/02_statistical_modelling.py.
4. Run python src/01_generate_data.py to generate and ingest raw tables.
5. Execute sql/01_data_validation.sql and sql/02_powerbi_views.sql in PostgreSQL/DBeaver.
6. Run python src/02_statistical_modelling.py to generate statistical reports in outputs/.

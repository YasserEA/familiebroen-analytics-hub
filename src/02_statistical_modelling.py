import os
import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.api as sm
import statsmodels.formula.api as smf
from lifelines import KaplanMeierFitter
from lifelines.statistics import logrank_test
from sqlalchemy import create_engine

# PostgreSQL connection configuration
DB_CONFIG = {
    "user": "postgres",
    "password": "YOUR_PASSWORD",  # <-- Replace with your PostgreSQL password
    "host": "localhost",
    "port": "5432",
    "database": "familiebroen_db"
}

DATABASE_URL = (
    f"postgresql+psycopg2://{DB_CONFIG['user']}:{DB_CONFIG['password']}"
    f"@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}"
)

def load_clean_data(engine):
    """Load validated clean tables from PostgreSQL."""
    df_participants = pd.read_sql("SELECT * FROM clean_participants", engine)
    df_assessments = pd.read_sql("SELECT * FROM clean_assessments", engine)
    df_adults = pd.read_sql("SELECT * FROM clean_adult_transitions", engine)
    df_errors = pd.read_sql("SELECT * FROM data_quality_error_log", engine)
    return df_participants, df_assessments, df_adults, df_errors

def evaluate_kpis(df_assessments: pd.DataFrame, df_adults: pd.DataFrame) -> pd.DataFrame:
    """Compute core KPIs with explicit numerators, denominators, and attrition rates."""
    kpi_rows = []

    # 1. Student & Parent Improvement KPIs
    for role, target in [("Student", 60.0), ("Parent", 70.0)]:
        subset = df_assessments[df_assessments["role"] == role]
        total_enrolled = len(subset)
        completed = subset[subset["completion_status"] == "Completed"]
        attrition_count = total_enrolled - len(completed)
        attrition_rate = round((attrition_count / total_enrolled) * 100, 1) if total_enrolled > 0 else 0

        numerator = int(completed["improved_flag"].sum())
        denominator = len(completed)
        kpi_pct = round((numerator / denominator) * 100, 1) if denominator > 0 else 0

        # Paired t-test on pre vs post scores
        t_stat, p_val = stats.ttest_rel(completed["post_score"], completed["pre_score"])

        kpi_rows.append({
            "Indicator": f"{role} Outcome Improvement",
            "Numerator": numerator,
            "Denominator": denominator,
            "Result_Pct": kpi_pct,
            "Target_Pct": target,
            "Status": "Achieved" if kpi_pct >= target else "Below Target",
            "Attrition_Count": attrition_count,
            "Attrition_Rate_Pct": attrition_rate,
            "P_Value": round(p_val, 5)
        })

    # 2. Adult 6-Month Transition to Work/Education KPI
    adult_num = int(df_adults["transitioned_within_6m"].sum())
    adult_den = len(df_adults)
    adult_pct = round((adult_num / adult_den) * 100, 1) if adult_den > 0 else 0

    kpi_rows.append({
        "Indicator": "Adult 6-Month Work/Education Transition",
        "Numerator": adult_num,
        "Denominator": adult_den,
        "Result_Pct": adult_pct,
        "Target_Pct": 30.0,
        "Status": "Achieved" if adult_pct >= 30.0 else "Below Target",
        "Attrition_Count": 0,
        "Attrition_Rate_Pct": 0.0,
        "P_Value": np.nan
    })

    return pd.DataFrame(kpi_rows)

def run_conditional_modelling(df_adults: pd.DataFrame) -> dict:
    """Run Logistic Regression and Kaplan-Meier Survival Analysis if N >= 100."""
    n_obs = len(df_adults)
    results = {"n_observations": n_obs, "modelling_executed": False}

    if n_obs < 100:
        print(f"Sample size (N={n_obs}) is below 100 threshold. Restricting output to descriptive statistics.")
        return results

    print(f"Sample size (N={n_obs}) meets >= 100 threshold. Executing statistical models...")
    results["modelling_executed"] = True

    # 1. Multivariable Logistic Regression (Predicting 6-month transition)
    df_model = df_adults.copy()
    df_model["high_norwegian"] = df_model["norwegian_level"].isin(["B1", "B2"]).astype(int)

    logit_model = smf.logit(
        "transitioned_within_6m ~ attendance_rate + competence_gap_score + high_norwegian + age",
        data=df_model
    ).fit(disp=False)

    odds_ratios = pd.DataFrame({
        "Variable": logit_model.params.index,
        "Odds_Ratio": np.exp(logit_model.params.values).round(3),
        "CI_Lower_95": np.exp(logit_model.conf_int()[0].values).round(3),
        "CI_Upper_95": np.exp(logit_model.conf_int()[1].values).round(3),
        "P_Value": logit_model.pvalues.values.round(4)
    })
    results["odds_ratios"] = odds_ratios

    # 2. Kaplan-Meier Survival Analysis (Time to transition by Norwegian proficiency)
    kmf = KaplanMeierFitter()
    km_summary = []

    for group_val, label in [(1, "Intermediate_B1_B2"), (0, "Beginner_A1_A2")]:
        sub = df_model[df_model["high_norwegian"] == group_val]
        kmf.fit(durations=sub["months_to_transition"], event_observed=sub["event_observed"], label=label)
        median_time = kmf.median_survival_time_
        km_summary.append({
            "Group": label,
            "Sample_Size": len(sub),
            "Events_Observed": int(sub["event_observed"].sum()),
            "Median_Months_To_Transition": median_time
        })

    # Log-rank test comparing survival curves
    g1 = df_model[df_model["high_norwegian"] == 1]
    g0 = df_model[df_model["high_norwegian"] == 0]
    lr_result = logrank_test(
        g1["months_to_transition"], g0["months_to_transition"],
        event_observed_A=g1["event_observed"], event_observed_B=g0["event_observed"]
    )

    results["survival_summary"] = pd.DataFrame(km_summary)
    results["logrank_p_value"] = round(lr_result.p_value, 4)

    return results

def main():
    os.makedirs("outputs", exist_ok=True)
    engine = create_engine(DATABASE_URL)

    print("Loading validated data from PostgreSQL...")
    _, df_assessments, df_adults, df_errors = load_clean_data(engine)

    print("\n--- DATA QUALITY AUDIT SUMMARY ---")
    print(df_errors["error_type"].value_counts().to_string())

    print("\n--- KEY PERFORMANCE INDICATORS (KPIs) ---")
    kpi_df = evaluate_kpis(df_assessments, df_adults)
    print(kpi_df.to_string(index=False))
    kpi_df.to_csv("outputs/kpi_summary.csv", index=False)

    print("\n--- CONDITIONAL STATISTICAL MODELLING ---")
    model_results = run_conditional_modelling(df_adults)

    if model_results["modelling_executed"]:
        print("\n[1] Logistic Regression - Odds Ratios:")
        print(model_results["odds_ratios"].to_string(index=False))
        model_results["odds_ratios"].to_csv("outputs/logistic_odds_ratios.csv", index=False)

        print(f"\n[2] Survival Analysis Summary (Log-Rank p-value = {model_results['logrank_p_value']}):")
        print(model_results["survival_summary"].to_string(index=False))
        model_results["survival_summary"].to_csv("outputs/survival_summary.csv", index=False)

    print("\nAll statistical outputs exported to outputs/ folder successfully!")

if __name__ == "__main__":
    main()
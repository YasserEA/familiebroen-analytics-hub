import os
import random
import uuid
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from sqlalchemy import create_engine

# Set random seed for reproducibility
np.random.seed(42)
random.seed(42)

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

# Constants matching project specifications
PARTNERS = ["Partner_A_Grønland", "Partner_B_Tøyen", "Partner_C_Community"]
ROLES = ["Student", "Parent", "Adult_Jobseeker"]
DISTRICTS = ["Grønland", "Tøyen", "Other_Oslo"]
GENDERS = ["Female", "Male", "Other"]
N_PARTICIPANTS = 450

def generate_participants(n: int) -> pd.DataFrame:
    # Generate pseudonymized participant registry
    records = []
    start_date = datetime(2024, 1, 1)

    for i in range(n):
        pseudonym_id = f"FB-{uuid.uuid4().hex[:8].upper()}"
        role = np.random.choice(ROLES, p=[0.40, 0.30, 0.30])
        partner = np.random.choice(PARTNERS)
        district = np.random.choice(DISTRICTS, p=[0.45, 0.45, 0.10])
        gender = np.random.choice(GENDERS, p=[0.52, 0.46, 0.02])

        if role == "Student":
            age = random.randint(10, 17)
        elif role == "Parent":
            age = random.randint(28, 55)
        else:
            age = random.randint(19, 60)

        enrollment_date = start_date + timedelta(days=random.randint(0, 900))

        records.append({
            "pseudonym_id": pseudonym_id,
            "partner_org": partner,
            "role": role,
            "age": age,
            "gender": gender,
            "district": district,
            "enrollment_date": enrollment_date.strftime("%Y-%m-%d")
        })

    df = pd.DataFrame(records)

    # Inject intentional data quality errors for SQL validation testing
    # 1. Duplicate records (5 rows)
    duplicates = df.sample(5, random_state=1)
    df = pd.concat([df, duplicates], ignore_index=True)

    # 2. Missing critical values (6 rows)
    df.loc[10:12, "partner_org"] = None
    df.loc[20:22, "age"] = np.nan

    # 3. Invalid age values (3 rows)
    df.loc[30:32, "age"] = -5

    return df

def generate_assessments(participants_df: pd.DataFrame) -> pd.DataFrame:
    # Generate pre/post outcome scores for Students and Parents (scale 1-10)
    target_group = participants_df[
        participants_df["role"].isin(["Student", "Parent"])
    ].drop_duplicates(subset=["pseudonym_id"])

    records = []
    for _, row in target_group.iterrows():
        # Simulate 15% attrition (lost to follow-up)
        has_post = random.random() > 0.15
        pre_score = round(np.random.uniform(3.0, 6.5), 1)

        if has_post:
            # Simulate positive intervention effect (+1.5 to +3.5 points)
            improvement = np.random.normal(2.2, 1.1)
            post_score = round(min(10.0, max(1.0, pre_score + improvement)), 1)
            status = "Completed"
        else:
            post_score = np.nan
            status = "Dropped_Out"

        records.append({
            "assessment_id": f"ASM-{uuid.uuid4().hex[:8].upper()}",
            "pseudonym_id": row["pseudonym_id"],
            "partner_org": row["partner_org"],
            "role": row["role"],
            "pre_score": pre_score,
            "post_score": post_score,
            "completion_status": status
        })

    df = pd.DataFrame(records)

    # Inject out-of-range score errors (valid scale is 1 to 10)
    df.loc[5:7, "post_score"] = 14.5
    return df

def generate_adult_transitions(participants_df: pd.DataFrame) -> pd.DataFrame:
    # Generate 3, 6, and 12-month employment/education follow-up for Adults
    adults = participants_df[
        participants_df["role"] == "Adult_Jobseeker"
    ].drop_duplicates(subset=["pseudonym_id"])

    records = []
    for _, row in adults.iterrows():
        attendance_rate = round(np.random.uniform(0.30, 1.00), 2)
        norwegian_level = np.random.choice(["A1", "A2", "B1", "B2"], p=[0.25, 0.35, 0.25, 0.15])
        competence_gap_score = round(np.random.uniform(1.0, 5.0), 2)  # 1 = Low gap, 5 = High gap

        # Probability of transitioning to work/education increases with attendance and lower skill gap
        prob_transition = (
            0.15
            + (0.45 * attendance_rate)        # <--- MULTIPLICATION SIGN (*) HERE
            - (0.06 * competence_gap_score)   # <--- MULTIPLICATION SIGN (*) HERE
            + (0.10 if norwegian_level in ["B1", "B2"] else 0.0)
        )
        prob_transition = min(0.90, max(0.05, prob_transition))

        transitioned_6m = int(random.random() < prob_transition)
        months_to_event = (
            random.randint(1, 6) if transitioned_6m == 1 else random.randint(6, 12)
        )
        event_observed = 1 if (transitioned_6m == 1 or random.random() < 0.20) else 0

        records.append({
            "followup_id": f"FU-{uuid.uuid4().hex[:8].upper()}",
            "pseudonym_id": row["pseudonym_id"],
            "partner_org": row["partner_org"],
            "attendance_rate": attendance_rate,
            "norwegian_level": norwegian_level,
            "competence_gap_score": competence_gap_score,
            "transitioned_within_6m": transitioned_6m,
            "months_to_transition": months_to_event,
            "event_observed": event_observed
        })

    return pd.DataFrame(records)

def main():
    os.makedirs("data/raw", exist_ok=True)

    print("Generating synthetic datasets...")
    df_participants = generate_participants(N_PARTICIPANTS)
    df_assessments = generate_assessments(df_participants)
    df_adults = generate_adult_transitions(df_participants)

    # Save raw CSV files locally
    df_participants.to_csv("data/raw/raw_participants.csv", index=False)
    df_assessments.to_csv("data/raw/raw_assessments.csv", index=False)
    df_adults.to_csv("data/raw/raw_adult_transitions.csv", index=False)
    print("Raw CSV files saved to data/raw/.")

    # Load into PostgreSQL raw schema
    engine = create_engine(DATABASE_URL)
    df_participants.to_sql("raw_participants", engine, if_exists="replace", index=False)
    df_assessments.to_sql("raw_assessments", engine, if_exists="replace", index=False)
    df_adults.to_sql("raw_adult_transitions", engine, if_exists="replace", index=False)
    print("Successfully loaded raw tables into PostgreSQL (familiebroen_db)!")

if __name__ == "__main__":
    main()
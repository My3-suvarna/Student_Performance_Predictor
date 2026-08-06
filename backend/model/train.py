import os
import joblib
import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler, OneHotEncoder
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, r2_score

# Define paths
DATASET_PATH = os.path.join("dataset", "student_data.csv")
MODEL_DIR = os.path.join("backend", "model")

print("📦 Loading dataset...")
if not os.path.exists(DATASET_PATH):
    raise FileNotFoundError(f"Could not find dataset at {DATASET_PATH}. Please run generate_data.py first!")

df = pd.read_csv(DATASET_PATH)

# --- STEP 1: FEATURE ENGINEERING & TARGET ---
# We calculate Prior_Academic_Score based on the semester.
def calc_prior_score(row):
    sem = row["Semester"]
    if sem == 1:
        return row["UG_Percentage"]
    elif sem == 2:
        return row["Sem1_GPA"] * 10
    elif sem == 3:
        return row["Sem2_GPA"] * 10
    else:
        return row["Sem3_GPA"] * 10

df["Prior_Academic_Score"] = df.apply(calc_prior_score, axis=1)

# We are predicting 'Final_Percentage'
# Our 6 explicit features requested by the user:
features = [
    "Prior_Academic_Score",
    "Attendance_Percentage", 
    "CIE1_Marks", 
    "CIE2_Marks", 
    "Weekly_Study_Hours"
]

X = df[features]
y = df["Final_Percentage"]

# Identify column types
categorical_features = []
numeric_features = features

# --- STEP 2: BUILD CLEANING & PREPROCESSING PIPELINE ---
# Preprocessor for numeric: Impute missing values (just in case) and scale
numeric_transformer = Pipeline(steps=[
    ('scaler', StandardScaler())
])

# Preprocessor for categorical: One-hot encode text data
categorical_transformer = Pipeline(steps=[
    ('onehot', OneHotEncoder(handle_unknown='ignore'))
])

# Combine both cleaning steps into a single transformer engine
preprocessor = ColumnTransformer(
    transformers=[
        ('num', numeric_transformer, numeric_features)
    ])

# --- STEP 3: CREATE COMPLETE TRAINING PIPELINE ---
# Combine preprocessor with an advanced Random Forest Regressor model
pipeline = Pipeline(steps=[
    ('preprocessor', preprocessor),
    ('regressor', RandomForestRegressor(n_estimators=100, random_state=42, n_jobs=-1))
])

# --- STEP 4: TRAIN-TEST SPLIT & MODEL TRAINING ---
print("✂️ Splitting dataset into training (80%) and testing (20%) sets...")
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

print("🏋️ Training the Advanced Random Forest Model (This might take a moment)...")
pipeline.fit(X_train, y_train)

# --- STEP 5: EVALUATE MODEL ---
y_pred = pipeline.predict(X_test)
mae = mean_absolute_error(y_test, y_pred)
r2 = r2_score(y_test, y_pred)

print("\n📊 --- MODEL PERFORMANCE METRICS ---")
print(f"Mean Absolute Error (MAE): {mae:.2f}% (Average error margin on final score)")
print(f"R-squared (R²) Score: {r2:.4f} ({r2*100:.1f}% variance captured)")
print("------------------------------------\n")

# --- STEP 6: SAVE WORKSPACE ARTIFACTS FOR THE API ---
os.makedirs(MODEL_DIR, exist_ok=True)
model_save_path = os.path.join(MODEL_DIR, "edupulse_pipeline.pkl")

print(f"💾 Saving trained system pipeline to {model_save_path}...")
joblib.dump(pipeline, model_save_path)

print("✅ Phase 1 complete! Model is locked, loaded, and ready for our backend API.")
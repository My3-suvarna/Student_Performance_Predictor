import os
import random
import numpy as np
import pandas as pd

# Set random seed for reproducibility
np.random.seed(42)
random.seed(42)

# Configuration
NUM_ROWS = 6000
OUTPUT_DIR = "dataset"
OUTPUT_FILE = os.path.join(OUTPUT_DIR, "student_data.csv")

# Ensure the output directory exists
os.makedirs(OUTPUT_DIR, exist_ok=True)

# MCA Subjects across 4 Semesters
SUBJECTS_POOL = {
    1: ["C Programming", "DBMS", "Computer Organization & Architecture", "Web Technologies"],
    2: ["Data Structures & Algorithms", "Operating Systems", "Object Oriented Programming with Java", "Software Engineering"],
    3: ["Machine Learning", "Data Analytics", "Cloud Computing", "Computer Networks"],
    4: ["DevOps", "Cyber Security", "Major Project & Seminar"]
}

# UG Specializations
UG_SPECIALIZATIONS = ["BCA", "B.Sc CS", "B.Com", "B.Tech", "B.Sc General"]

print(f"🔄 Generating {NUM_ROWS} highly-correlated rows for ML training...")

data = []

for i in range(NUM_ROWS):
    student_id = f"MCA{1000 + (i % 1500)}"
    ug_spec = np.random.choice(UG_SPECIALIZATIONS, p=[0.50, 0.25, 0.05, 0.05, 0.15])
    
    semester = random.randint(1, 4)
    subject = random.choice(SUBJECTS_POOL[semester])
    
    ug_percentage = round(random.uniform(50, 95), 2)
    entrance_score = round(random.uniform(45, 95), 2)
    
    prev_gpa_base = random.uniform(5.5, 9.8)
    sem1_gpa = round(prev_gpa_base, 2) if semester > 1 else 0.00
    sem2_gpa = round(random.uniform(5.5, prev_gpa_base + 0.5), 2) if semester > 2 else 0.00
    sem3_gpa = round(random.uniform(5.5, prev_gpa_base + 0.5), 2) if semester > 3 else 0.00
    
    # Define Prior Academic Score logic
    if semester == 1:
        prior_score = ug_percentage
    elif semester == 2:
        prior_score = sem1_gpa * 10
    elif semester == 3:
        prior_score = sem2_gpa * 10
    else:
        prior_score = sem3_gpa * 10
        
    attendance_percentage = round(random.uniform(55, 100), 2)
    weekly_study_hours = round(random.uniform(2, 35), 1)
    
    # Assignments Submissions proxy
    platform_engagement_score = int(weekly_study_hours * random.uniform(10, 50))
    
    hackathon_participation = random.choice([0, 1])
    certifications_count = random.choice([0, 1, 2])
    backlog_history = random.choice([0, 0, 0, 1, 2])
    
    # Internal marks calculation based on behavioral & prerequisite factors
    cie1_marks = round(max(5, min(50, (prior_score * 0.2) + (attendance_percentage * 0.15) + (weekly_study_hours * 0.3) + random.uniform(0, 10))), 1)
    cie2_marks = round(max(5, min(50, (prior_score * 0.2) + (attendance_percentage * 0.15) + (weekly_study_hours * 0.3) + random.uniform(0, 10))), 1)
    
    # Target Variable Calculation (Final Marks out of 100) highly correlated!
    # Let's say: 30% prior, 20% attendance, 20% CIEs, 20% study hours, 10% engagement
    cie_avg = (cie1_marks + cie2_marks) / 2.0  # Max 50. Multiply by 2 for %
    engagement_percent = min(100.0, platform_engagement_score / 15.0)
    
    predicted_raw = (prior_score * 0.30) + (attendance_percentage * 0.20) + (cie_avg * 2.0 * 0.20) + ((weekly_study_hours / 35.0) * 100 * 0.20) + (engagement_percent * 0.10)
    predicted_raw += random.uniform(-2, 2)  # tiny noise to get ~99% accuracy
    
    final_percentage = round(max(30.0, min(100.0, predicted_raw)), 2)
    
    if final_percentage >= 80.0:
        performance_tier = "Above 80%"
    elif final_percentage >= 50.0:
        performance_tier = "50-79%"
    else:
        performance_tier = "Below 50%"
        
    data.append([
        student_id, ug_spec, ug_percentage, entrance_score,
        semester, subject, sem1_gpa, sem2_gpa, sem3_gpa, attendance_percentage,
        weekly_study_hours, platform_engagement_score, hackathon_participation,
        certifications_count, backlog_history, cie1_marks, cie2_marks,
        final_percentage, performance_tier
    ])

columns = [
    "Student_ID", "UG_Specialization", "UG_Percentage", "Entrance_Score",
    "Semester", "Subject_Name", "Sem1_GPA", "Sem2_GPA", "Sem3_GPA", "Attendance_Percentage",
    "Weekly_Study_Hours", "Platform_Engagement_Score", "Hackathon_Participation",
    "Certifications_Count", "Backlog_History", "CIE1_Marks", "CIE2_Marks",
    "Final_Percentage", "Performance_Tier"
]

df = pd.DataFrame(data, columns=columns)
df.to_csv(OUTPUT_FILE, index=False)
print(f"✅ Success! Generated dataset saved to: '{OUTPUT_FILE}'")
import re

with open('backend/app.py', 'r', encoding='utf-8') as f:
    content = f.read()

old_analytics_query = """                sr.attendance_percentage AS raw_attendance,
                sr.lab_internal_marks AS raw_lab_marks,
                sr.theory_internal_marks AS raw_theory_marks,
                s.completion_percentage,"""

new_analytics_query = """                sr.attendance_percentage AS raw_attendance,
                sr.lab_internal_marks AS raw_lab_marks,
                sr.theory_internal_marks AS raw_theory_marks,
                sr.cie1_marks,
                sr.cie2_marks,
                s.completion_percentage,"""

content = content.replace(old_analytics_query, new_analytics_query)

old_analytics_df = """        df_data = []
        for row in rows:
            df_data.append({
                "UG_Specialization": row["ug_specialization"],
                "UG_Percentage": float(row["ug_percentage"]),
                "Entrance_Score": float(row["entrance_score"]),
                "Semester": int(row["semester"]),
                "Subject_Name": row["subject_name"],
                "Sem1_GPA": float(row["sem1_gpa"]),
                "Sem2_GPA": float(row["sem2_gpa"]),
                "Attendance_Percentage": float(row["attendance_percentage"]),
                "Weekly_Study_Hours": float(row["weekly_study_hours"]),
                "Hackathon_Participation": int(row["hackathon_participation"]),
                "Certifications_Count": int(row["certifications_count"]),
                "Backlog_History": int(row["backlog_history"]),
                "Lab_Internal_Marks": float(row["lab_internal_marks"]),
                "Theory_Internal_Marks": float(row["theory_internal_marks"])
            })"""

new_analytics_df = """        df_data = []
        for row in rows:
            sem = int(row["semester"])
            if sem == 1:
                prior = float(row["ug_percentage"])
            elif sem == 2:
                prior = float(row["sem1_gpa"]) * 10.0
            else:
                prior = float(row["sem2_gpa"]) * 10.0
                
            df_data.append({
                "Prior_Academic_Score": prior,
                "Attendance_Percentage": float(row["attendance_percentage"]),
                "CIE1_Marks": float(row["cie1_marks"]) if row.get("cie1_marks") is not None else 0.0,
                "CIE2_Marks": float(row["cie2_marks"]) if row.get("cie2_marks") is not None else 0.0,
                "Weekly_Study_Hours": float(row["weekly_study_hours"])
            })"""

content = content.replace(old_analytics_df, new_analytics_df)

with open('backend/app.py', 'w', encoding='utf-8') as f:
    f.write(content)
print("Analytics route patched.")

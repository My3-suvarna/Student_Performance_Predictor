import re

with open('backend/app.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Fix /api/predict/batch platform_engagement_score
content = content.replace(
    '                "platform_engagement_score": int(row["platform_engagement_score"]),',
    ''
)

# 2. Fix /api/predict/batch_semester dataframe logic
old_batch_semester_df = """        for row in roster:
            df_data.append({
                "Semester": int(row["semester"]),
                "UG_Percentage": float(row["ug_percentage"]),
                "Sem1_GPA": float(row["sem1_gpa"]),
                "Sem2_GPA": float(row["sem2_gpa"])
            })"""

new_batch_semester_df = """        for row in roster:
            sem = int(row["semester"])
            if sem == 1:
                prior = float(row["ug_percentage"])
            elif sem == 2:
                prior = float(row["sem1_gpa"]) * 10.0
            else:
                prior = float(row["sem2_gpa"]) * 10.0
                
            df_data.append({
                "Prior_Academic_Score": prior,
                "Attendance_Percentage": float(row["attendance_percentage"]) if row["attendance_percentage"] else 100.0,
                "CIE1_Marks": float(row["lab_internal_marks"]) if row.get("lab_internal_marks") else 0.0,
                "CIE2_Marks": float(row["theory_internal_marks"]) if row.get("theory_internal_marks") else 0.0,
                "Weekly_Study_Hours": 10.0
            })"""
content = content.replace(old_batch_semester_df, new_batch_semester_df)

# 3. Fix /api/admin/students query
old_admin_query = """            SELECT record_id, student_id, student_name, ug_specialization, semester, subject_id, attendance_percentage,
                   ug_percentage, sem1_gpa, sem2_gpa, cie1_marks, cie2_marks, weekly_study_hours
            FROM student_records WHERE academic_session = %s ORDER BY record_id DESC LIMIT 100;"""

new_admin_query = """            SELECT sr.record_id, sr.student_id, sr.student_name, s.ug_specialization, sr.semester, sr.subject_id, sr.attendance_percentage,
                   s.ug_percentage, s.sem1_gpa, s.sem2_gpa, s.sem3_gpa, sr.cie1_marks, sr.cie2_marks, sr.weekly_study_hours
            FROM student_records sr
            JOIN students s ON sr.student_id = s.student_id
            WHERE sr.academic_session = %s ORDER BY sr.record_id DESC LIMIT 100;"""
content = content.replace(old_admin_query, new_admin_query)

with open('backend/app.py', 'w', encoding='utf-8') as f:
    f.write(content)
print("app.py patched.")

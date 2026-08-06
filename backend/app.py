import os
import joblib
from flask import Flask, request, jsonify
from flask_cors import CORS
import psycopg2
import pandas as pd
from psycopg2.extras import RealDictCursor
from sklearn.cluster import KMeans

# Get the directory where app.py is currently located
BASE_DIR = os.path.abspath(os.path.dirname(__file__))
FRONTEND_DIR = os.path.abspath(os.path.join(BASE_DIR, '..', 'frontend'))

app = Flask(__name__, static_folder=FRONTEND_DIR, static_url_path='')
CORS(app)

@app.after_request
def add_header(response):
    response.headers['Cache-Control'] = 'no-cache, no-store, must-revalidate'
    response.headers['Pragma'] = 'no-cache'
    response.headers['Expires'] = '0'
    return response

# Safely join that directory with the 'model' folder and your file name
MODEL_PATH = os.path.join(BASE_DIR, 'model', 'edupulse_pipeline.pkl')

print(f"Loading ML pipeline from {MODEL_PATH}...")
ml_pipeline = joblib.load(MODEL_PATH)
print("Pipeline loaded successfully.")

@app.route('/')
def serve_index():
    return app.send_static_file('index.html')

def get_db_connection():
    return psycopg2.connect(
        host="localhost",
        database="edupulse_db",
        user="postgres",
        password="0820"
    )

def get_active_session():
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT active_session FROM system_settings WHERE setting_id = 1;")
        res = cursor.fetchone()
        return res[0] if res else '2026-Odd'
    except:
        return '2026-Odd'
    finally:
        if cursor: cursor.close()
        if conn: conn.close()


# =====================================================================
# 🔑 ROUTE 1: CENTRAL ACCESS LOGIN
# =====================================================================
@app.route('/api/login', methods=['POST'])
def login():
    data = request.json
    email = data.get('email')
    password = data.get('password')

    if not email or not password:
        return jsonify({"error": "Missing mandatory access credentials."}), 400

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("SELECT user_id, email, password_hash, role FROM users WHERE email = %s;", (email,))
        user = cursor.fetchone()

        if not user or user['password_hash'] != password:
            return jsonify({"error": "Invalid email address or passcode sequence."}), 401

        response_data = {
            "user_id": user['user_id'],
            "email": user['email'],
            "role": user['role'],
            "teacher_id": None
        }

        if user['role'] == 'TEACHER':
            cursor.execute("SELECT teacher_id, name FROM teachers WHERE user_id = %s;", (user['user_id'],))
            teacher = cursor.fetchone()
            if teacher:
                response_data["teacher_id"] = teacher['teacher_id']
                response_data["name"] = teacher['name']

        return jsonify(response_data), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()


# =====================================================================
# 📅 ROUTE 2A: GET ASSIGNED SEMESTERS ONLY (filtered by teacher)
# =====================================================================
@app.route('/api/teacher/semesters/<teacher_id>', methods=['GET'])
def get_teacher_semesters(teacher_id):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)

        active_session = get_active_session()
        query = """
            SELECT DISTINCT s.semester
            FROM class_assignments ca
            JOIN subjects s ON ca.subject_id = s.subject_id
            WHERE ca.teacher_id = %s AND ca.academic_session = %s
            ORDER BY s.semester ASC;
        """
        cursor.execute(query, (teacher_id, active_session))
        semesters = cursor.fetchall()
        return jsonify([row['semester'] for row in semesters]), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()

# =====================================================================
# ROUTE: UPDATE COURSE PROGRESS
# =====================================================================
@app.route('/api/class/progress/<int:subject_id>', methods=['POST'])
def update_class_progress(subject_id):
    try:
        data = request.json
        progress = int(data.get('progress', 100))
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("UPDATE subjects SET completion_percentage = %s WHERE subject_id = %s", (progress, subject_id))
        conn.commit()
        
        return jsonify({"message": "Progress updated"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if 'cursor' in locals() and cursor: cursor.close()
        if 'conn' in locals() and conn: conn.close()

# =====================================================================
# 📚 ROUTE 2B: GET ASSIGNED SUBJECTS FOR A TEACHER + SEMESTER
# =====================================================================
@app.route('/api/teacher/subjects/<teacher_id>/<int:semester>', methods=['GET'])
def get_teacher_subjects(teacher_id, semester):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)

        active_session = get_active_session()
        query = """
            SELECT s.subject_id, s.subject_name
            FROM class_assignments ca
            JOIN subjects s ON ca.subject_id = s.subject_id
            WHERE ca.teacher_id = %s AND s.semester = %s AND ca.academic_session = %s
            ORDER BY s.subject_name ASC;
        """
        cursor.execute(query, (teacher_id, semester, active_session))
        subjects = cursor.fetchall()
        return jsonify(subjects), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()
# =====================================================================
# 📚 TEACHER ENDPOINTS: CSV UPLOAD & METRIC UPDATES
# =====================================================================
@app.route('/api/teacher/students/upload', methods=['POST'])
def teacher_upload_students():
    if 'file' not in request.files:
        return jsonify({"error": "No file part in the request."}), 400
    file = request.files['file']
    subject_id = request.form.get('subject_id')
    
    if file.filename == '' or not subject_id:
        return jsonify({"error": "Missing file or subject_id."}), 400
        
    import csv, io
    conn = None
    cursor = None
    try:
        stream = io.StringIO(file.stream.read().decode("UTF-8"), newline=None)
        reader = csv.DictReader(stream)
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        # Get semester for this subject
        cursor.execute("SELECT semester FROM subjects WHERE subject_id = %s;", (subject_id,))
        subject_row = cursor.fetchone()
        if not subject_row:
            return jsonify({"error": "Invalid subject_id."}), 400
        semester = subject_row[0]
            
        inserted = 0
        active_session = get_active_session()
        
        for row in reader:
            student_id = row.get('Student_ID')
            if not student_id:
                continue
                
            student_name = row.get('Student_Name', f"Student {student_id}")
            
            # Default to 0 marks and 0 attendance if not provided
            attendance = float(row.get('Attendance_Percentage', 0.0))
            weekly_study = float(row.get('Weekly_Study_Hours', 10.0))
            lab_marks = float(row.get('Lab_Internal_Marks', 0.0))
            theory_marks = float(row.get('Theory_Internal_Marks', 0.0))
            
            cie1_marks = float(row.get('CIE1_Marks', 0.0)) if row.get('CIE1_Marks') else None
            cie2_marks = float(row.get('CIE2_Marks', 0.0)) if row.get('CIE2_Marks') else None
            attended_classes = int(row.get('Attended_Classes', 0))
            total_classes = int(row.get('Total_Classes', 0))
                
            cursor.execute("DELETE FROM student_records WHERE student_id = %s AND subject_id = %s AND academic_session = %s;", (student_id, subject_id, active_session))
            
            cursor.execute("""
                INSERT INTO student_records (
                    student_id, student_name, semester, subject_id, attendance_percentage,
                    weekly_study_hours, lab_internal_marks, theory_internal_marks, academic_session,
                    cie1_marks, cie2_marks, attended_classes, total_classes
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s);
            """, (
                student_id, student_name, semester, subject_id, attendance,
                weekly_study, lab_marks, theory_marks, active_session, cie1_marks, cie2_marks, attended_classes, total_classes
            ))
            inserted += 1
            
        conn.commit()
        return jsonify({"message": f"Successfully uploaded {inserted} student records to your subject.", "inserted": inserted}), 200
    except Exception as e:
        if conn: conn.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()


@app.route('/api/teacher/student/update', methods=['PUT'])
def teacher_update_student():
    data = request.json or {}
    student_id = data.get('student_id')
    subject_id = data.get('subject_id')
    cie1_marks = data.get('cie1_marks')
    cie2_marks = data.get('cie2_marks')
    attended_classes = data.get('attended_classes')
    total_classes = data.get('total_classes')
    
    if not student_id or not subject_id:
        return jsonify({"error": "Missing student_id or subject_id."}), 400
    
    if attended_classes is not None and total_classes is not None:
        if int(attended_classes) > int(total_classes):
            return jsonify({"error": "Attended classes cannot exceed total classes."}), 400
            
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        updates = []
        params = []
        if cie1_marks is not None:
            updates.append("cie1_marks = %s")
            params.append(cie1_marks)
            
            c1 = float(cie1_marks)
            c2 = float(cie2_marks) if cie2_marks is not None else None
            theory = (c1 + c2) / 2.0 if c2 is not None else c1
            updates.append("theory_internal_marks = %s")
            params.append(theory)
            updates.append("lab_internal_marks = %s")
            params.append(theory)

        if cie2_marks is not None:
            updates.append("cie2_marks = %s")
            params.append(cie2_marks)

        if attended_classes is not None and total_classes is not None:
            updates.append("attended_classes = %s")
            params.append(attended_classes)
            updates.append("total_classes = %s")
            params.append(total_classes)
            att_pct = (float(attended_classes) / float(total_classes)) * 100.0 if float(total_classes) > 0 else 0.0
            updates.append("attendance_percentage = %s")
            params.append(att_pct)
            
        if not updates:
            return jsonify({"error": "No update fields provided."}), 400
            
        active_session = get_active_session()
        params.extend([student_id, subject_id, active_session])
        query = f"UPDATE student_records SET {', '.join(updates)} WHERE student_id = %s AND subject_id = %s AND academic_session = %s"
        
        cursor.execute(query, tuple(params))
        conn.commit()
        return jsonify({"message": "Student record updated successfully."}), 200
    except Exception as e:
        if conn: conn.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()


# =====================================================================
# 🚀 ROUTE 3: BATCH PREDICTION (Powered by edupulse_pipeline.pkl)
# =====================================================================
@app.route('/api/predict/batch', methods=['GET'])
def predict_batch():
    subject_id = request.args.get('subject_id')
    if not subject_id:
        return jsonify({"error": "Missing target subject context."}), 400

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)

        active_session = get_active_session()
        query = """
            SELECT
                sr.student_id,
                sr.student_name,
                st.ug_specialization,
                st.ug_percentage,
                st.entrance_score,
                sr.semester,
                s.subject_name,
                st.sem1_gpa,
                st.sem2_gpa,
                sr.attendance_percentage AS raw_attendance,
                sr.lab_internal_marks AS raw_lab_marks,
                sr.theory_internal_marks AS raw_theory_marks,
                sr.cie1_marks,
                sr.cie2_marks,
                sr.attended_classes,
                sr.total_classes,
                s.completion_percentage,
                
                -- Cold-Start Attendance Imputation
                CASE WHEN sr.total_classes > 0 THEN sr.attendance_percentage
                     ELSE LEAST(100.0, GREATEST(0.0, ROUND(st.ug_percentage, 1)))
                END AS attendance_percentage,
                
                -- Cold-Start Lab Imputation
                CASE WHEN sr.cie1_marks IS NOT NULL THEN sr.lab_internal_marks
                     ELSE LEAST(48.0, GREATEST(0.0, ROUND((st.ug_percentage / 100.0) * 48.0, 1)))
                END AS lab_internal_marks,
                
                -- Cold-Start Theory Imputation
                CASE WHEN sr.cie1_marks IS NOT NULL THEN sr.theory_internal_marks
                     ELSE LEAST(48.0, GREATEST(0.0, ROUND((st.ug_percentage / 100.0) * 48.0, 1)))
                END AS theory_internal_marks,
                
                sr.weekly_study_hours,
                
                st.hackathon_participation,
                st.certifications_count,
                st.backlog_history
            FROM student_records sr
            JOIN subjects s ON sr.subject_id = s.subject_id
            JOIN students st ON sr.student_id = st.student_id
            WHERE sr.subject_id = %s AND sr.academic_session = %s
            ORDER BY sr.student_id ASC;
        """
        cursor.execute(query, (subject_id, active_session))
        roster = cursor.fetchall()

        if not roster:
            return jsonify({"students": []}), 200

        df_data = []
        for row in roster:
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
            })

        df = pd.DataFrame(df_data)
        predicted_scores = ml_pipeline.predict(df)

        processed_students = []
        for i, row in enumerate(roster):
            pred_score = float(predicted_scores[i])
            pred_score = max(min(round(pred_score, 1), 100.0), 0.0)

            if pred_score >= 80.0:
                risk_tier = "Green"
            elif pred_score >= 50.0:
                risk_tier = "Yellow"
            else:
                risk_tier = "Red"

            processed_students.append({
                "student_id": row["student_id"],
                "student_name": row["student_name"],
                "ug_specialization": row["ug_specialization"],
                "ug_percentage": float(row["ug_percentage"]),
                "entrance_score": float(row["entrance_score"]),
                "semester": int(row["semester"]),
                "subject_name": row["subject_name"],
                "sem1_gpa": float(row["sem1_gpa"]),
                "sem2_gpa": float(row["sem2_gpa"]),
                "attendance": float(row["attendance_percentage"]),
                "raw_attendance": float(row["raw_attendance"]) if row["raw_attendance"] is not None else 0.0,
                "weekly_study_hours": float(row["weekly_study_hours"]),

                "hackathon_participation": int(row["hackathon_participation"]),
                "certifications_count": int(row["certifications_count"]),
                "backlog_history": int(row["backlog_history"]),
                "lab_internal_marks": float(row["lab_internal_marks"]),
                "raw_lab_marks": float(row["raw_lab_marks"]) if row["raw_lab_marks"] is not None else 0.0,
                "theory_internal_marks": float(row["theory_internal_marks"]),
                "raw_theory_marks": float(row["raw_theory_marks"]) if row["raw_theory_marks"] is not None else 0.0,
                "cie1_marks": float(row["cie1_marks"]) if row["cie1_marks"] is not None else 0.0,
                "cie2_marks": float(row["cie2_marks"]) if row["cie2_marks"] is not None else 0.0,
                "attended_classes": int(row["attended_classes"]) if row["attended_classes"] is not None else 0,
                "total_classes": int(row["total_classes"]) if row["total_classes"] is not None else 0,
                "completion_percentage": int(row["completion_percentage"]) if row["completion_percentage"] is not None else 100,
                "predicted_score": pred_score,
                "tier": risk_tier
            })

        return jsonify({"students": processed_students}), 200
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()

# =====================================================================
# 🚀 ROUTE 3B: BATCH PREDICTION BY SEMESTER (OVERALL PERFORMANCE)
# =====================================================================
@app.route('/api/predict/batch/semester/<int:semester>', methods=['GET'])
def predict_batch_semester(semester):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        active_session = get_active_session()

        query = """
            SELECT
                sr.student_id,
                sr.student_name,
                st.ug_specialization,
                st.ug_percentage,
                st.entrance_score,
                sr.semester,
                st.sem1_gpa,
                st.sem2_gpa,
                AVG(sr.attendance_percentage) AS attendance_percentage,
                AVG(sr.lab_internal_marks) AS lab_internal_marks,
                AVG(sr.theory_internal_marks) AS theory_internal_marks
            FROM student_records sr
            JOIN students st ON sr.student_id = st.student_id
            WHERE sr.semester = %s AND sr.academic_session = %s
            GROUP BY 
                sr.student_id, sr.student_name, st.ug_specialization, st.ug_percentage,
                st.entrance_score, sr.semester, st.sem1_gpa, st.sem2_gpa
            ORDER BY sr.student_id ASC;
        """
        cursor.execute(query, (semester, active_session))
        roster = cursor.fetchall()

        if not roster:
            return jsonify({"students": []}), 200

        df_data = []
        for row in roster:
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
            })

        import pandas as pd
        df = pd.DataFrame(df_data)
        predicted_scores = ml_pipeline.predict(df)

        processed_students = []
        for i, row in enumerate(roster):
            pred_score = float(predicted_scores[i])
            pred_score = max(min(round(pred_score, 1), 100.0), 0.0)

            if pred_score >= 80.0:
                risk_tier = "Green"
            elif pred_score >= 50.0:
                risk_tier = "Yellow"
            else:
                risk_tier = "Red"

            processed_students.append({
                "student_id": row["student_id"],
                "student_name": row["student_name"],
                "ug_specialization": row["ug_specialization"],
                "ug_percentage": float(row["ug_percentage"]),
                "entrance_score": float(row["entrance_score"]),
                "semester": int(row["semester"]),
                "sem1_gpa": float(row["sem1_gpa"]),
                "sem2_gpa": float(row["sem2_gpa"]),
                "attendance": float(row["attendance_percentage"]) if row["attendance_percentage"] else 0.0,
                "lab_internal_marks": float(row["lab_internal_marks"]) if row["lab_internal_marks"] else 0.0,
                "theory_internal_marks": float(row["theory_internal_marks"]) if row["theory_internal_marks"] else 0.0,
                "predicted_score": pred_score,
                "tier": risk_tier
            })

        return jsonify({"students": processed_students}), 200
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()


# =====================================================================
# 🎛️ ROUTE 4: INDIVIDUAL SIMULATION & INTERVENTION RECOMMENDATION
# =====================================================================
@app.route('/api/predict/simulate', methods=['POST'])
def predict_simulate():
    data = request.json
    student_id = data.get('student_id')
    subject_id = data.get('subject_id')
    
    sim_attendance = data.get('attendance')
    sim_study_hours = data.get('weekly_study_hours')
    sim_theory_internals = data.get('theory_internal_marks')
    sim_lab_internals = data.get('lab_internal_marks')
    target_score = float(data.get('target_score', 40.0))

    if not student_id or not subject_id:
        return jsonify({"error": "Missing student_id or subject_id context."}), 400

    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)

        query = """
            SELECT
                sr.student_id,
                sr.student_name,
                st.ug_specialization,
                st.ug_percentage,
                st.entrance_score,
                sr.semester,
                s.subject_name,
                st.sem1_gpa,
                st.sem2_gpa,
                sr.attendance_percentage AS raw_attendance,
                sr.cie1_marks,
                sr.cie2_marks,
                s.completion_percentage,
                -- Cold-Start Attendance Imputation
                CASE WHEN sr.total_classes > 0 THEN sr.attendance_percentage
                     ELSE LEAST(100.0, GREATEST(0.0, ROUND(st.ug_percentage, 1)))
                END AS attendance_percentage,
                sr.weekly_study_hours,
                
                st.hackathon_participation,
                st.certifications_count,
                st.backlog_history
            FROM student_records sr
            JOIN subjects s ON sr.subject_id = s.subject_id
            JOIN students st ON sr.student_id = st.student_id
            WHERE sr.student_id = %s AND sr.subject_id = %s;
        """
        cursor.execute(query, (student_id, subject_id))
        row = cursor.fetchone()

        if not row:
            return jsonify({"error": "Student record not found."}), 404

        semester = int(row["semester"])
        if semester == 1:
            prior = float(row["ug_percentage"])
        elif semester == 2:
            prior = float(row["sem1_gpa"]) * 10.0
        else:
            prior = float(row["sem2_gpa"]) * 10.0
            
        base_features = {
            "Prior_Academic_Score": prior,
            "Attendance_Percentage": float(row["attendance_percentage"]),
            "CIE1_Marks": float(row["cie1_marks"] if row["cie1_marks"] is not None else 0.0),
            "CIE2_Marks": float(row["cie2_marks"] if row["cie2_marks"] is not None else 0.0),
            "Weekly_Study_Hours": float(row["weekly_study_hours"]),
        }

        baseline_df = pd.DataFrame([base_features])
        baseline_score = float(ml_pipeline.predict(baseline_df)[0])
        baseline_score = max(min(round(baseline_score, 1), 100.0), 0.0)

        sim_features = base_features.copy()
        current_att = float(row["attendance_percentage"])
        current_study = float(row["weekly_study_hours"])
        has_sim_changes = False
        
        if sim_attendance is not None:
            sim_features["Attendance_Percentage"] = float(sim_attendance)
            has_sim_changes = True
        if sim_study_hours is not None:
            sim_features["Weekly_Study_Hours"] = float(sim_study_hours)
            has_sim_changes = True
            
        if has_sim_changes:
            att_diff = sim_features["Attendance_Percentage"] - current_att
            study_diff = sim_features["Weekly_Study_Hours"] - current_study
            delta_factor = (att_diff * 0.4) + (study_diff * 2.0)
            
            sim_features["CIE1_Marks"] = max(0.0, min(50.0, base_features["CIE1_Marks"] + delta_factor * 0.45))
            sim_features["CIE2_Marks"] = max(0.0, min(50.0, base_features["CIE2_Marks"] + delta_factor * 0.42))

        if sim_theory_internals is not None:
            sim_features["CIE2_Marks"] = float(sim_theory_internals)
        if sim_lab_internals is not None:
            sim_features["CIE1_Marks"] = float(sim_lab_internals)

        sim_df = pd.DataFrame([sim_features])
        simulated_score = float(ml_pipeline.predict(sim_df)[0])
        simulated_score = max(min(round(simulated_score, 1), 100.0), 0.0)

        advice = ""
        achieved = False
        optimal_att_inc = 0.0
        optimal_study_inc = 0.0

        if baseline_score >= target_score:
            advice = f"Good Standing: The student's current predicted final percentage ({baseline_score}%) already meets or exceeds the target threshold of {target_score}%."
            achieved = True
        else:
            search_space = []
            att_limit = int(100.0 - current_att)
            
            for study_inc in range(0, 16):
                for att_inc in range(0, max(1, att_limit + 1), 2):
                    search_space.append((study_inc, att_inc))
            
            if search_space:
                search_rows = []
                for study_inc, att_inc in search_space:
                    candidate = base_features.copy()
                    new_att = min(current_att + att_inc, 100.0)
                    new_study = min(current_study + study_inc, 35.0)
                    
                    candidate["Attendance_Percentage"] = new_att
                    candidate["Weekly_Study_Hours"] = new_study
                    
                    delta_factor = (att_inc * 0.4) + (study_inc * 2.0)
                    candidate["CIE1_Marks"] = max(0.0, min(50.0, base_features["CIE1_Marks"] + delta_factor * 0.45))
                    candidate["CIE2_Marks"] = max(0.0, min(50.0, base_features["CIE2_Marks"] + delta_factor * 0.42))
                    
                    search_rows.append(candidate)
                
                search_df = pd.DataFrame(search_rows)
                search_preds = ml_pipeline.predict(search_df)
                
                best_option = None
                min_cost = float('inf')
                
                for idx, pred in enumerate(search_preds):
                    if pred >= target_score:
                        study_inc, att_inc = search_space[idx]
                        cost = study_inc * 2.0 + att_inc * 0.5
                        if cost < min_cost:
                            min_cost = cost
                            best_option = (study_inc, att_inc, float(pred))
                
                if best_option:
                    optimal_study_inc, optimal_att_inc, expected_score = best_option
                    achieved = True
                    
                    parts = []
                    if optimal_att_inc > 0:
                        parts.append(f"increase attendance by {optimal_att_inc}%")
                    if optimal_study_inc > 0:
                        parts.append(f"study {optimal_study_inc} more hours per week")
                    
                    if parts:
                        advice = f"Action Required: To achieve the target score of {target_score}%, this student must " + " and ".join(parts) + f". (Projected final score: {round(expected_score, 1)}%)"
                    else:
                        advice = f"Action Required: Small combined adjustments can help this student achieve the target score."
                else:
                    max_features = base_features.copy()
                    max_features["Attendance_Percentage"] = 100.0
                    max_features["Weekly_Study_Hours"] = 35.0
                    
                    max_delta = ((100.0 - current_att) * 0.4) + ((35.0 - current_study) * 2.0)
                    max_features["CIE1_Marks"] = max(0.0, min(50.0, base_features["CIE1_Marks"] + max_delta * 0.45))
                    max_features["CIE2_Marks"] = max(0.0, min(50.0, base_features["CIE2_Marks"] + max_delta * 0.42))
                    
                    max_pred = float(ml_pipeline.predict(pd.DataFrame([max_features]))[0])
                    max_pred = max(min(round(max_pred, 1), 100.0), 0.0)
                    
                    advice = f"Critical Advice: Even with maximum attendance (100%) and study hours (35 hrs/wk), the model predicts a final score of {max_pred}%, which does not reach the target of {target_score}%. Immediate personal faculty tutoring is recommended."

        return jsonify({
            "student_id": student_id,
            "student_name": row["student_name"],
            "baseline_predicted_score": baseline_score,
            "simulated_predicted_score": simulated_score,
            "advice": advice,
            "achieved": achieved,
            "optimal_study_increment": optimal_study_inc,
            "optimal_attendance_increment": optimal_att_inc
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()


# =====================================================================
# 🧠 ROUTE 4.5: PEER STUDY GROUP CLUSTERING (K-MEANS)
# =====================================================================
@app.route('/api/predict/cluster/<int:subject_id>', methods=['GET'])
def get_study_groups(subject_id):
    active_session = get_active_session()
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)

        query = """
            SELECT
                sr.student_id,
                sr.student_name,
                st.ug_specialization,
                st.ug_percentage,
                st.entrance_score,
                sr.semester,
                s.subject_name,
                st.sem1_gpa,
                st.sem2_gpa,
                sr.attendance_percentage AS raw_attendance,
                sr.lab_internal_marks AS raw_lab_marks,
                sr.theory_internal_marks AS raw_theory_marks,
                sr.cie1_marks,
                sr.cie2_marks,
                s.completion_percentage,
                CASE WHEN sr.total_classes > 0 THEN sr.attendance_percentage ELSE LEAST(100.0, GREATEST(0.0, ROUND(st.ug_percentage, 1))) END AS attendance_percentage,
                CASE WHEN sr.cie1_marks IS NOT NULL THEN sr.lab_internal_marks ELSE LEAST(48.0, GREATEST(0.0, ROUND((st.ug_percentage / 100.0) * 48.0, 1))) END AS lab_internal_marks,
                CASE WHEN sr.cie1_marks IS NOT NULL THEN sr.theory_internal_marks ELSE LEAST(48.0, GREATEST(0.0, ROUND((st.ug_percentage / 100.0) * 48.0, 1))) END AS theory_internal_marks,
                sr.weekly_study_hours,
                
                st.hackathon_participation,
                st.certifications_count,
                st.backlog_history
            FROM student_records sr
            JOIN subjects s ON sr.subject_id = s.subject_id
            JOIN students st ON sr.student_id = st.student_id
            WHERE sr.subject_id = %s AND sr.academic_session = %s
            ORDER BY sr.student_id ASC;
        """
        cursor.execute(query, (subject_id, active_session))
        roster = cursor.fetchall()

        if not roster:
            return jsonify({"error": "No students found for clustering."}), 404

        df_data = []
        for row in roster:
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
            })

        df = pd.DataFrame(df_data)
        predicted_scores = ml_pipeline.predict(df)

        # Extract features for clustering: Predicted Score and Platform Engagement
        cluster_data = []
        for i, row in enumerate(roster):
            score = max(min(round(float(predicted_scores[i]), 1), 100.0), 0.0)
            engagement = 0
            cluster_data.append([score, engagement])

        X = pd.DataFrame(cluster_data, columns=['Score', 'Engagement'])
        
        n_clusters = min(4, len(X))
        if n_clusters < 2:
             return jsonify({"error": "Not enough students to cluster."}), 400

        kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
        labels = kmeans.fit_predict(X)

        clusters = {i: [] for i in range(n_clusters)}
        for i, label in enumerate(labels):
            clusters[int(label)].append({
                "student_id": roster[i]["student_id"],
                "student_name": roster[i]["student_name"],
                "predicted_score": cluster_data[i][0]
            })

        # Calculate average score per cluster to sort them semantically
        sorted_clusters = []
        for k, v in clusters.items():
            avg = sum([s['predicted_score'] for s in v]) / len(v) if len(v) > 0 else 0
            sorted_clusters.append({"cluster_id": k, "avg_score": avg, "students": v})
            
        sorted_clusters.sort(key=lambda x: x["avg_score"], reverse=True)
        
        # Map to human-readable names
        names = ["Advanced Cohort", "Proficient Group", "Balanced Group", "Needs Support"]
        result = []
        for i, c in enumerate(sorted_clusters):
            result.append({
                "group_name": names[i] if i < len(names) else f"Group {i+1}",
                "students": c["students"],
                "avg_score": round(c["avg_score"], 1)
            })

        return jsonify({"study_groups": result}), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()


# =====================================================================
# 👤 ROUTE 5: INDIVIDUAL STUDENT FULL PROFILE
# =====================================================================
@app.route('/api/student/profile/<student_id>/<int:subject_id>', methods=['GET'])
def get_student_profile(student_id, subject_id):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)

        query = """
            SELECT
                sr.student_id,
                sr.student_name,
                st.ug_specialization,
                st.ug_percentage,
                st.entrance_score,
                sr.semester,
                s.subject_name,
                st.sem1_gpa,
                st.sem2_gpa,
                sr.attendance_percentage AS raw_attendance,
                sr.lab_internal_marks AS raw_lab_marks,
                sr.theory_internal_marks AS raw_theory_marks,
                sr.cie1_marks,
                sr.cie2_marks,
                sr.attended_classes,
                sr.total_classes,
                s.completion_percentage,
                
                -- Cold-Start Attendance Imputation
                CASE WHEN sr.total_classes > 0 THEN sr.attendance_percentage
                     ELSE LEAST(100.0, GREATEST(0.0, ROUND(st.ug_percentage, 1)))
                END AS attendance_percentage,
                
                -- Cold-Start Lab Imputation
                CASE WHEN sr.cie1_marks IS NOT NULL THEN sr.lab_internal_marks
                     ELSE LEAST(48.0, GREATEST(0.0, ROUND((st.ug_percentage / 100.0) * 48.0, 1)))
                END AS lab_internal_marks,
                
                -- Cold-Start Theory Imputation
                CASE WHEN sr.cie1_marks IS NOT NULL THEN sr.theory_internal_marks
                     ELSE LEAST(48.0, GREATEST(0.0, ROUND((st.ug_percentage / 100.0) * 48.0, 1)))
                END AS theory_internal_marks,
                
                sr.weekly_study_hours,
                
                st.hackathon_participation,
                st.certifications_count,
                st.backlog_history
            FROM student_records sr
            JOIN subjects s ON sr.subject_id = s.subject_id
            JOIN students st ON sr.student_id = st.student_id
            WHERE sr.student_id = %s AND sr.subject_id = %s;
        """
        cursor.execute(query, (student_id, subject_id))
        row = cursor.fetchone()

        if not row:
            return jsonify({"error": "Student record not found."}), 404

        features = {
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
        }

        pred_score = float(ml_pipeline.predict(pd.DataFrame([features]))[0])
        pred_score = max(min(round(pred_score, 1), 100.0), 0.0)

        if pred_score >= 80.0:
            tier = "Green"
        elif pred_score >= 50.0:
            tier = "Yellow"
        else:
            tier = "Red"

        radar = {
            "attendance":   round(float(row["attendance_percentage"]), 1),
            "study_hours":  round(min(float(row["weekly_study_hours"]) / 35.0 * 100, 100), 1),
            "lab_marks":    round(float(row["lab_internal_marks"]) / 48.0 * 100, 1),
            "theory_marks": round(float(row["theory_internal_marks"]) / 48.0 * 100, 1),
            "engagement": 0,
            "academics":    round((float(row["ug_percentage"]) + float(row["entrance_score"])) / 2, 1)
        }

        radar_labels = {
            "attendance":   "Attendance",
            "study_hours":  "Study Hours",
            "lab_marks":    "Lab Internals",
            "theory_marks": "Theory Internals",
            "engagement":   "Platform Engagement",
            "academics":    "Academic Background"
        }

        sorted_radar = sorted(radar.items(), key=lambda x: x[1])
        weakest_key  = sorted_radar[0][0]
        strongest_key = sorted_radar[-1][0]

        weakness_advice = {
            "attendance":   "Attendance is critically low. Consistent class presence is the single highest-impact change this student can make.",
            "study_hours":  "Weekly study hours are insufficient. Increasing self-study by even 3 hours/week typically yields measurable improvement.",
            "lab_marks":    "Lab internal marks are weak, suggesting gaps in practical application. Recommend extra lab sessions.",
            "theory_marks": "Theory internal marks are low. The student should focus on revision of core concepts before the final exam.",
            "engagement":   "Platform engagement is low. Encourage the student to utilize online resources, practice tests, and study tools.",
            "academics":    "Academic background (UG & Entrance) is below par, meaning the student may need foundational support."
        }

        return jsonify({
            "student_id":    row["student_id"],
            "student_name":  row["student_name"],
            "ug_spec":       row["ug_specialization"],
            "ug_percentage": float(row["ug_percentage"]),
            "entrance_score": float(row["entrance_score"]),
            "semester":      int(row["semester"]),
            "subject_name":  row["subject_name"],
            "sem1_gpa":      float(row["sem1_gpa"]),
            "sem2_gpa":      float(row["sem2_gpa"]),
            "attendance":    float(row["attendance_percentage"]),
            "raw_attendance": float(row["raw_attendance"]) if row["raw_attendance"] is not None else 0.0,
            "study_hours":   float(row["weekly_study_hours"]),
            "platform_score": 0,
            "hackathon":     int(row["hackathon_participation"]),
            "certifications": int(row["certifications_count"]),
            "backlogs":      int(row["backlog_history"]),
            "lab_marks":     float(row["lab_internal_marks"]),
            "raw_lab_marks": float(row["raw_lab_marks"]) if row["raw_lab_marks"] is not None else 0.0,
            "theory_marks":  float(row["theory_internal_marks"]),
            "raw_theory_marks": float(row["raw_theory_marks"]) if row["raw_theory_marks"] is not None else 0.0,
            "completion_percentage": int(row["completion_percentage"]) if row["completion_percentage"] is not None else 100,
            "predicted_score": pred_score,
            "tier":           tier,
            "radar":          radar,
            "strongest_area": radar_labels[strongest_key],
            "weakest_area":   radar_labels[weakest_key],
            "weakness_advice": weakness_advice[weakest_key]
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()


# =====================================================================
# 📊 ROUTE 6: CLASS-WIDE ANALYTICS & SMART INSIGHTS
# =====================================================================
@app.route('/api/class/analytics/<int:subject_id>', methods=['GET'])
def get_class_analytics(subject_id):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)

        query = """
            SELECT 
                sr.student_id,
                sr.student_name,
                st.ug_specialization,
                st.ug_percentage,
                st.entrance_score,
                sr.semester,
                s.subject_name,
                st.sem1_gpa,
                st.sem2_gpa,
                sr.attendance_percentage AS raw_attendance,
                sr.lab_internal_marks AS raw_lab_marks,
                sr.theory_internal_marks AS raw_theory_marks,
                sr.cie1_marks,
                sr.cie2_marks,
                s.completion_percentage,
                -- Cold-Start Attendance Imputation
                CASE WHEN sr.total_classes > 0 THEN sr.attendance_percentage
                     ELSE LEAST(100.0, GREATEST(0.0, ROUND(st.ug_percentage, 1)))
                END AS attendance_percentage,
                
                -- Cold-Start Lab Imputation
                CASE WHEN sr.cie1_marks IS NOT NULL THEN sr.lab_internal_marks
                     ELSE LEAST(48.0, GREATEST(0.0, ROUND((st.ug_percentage / 100.0) * 48.0, 1)))
                END AS lab_internal_marks,
                
                -- Cold-Start Theory Imputation
                CASE WHEN sr.cie1_marks IS NOT NULL THEN sr.theory_internal_marks
                     ELSE LEAST(48.0, GREATEST(0.0, ROUND((st.ug_percentage / 100.0) * 48.0, 1)))
                END AS theory_internal_marks,
                sr.weekly_study_hours,
                
                st.hackathon_participation,
                st.certifications_count,
                st.backlog_history
            FROM student_records sr
            JOIN subjects s ON sr.subject_id = s.subject_id
            JOIN students st ON sr.student_id = st.student_id
            WHERE sr.subject_id = %s;
        """
        cursor.execute(query, (subject_id,))
        rows = cursor.fetchall()

        if not rows:
            return jsonify({"error": "No students found."}), 404

        df_data = []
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
            })

        df = pd.DataFrame(df_data)
        preds = ml_pipeline.predict(df)

        scores = []
        for i, row in enumerate(rows):
            score = max(min(round(float(preds[i]), 1), 100.0), 0.0)
            scores.append({
                "student_id": row["student_id"],
                "student_name": row["student_name"],
                "score": score,
                "attendance": float(row["attendance_percentage"])
            })

        all_scores = [s["score"] for s in scores]

        buckets = {
            "0-5": 0, "6-10": 0, "11-15": 0, "16-20": 0, "21-25": 0,
            "26-30": 0, "31-35": 0, "36-40": 0, "41-45": 0, "46-50": 0
        }
        for sc in all_scores:
            sc_50 = sc / 2.0
            if sc_50 <= 5: buckets["0-5"] += 1
            elif sc_50 <= 10: buckets["6-10"] += 1
            elif sc_50 <= 15: buckets["11-15"] += 1
            elif sc_50 <= 20: buckets["16-20"] += 1
            elif sc_50 <= 25: buckets["21-25"] += 1
            elif sc_50 <= 30: buckets["26-30"] += 1
            elif sc_50 <= 35: buckets["31-35"] += 1
            elif sc_50 <= 40: buckets["36-40"] += 1
            elif sc_50 <= 45: buckets["41-45"] += 1
            else: buckets["46-50"] += 1

        avg_score = round(sum(all_scores) / len(all_scores), 1)
        green_count  = sum(1 for s in all_scores if s >= 80)
        yellow_count = sum(1 for s in all_scores if 50 <= s < 80)
        red_count    = sum(1 for s in all_scores if s < 50)

        sorted_scores = sorted(scores, key=lambda x: x["score"], reverse=True)
        top5    = sorted_scores[:5]
        bottom5 = sorted_scores[-5:][::-1]

        saveable_count = 0
        for i, row in enumerate(rows):
            if preds[i] < 50:
                current_att   = float(row["attendance_percentage"])
                current_study = float(row["weekly_study_hours"])
                test_features = df_data[i].copy()
                test_features["Attendance_Percentage"] = min(current_att + 10, 100.0)
                test_features["Weekly_Study_Hours"]    = min(current_study + 5, 35.0)
                boost_score = float(ml_pipeline.predict(pd.DataFrame([test_features]))[0])
                if boost_score >= 50:
                    saveable_count += 1

        avg_att = round(sum(float(r["attendance_percentage"]) for r in rows) / len(rows), 1)
        avg_study = round(sum(float(r["weekly_study_hours"]) for r in rows) / len(rows), 1)

        insights = []
        if saveable_count > 0:
            insights.append(f"{saveable_count} at-risk student(s) can reach a passing score of 50% with just +10% attendance and +5 study hours/week — immediate low-effort intervention recommended.")
        if avg_att < 75:
            insights.append(f"Class average attendance is {avg_att}% — below the recommended 75%. A targeted attendance drive could significantly improve cohort performance.")
        if red_count > 0:
            pct = round(red_count / len(all_scores) * 100)
            insights.append(f"{pct}% of this cohort ({red_count} students) are in the critical red zone — predicted below 50%.")
        if avg_score >= 70:
            insights.append(f"This class is performing well overall with an average predicted score of {avg_score}%. Focus on pushing the yellow-tier students into green.")
        if not insights:
            insights.append(f"Class is performing with an average predicted score of {avg_score}%. Monitor yellow-tier students closely.")

        return jsonify({
            "total": len(scores),
            "avg_score": avg_score,
            "avg_attendance": avg_att,
            "avg_study_hours": avg_study,
            "green": green_count,
            "yellow": yellow_count,
            "red": red_count,
            "distribution": buckets,
            "top_performers": top5,
            "at_risk": bottom5,
            "insights": insights,
            "saveable_count": saveable_count
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()

# =====================================================================
# 📊 ADMIN STRATEGIC OVERVIEW COUNTS
# =====================================================================
@app.route('/api/admin/counts', methods=['GET'])
def get_admin_counts():
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT COUNT(*) FROM users;")
        users = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM teachers;")
        teachers = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM subjects;")
        subjects = cursor.fetchone()[0]
        
        cursor.execute("SELECT COUNT(*) FROM student_records;")
        students = cursor.fetchone()[0]
        
        cursor.close()
        conn.close()
        return jsonify({
            "users": users,
            "teachers": teachers,
            "subjects": subjects,
            "students": students
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =====================================================================
# 👥 ADMIN USER MANAGEMENT ROUTE
# =====================================================================
@app.route('/api/admin/users', methods=['GET', 'POST'])
def manage_users():
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    
    if request.method == 'GET':
        cursor.execute("SELECT user_id, email, role FROM users ORDER BY user_id DESC;")
        users = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify(users), 200
        
    elif request.method == 'POST':
        data = request.json
        email = data.get('email')
        password = data.get('password')
        role = data.get('role', 'TEACHER')
        try:
            cursor.execute(
                "INSERT INTO users (email, password_hash, role) VALUES (%s, %s, %s) RETURNING user_id, email, role;",
                (email, password, role)
            )
            new_user = cursor.fetchone()
            conn.commit()
            return jsonify(new_user), 201
        except Exception as e:
            conn.rollback()
            return jsonify({"error": str(e)}), 400
        finally:
            cursor.close()
            conn.close()


# =====================================================================
# 👨‍🏫 ADMIN TEACHER PROFILE MANAGEMENT 
# =====================================================================
@app.route('/api/admin/teachers', methods=['GET', 'POST'])
def manage_teachers():
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    
    if request.method == 'GET':
        cursor.execute("SELECT teacher_id, user_id, name, department FROM teachers ORDER BY teacher_id DESC;")
        teachers = cursor.fetchall()
        cursor.close()
        conn.close()
        return jsonify(teachers), 200
        
    elif request.method == 'POST':
        data = request.json
        email = data.get('email')
        password = data.get('password')
        name = data.get('name')
        dept = data.get('department')
        
        if not email or not password or not name or not dept:
            return jsonify({"error": "Missing required fields: email, password, name, or department."}), 400
        
        # Auto-generate a teacher_id
        import uuid
        teacher_id = "F-" + str(uuid.uuid4())[:8]
        
        try:
            # 1. Create User
            cursor.execute(
                "INSERT INTO users (email, password_hash, role) VALUES (%s, %s, %s) RETURNING user_id;",
                (email, password, 'TEACHER')
            )
            user_row = cursor.fetchone()
            if not user_row:
                raise Exception("Failed to create user account.")
            user_id = user_row['user_id']
            
            # 2. Create Teacher Profile
            cursor.execute(
                "INSERT INTO teachers (teacher_id, user_id, name, department) VALUES (%s, %s, %s, %s) RETURNING teacher_id, name, department;",
                (teacher_id, user_id, name, dept)
            )
            new_teacher = cursor.fetchone()
            conn.commit()
            return jsonify(new_teacher), 201
        except Exception as e:
            conn.rollback()
            return jsonify({"error": str(e)}), 400
        finally:
            cursor.close()
            conn.close()


# =====================================================================
# 🎓 ADMIN STUDENT PERFORMANCE RECORDS MATRIX
# =====================================================================
@app.route('/api/admin/students', methods=['GET', 'POST'])
def manage_students():
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    
    active_session = get_active_session()
    
    if request.method == 'GET':
        cursor.execute("""
            SELECT sr.record_id, sr.student_id, sr.student_name, s.ug_specialization, sr.semester, sr.subject_id, sr.attendance_percentage,
                   s.ug_percentage, s.sem1_gpa, s.sem2_gpa, s.sem3_gpa, sr.cie1_marks, sr.cie2_marks, sr.weekly_study_hours
            FROM student_records sr
            JOIN students s ON sr.student_id = s.student_id
            WHERE sr.academic_session = %s ORDER BY sr.record_id DESC LIMIT 100;
        """, (active_session,))
        students = cursor.fetchall()
        
        # Calculate predicted score for each student
        import pandas as pd
        for s in students:
            sem = s['semester']
            if sem == 1:
                prior = float(s['ug_percentage'])
            elif sem == 2:
                prior = float(s['sem1_gpa']) * 10.0
            else:
                prior = float(s['sem2_gpa']) * 10.0
                
            df = pd.DataFrame([{
                'Prior_Academic_Score': prior,
                'Attendance_Percentage': float(s['attendance_percentage']) if s['attendance_percentage'] is not None else 100.0,
                'CIE1_Marks': float(s['cie1_marks'] if s['cie1_marks'] is not None else 0.0),
                'CIE2_Marks': float(s['cie2_marks'] if s['cie2_marks'] is not None else 0.0),
                'Weekly_Study_Hours': float(s['weekly_study_hours'] if s['weekly_study_hours'] is not None else 10.0),
            }])
            s['predicted_score'] = ml_pipeline.predict(df)[0]
            
        cursor.close()
        conn.close()
        return jsonify(students), 200
        
    elif request.method == 'POST':
        data = request.json
        student_id = data.get('student_id')
        student_name = data.get('student_name')
        semester = int(data.get('semester', 1))
        subject_id = int(data.get('subject_id'))
        
        try:
            cursor.execute("""
                INSERT INTO student_records (
                    student_id, student_name, ug_specialization, ug_percentage, entrance_score,
                    semester, subject_id, sem1_gpa, sem2_gpa, attendance_percentage,
                    weekly_study_hours,  hackathon_participation,
                    certifications_count, backlog_history, lab_internal_marks, theory_internal_marks, academic_session
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING record_id, student_id, student_name;
            """, (
                student_id, student_name, data.get('ug_specialization', 'Computer Science'),
                float(data.get('ug_percentage', 70.0)), float(data.get('entrance_score', 75.0)),
                semester, subject_id, float(data.get('sem1_gpa', 7.5)), float(data.get('sem2_gpa', 7.5)),
                float(data.get('attendance_percentage', 80.0)), float(data.get('weekly_study_hours', 10.0)),
                 int(data.get('hackathon_participation', 0)),
                int(data.get('certifications_count', 0)), int(data.get('backlog_history', 0)),
                float(data.get('lab_internal_marks', 35.0)), float(data.get('theory_internal_marks', 35.0)), active_session
            ))
            new_student = cursor.fetchone()
            conn.commit()
            return jsonify(new_student), 201
        except Exception as e:
            conn.rollback()
            return jsonify({"error": str(e)}), 400
        finally:
            cursor.close()
            conn.close()


# =====================================================================
# 🗑️ ADMIN DELETION ACTIONS
# =====================================================================
@app.route('/api/admin/students/<int:record_id>', methods=['DELETE'])
def delete_student(record_id):
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM student_records WHERE record_id = %s;", (record_id,))
        conn.commit()
        cursor.close()
        conn.close()
        return jsonify({"message": "Student record dropped successfully"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =====================================================================
# 📚 ADMIN SUBJECT LIST MANAGEMENT
# =====================================================================
@app.route('/api/admin/subjects', methods=['GET', 'POST'])
def get_admin_subjects():
    conn = get_db_connection()
    cursor = conn.cursor(cursor_factory=RealDictCursor)
    
    if request.method == 'GET':
        try:
            cursor.execute("SELECT subject_id, subject_name, semester FROM subjects ORDER BY subject_id DESC;")
            subs = cursor.fetchall()
            cursor.close()
            conn.close()
            return jsonify(subs), 200
        except Exception as e:
            return jsonify({"error": str(e)}), 500
            
    elif request.method == 'POST':
        data = request.json or {}
        subject_name = data.get('subject_name')
        semester = data.get('semester')
        if not subject_name or not semester:
            return jsonify({"error": "Missing subject_name or semester"}), 400
            
        try:
            cursor.execute(
                "INSERT INTO subjects (subject_name, semester) VALUES (%s, %s) RETURNING subject_id, subject_name, semester;",
                (subject_name, semester)
            )
            new_subject = cursor.fetchone()
            conn.commit()
            return jsonify(new_subject), 201
        except Exception as e:
            conn.rollback()
            return jsonify({"error": str(e)}), 400
        finally:
            cursor.close()
            conn.close()

# =====================================================================
# 🛠️ NEW ENDPOINTS: SYSTEM OPERATIONS, CIE ENTRY & ADMIN SUITE
# =====================================================================

@app.route('/api/subjects/<int:subject_id>/progress', methods=['GET'])
def get_subject_progress(subject_id):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT completion_percentage FROM subjects WHERE subject_id = %s;", (subject_id,))
        row = cursor.fetchone()
        if not row:
            return jsonify({"error": "Subject not found."}), 404
        return jsonify({"completion_percentage": row[0]}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()

@app.route('/api/subjects/<int:subject_id>/progress', methods=['POST'])
def update_subject_progress(subject_id):
    data = request.json or {}
    pct = data.get('completion_percentage')
    if pct is None:
        return jsonify({"error": "Missing completion_percentage."}), 400
    try:
        pct = int(pct)
        if pct < 10 or pct > 100:
            return jsonify({"error": "Progress must be between 10 and 100."}), 400
    except ValueError:
        return jsonify({"error": "Invalid completion_percentage."}), 400
        
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE subjects SET completion_percentage = %s WHERE subject_id = %s RETURNING subject_id;", (pct, subject_id))
        row = cursor.fetchone()
        if not row:
            return jsonify({"error": "Subject not found."}), 404
        conn.commit()
        return jsonify({"message": "Subject progress updated successfully.", "completion_percentage": pct}), 200
    except Exception as e:
        if conn: conn.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()



@app.route('/api/admin/semesters', methods=['GET'])
def admin_get_semesters():
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        active_session = get_active_session().lower()
        is_odd = "odd" in active_session
        is_even = "even" in active_session
        
        cursor.execute("SELECT DISTINCT semester FROM subjects ORDER BY semester ASC;")
        sems = [row[0] for row in cursor.fetchall()]
        
        if is_odd and not is_even:
            sems = [s for s in sems if s % 2 != 0]
        elif is_even and not is_odd:
            sems = [s for s in sems if s % 2 == 0]
            
        return jsonify(sems), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()

@app.route('/api/admin/subjects/<int:semester>', methods=['GET'])
def admin_get_subjects(semester):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("SELECT subject_id, subject_name FROM subjects WHERE semester = %s ORDER BY subject_name ASC;", (semester,))
        subs = cursor.fetchall()
        return jsonify(subs), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()

@app.route('/api/admin/teachers/<teacher_id>', methods=['PUT'])
def admin_update_teacher(teacher_id):
    data = request.json or {}
    name = data.get('name')
    dept = data.get('department')
    user_id = data.get('user_id')
    
    if not name or not dept:
        return jsonify({"error": "Missing teacher name or department."}), 400
        
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        
        if user_id is not None:
            cursor.execute("SELECT user_id FROM users WHERE user_id = %s;", (user_id,))
            if not cursor.fetchone():
                return jsonify({"error": f"Associated User ID {user_id} does not exist."}), 404
                
        cursor.execute("""
            UPDATE teachers 
            SET name = %s, department = %s, user_id = %s 
            WHERE teacher_id = %s 
            RETURNING teacher_id, name, department, user_id;
        """, (name, dept, user_id, teacher_id))
        updated = cursor.fetchone()
        if not updated:
            return jsonify({"error": "Teacher not found."}), 404
            
        conn.commit()
        return jsonify(updated), 200
    except Exception as e:
        if conn: conn.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()

@app.route('/api/admin/teachers/<teacher_id>', methods=['DELETE'])
def admin_delete_teacher(teacher_id):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("SELECT user_id FROM teachers WHERE teacher_id = %s;", (teacher_id,))
        row = cursor.fetchone()
        if not row:
            return jsonify({"error": "Teacher not found."}), 404
        user_id = row[0]
        
        cursor.execute("DELETE FROM class_assignments WHERE teacher_id = %s;", (teacher_id,))
        cursor.execute("DELETE FROM teachers WHERE teacher_id = %s;", (teacher_id,))
        cursor.execute("DELETE FROM users WHERE user_id = %s;", (user_id,))
        conn.commit()
        return jsonify({"message": "Faculty profile and login account dropped successfully."}), 200
    except Exception as e:
        if conn: conn.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()

@app.route('/api/admin/assignments', methods=['GET'])
def admin_get_assignments():
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        active_session = get_active_session()
        query = """
            SELECT ca.assignment_id, ca.teacher_id, ca.subject_id, t.name AS teacher_name, s.subject_name, s.semester
            FROM class_assignments ca
            LEFT JOIN teachers t ON ca.teacher_id = t.teacher_id
            LEFT JOIN subjects s ON ca.subject_id = s.subject_id
            WHERE ca.academic_session = %s
            ORDER BY ca.assignment_id DESC;
        """
        cursor.execute(query, (active_session,))
        rows = cursor.fetchall()
        return jsonify(rows), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()

@app.route('/api/admin/assignments', methods=['POST'])
def admin_create_assignment():
    data = request.json or {}
    teacher_id = data.get('teacher_id')
    subject_id = data.get('subject_id')
    if not teacher_id or subject_id is None:
        return jsonify({"error": "Missing teacher_id or subject_id."}), 400
        
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        active_session = get_active_session()
        
        cursor.execute("SELECT assignment_id FROM class_assignments WHERE teacher_id = %s AND subject_id = %s AND academic_session = %s;", (teacher_id, subject_id, active_session))
        if cursor.fetchone():
            return jsonify({"error": "This teacher is already assigned to this subject for the current session."}), 400
            
        cursor.execute("""
            INSERT INTO class_assignments (teacher_id, subject_id, academic_session) 
            VALUES (%s, %s, %s) 
            RETURNING assignment_id, teacher_id, subject_id;
        """, (teacher_id, subject_id, active_session))
        new_assign = cursor.fetchone()
        conn.commit()
        return jsonify(new_assign), 201
    except Exception as e:
        if conn: conn.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()

@app.route('/api/admin/assignments/<int:assignment_id>', methods=['DELETE'])
def admin_delete_assignment(assignment_id):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM class_assignments WHERE assignment_id = %s;", (assignment_id,))
        conn.commit()
        return jsonify({"message": "Assignment dropped successfully."}), 200
    except Exception as e:
        if conn: conn.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()

@app.route('/api/admin/students/upload', methods=['POST'])
def admin_upload_students():
    if 'file' not in request.files:
        return jsonify({"error": "No file part in the request."}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({"error": "No selected file."}), 400
        
    import csv
    import io
    
    conn = None
    cursor = None
    try:
        stream = io.StringIO(file.stream.read().decode("UTF-8"), newline=None)
        reader = csv.DictReader(stream)
        
        conn = get_db_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT student_id, current_semester FROM students;")
        student_sem_map = {row[0]: row[1] for row in cursor.fetchall()}
        
        cursor.execute("SELECT subject_id, LOWER(subject_name), semester FROM subjects;")
        subject_map = {}
        for sid, sname, sem in cursor.fetchall():
            subject_map[(sname, sem)] = sid
            
        active_session = get_active_session()
        
        cursor.execute("""
            INSERT INTO upload_history (filename, semester, records_inserted, academic_session)
            VALUES (%s, %s, %s, %s) RETURNING batch_id;
        """, (file.filename, 1, 0, active_session))
        batch_id = cursor.fetchone()[0]
        
        student_sem_map = {}
        inserted = 0
        skipped = 0
        last_seen_semester = 1
        
        import json
        mapping_str = request.form.get('mapping')
        mapping = {}
        if mapping_str:
            try:
                mapping = json.loads(mapping_str)
            except Exception:
                pass
                
        col_rollno = mapping.get('RollNo', 'RollNo')
        col_name = mapping.get('Name', 'Name')
        col_semester = mapping.get('Semester', 'Semester')
        col_prev_score = mapping.get('Previous_Score', 'Previous_Score')
        col_study_hours = mapping.get('Weekly_Study_Hours', 'Weekly_Study_Hours')
        
        for row in reader:
            student_id = row.get(col_rollno, '').strip()
            if not student_id and col_rollno == 'RollNo':
                student_id = row.get('Student_ID', '').strip()
                
            student_name = row.get(col_name, '').strip()
            if not student_name and col_name == 'Name':
                student_name = row.get('Student_Name', '').strip()
            
            # Parse semester
            try:
                semester = int(row.get(col_semester, 1))
            except:
                semester = 1
                
            # If student previously existed in a higher semester, skip 
            cursor.execute("SELECT current_semester FROM students WHERE student_id = %s;", (student_id,))
            res = cursor.fetchone()
            if res:
                db_sem = res[0]
                if semester < db_sem:
                    skipped += 1
                    continue
                    
            try:
                previous_score = float(row.get(col_prev_score, 0.0))
            except ValueError:
                previous_score = 0.0
                
            try:
                study_hours = float(row.get(col_study_hours, 10.0))
            except ValueError:
                study_hours = 10.0
            
            ug_percentage = previous_score if semester == 1 else 0.0
            sem1_gpa = previous_score if semester == 2 else 0.0
            sem2_gpa = previous_score if semester == 3 else 0.0
            sem3_gpa = previous_score if semester >= 4 else 0.0
            
            cursor.execute("""
                INSERT INTO students (
                    student_id, name, current_semester, ug_percentage, 
                    sem1_gpa, sem2_gpa, sem3_gpa, entrance_score, 
                    hackathon_participation, certifications_count, backlog_history
                ) VALUES (%s, %s, %s, %s, %s, %s, %s, 0, 0, 0, 0)
                ON CONFLICT (student_id) DO UPDATE SET
                    name = EXCLUDED.name,
                    current_semester = EXCLUDED.current_semester,
                    ug_percentage = EXCLUDED.ug_percentage,
                    sem1_gpa = EXCLUDED.sem1_gpa,
                    sem2_gpa = EXCLUDED.sem2_gpa,
                    sem3_gpa = EXCLUDED.sem3_gpa;
            """, (
                student_id, student_name, semester, ug_percentage, 
                sem1_gpa, sem2_gpa, sem3_gpa
            ))
            
            # --- AUTO-ENROLLMENT LOGIC (Zero-Friction Workflow) ---
            cursor.execute("SELECT subject_id FROM subjects WHERE semester = %s;", (semester,))
            subj_ids = cursor.fetchall()
            
            for (sid,) in subj_ids:
                # Prevent duplicate tracking rows
                cursor.execute("SELECT 1 FROM student_records WHERE student_id = %s AND subject_id = %s AND academic_session = %s;", (student_id, sid, active_session))
                if not cursor.fetchone():
                    cursor.execute("""
                        INSERT INTO student_records (
                            student_id, student_name, semester, subject_id, attendance_percentage,
                            weekly_study_hours, lab_internal_marks, theory_internal_marks, academic_session,
                            cie1_marks, cie2_marks, attended_classes, total_classes, batch_id
                        ) VALUES (%s, %s, %s, %s, 0.0, %s, 0.0, 0.0, %s, NULL, NULL, 0, 0, %s);
                    """, (student_id, student_name, semester, sid, study_hours, active_session, batch_id))
            # ------------------------------------------------------
            
            student_sem_map[student_id] = semester
            last_seen_semester = semester
            inserted += 1
            
        cursor.execute("UPDATE upload_history SET records_inserted = %s, semester = %s WHERE batch_id = %s;", (inserted, last_seen_semester, batch_id))
        conn.commit()
        msg = f"Successfully uploaded and processed {inserted} student records."
        if skipped > 0:
            msg += f" Skipped {skipped} records due to strict semester progression conflicts."
        return jsonify({"message": msg, "inserted": inserted, "skipped": skipped}), 200
    except Exception as e:
        if conn: conn.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()


@app.route('/api/admin/stats', methods=['GET'])
def admin_get_stats_alias():
    return get_admin_counts()


# =====================================================================
# 🌐 ADMIN GLOBAL CURRICULUM INSIGHTS (System-Wide ML Analytics)
# =====================================================================
@app.route('/api/admin/global-insights', methods=['GET'])
def admin_global_insights():
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)

        # Get all subjects
        cursor.execute("SELECT subject_id, subject_name, semester FROM subjects ORDER BY semester, subject_name;")
        all_subjects = cursor.fetchall()

        if not all_subjects:
            return jsonify({"subjects": [], "global_green": 0, "global_yellow": 0, "global_red": 0, "total_students": 0}), 200

        global_green = 0
        global_yellow = 0
        global_red = 0
        subject_summaries = []

        for subj in all_subjects:
            sid = subj['subject_id']
            query = """
                SELECT
                    st.ug_specialization,
                    st.ug_percentage,
                    st.entrance_score,
                    sr.semester,
                    s.subject_name,
                    st.sem1_gpa,
                    st.sem2_gpa,
                    
                    -- Cold-Start Attendance Imputation
                CASE WHEN sr.total_classes > 0 THEN sr.attendance_percentage
                     ELSE LEAST(100.0, GREATEST(0.0, ROUND(st.ug_percentage, 1)))
                END AS attendance_percentage,
                    
                    sr.weekly_study_hours,
                    
                    st.hackathon_participation,
                    st.certifications_count,
                    st.backlog_history,
                    
                    -- Cold-Start Lab Imputation
                CASE WHEN sr.cie1_marks IS NOT NULL THEN sr.lab_internal_marks
                     ELSE LEAST(48.0, GREATEST(0.0, ROUND((st.ug_percentage / 100.0) * 48.0, 1)))
                END AS lab_internal_marks,
                    
                    -- Blended Theory Marks
                    LEAST(48.0, GREATEST(0.0, ROUND(
                        (sr.theory_internal_marks * LEAST(1.0, GREATEST(0.01, s.completion_percentage / 100.0))) + 
                        ((st.ug_percentage / 100.0) * 48.0) * (1.0 - LEAST(1.0, GREATEST(0.01, s.completion_percentage / 100.0)))
                    , 1))) AS theory_internal_marks
                    
                FROM student_records sr
                JOIN subjects s ON sr.subject_id = s.subject_id
                JOIN students st ON sr.student_id = st.student_id
                WHERE sr.subject_id = %s
            """
            cursor.execute(query, (sid,))
            rows = cursor.fetchall()
            count = len(rows)
            if count == 0:
                subject_summaries.append({
                    "subject_id": sid,
                    "subject_name": subj['subject_name'],
                    "semester": subj['semester'],
                    "total": 0,
                    "green": 0, "yellow": 0, "red": 0,
                    "avg_score": 0
                })
                continue

            df_data = []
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
                })

            df = pd.DataFrame(df_data)
            preds = ml_pipeline.predict(df)

            g = sum(1 for p in preds if p >= 80)
            y = sum(1 for p in preds if 50 <= p < 80)
            r = sum(1 for p in preds if p < 50)
            avg = round(sum(float(p) for p in preds) / len(preds), 1) if preds.any() else 0

            global_green += g
            global_yellow += y
            global_red += r

            subject_summaries.append({
                "subject_id": sid,
                "subject_name": subj['subject_name'],
                "semester": subj['semester'],
                "total": count,
                "green": g,
                "yellow": y,
                "red": r,
                "avg_score": avg
            })

        total_students = global_green + global_yellow + global_red

        # Semester-level roll-up
        sem_map = {}
        for s in subject_summaries:
            sem = s['semester']
            if sem not in sem_map:
                sem_map[sem] = {"semester": sem, "subjects": 0, "total": 0, "green": 0, "yellow": 0, "red": 0}
            sem_map[sem]["subjects"] += 1
            sem_map[sem]["total"] += s["total"]
            sem_map[sem]["green"] += s["green"]
            sem_map[sem]["yellow"] += s["yellow"]
            sem_map[sem]["red"] += s["red"]

        semester_rollups = sorted(sem_map.values(), key=lambda x: x["semester"])

        return jsonify({
            "subjects": subject_summaries,
            "semester_rollups": semester_rollups,
            "global_green": global_green,
            "global_yellow": global_yellow,
            "global_red": global_red,
            "total_students": total_students
        }), 200

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()


# =====================================================================
# ⚙️ ADMIN GLOBAL SETTINGS (Academic Session)
# =====================================================================
@app.route('/api/admin/settings/session', methods=['GET'])
def get_active_session_api():
    try:
        session_val = get_active_session()
        return jsonify({"active_session": session_val}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/admin/settings/session', methods=['PUT'])
def update_active_session_api():
    data = request.json or {}
    new_session = data.get('active_session')
    if not new_session:
        return jsonify({"error": "Missing active_session"}), 400
        
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("UPDATE system_settings SET active_session = %s WHERE setting_id = 1;", (new_session,))
        conn.commit()
        return jsonify({"message": "Academic session updated successfully", "active_session": new_session}), 200
    except Exception as e:
        if conn: conn.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()


@app.route('/api/admin/uploads', methods=['GET'])
def get_uploads():
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor(cursor_factory=RealDictCursor)
        cursor.execute("SELECT * FROM upload_history ORDER BY upload_time DESC LIMIT 50;")
        res = cursor.fetchall()
        # Convert datetime to string for JSON serialization
        for r in res:
            if r.get('upload_time'):
                r['upload_time'] = r['upload_time'].strftime("%Y-%m-%d %H:%M:%S")
        return jsonify(res), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()

@app.route('/api/admin/uploads/<int:batch_id>', methods=['DELETE'])
def delete_upload(batch_id):
    conn = None
    cursor = None
    try:
        conn = get_db_connection()
        cursor = conn.cursor()
        cursor.execute("DELETE FROM upload_history WHERE batch_id = %s;", (batch_id,))
        if cursor.rowcount == 0:
            return jsonify({"error": "Batch not found."}), 404
        conn.commit()
        return jsonify({"message": "Batch reverted successfully."}), 200
    except Exception as e:
        if conn: conn.rollback()
        return jsonify({"error": str(e)}), 500
    finally:
        if cursor: cursor.close()
        if conn: conn.close()

if __name__ == '__main__':
    app.run(debug=True, port=5000)
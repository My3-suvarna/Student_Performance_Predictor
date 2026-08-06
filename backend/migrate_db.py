import os
import csv
import psycopg2

# Database configuration
DB_CONFIG = {
    "dbname": "edupulse_db",
    "user": "postgres",
    "password": "0820",
    "host": "localhost",
    "port": "5432"
}

CSV_FILE_PATH = os.path.join("dataset", "student_data.csv")

def migrate_and_seed():
    try:
        print("[DB] Connecting to PostgreSQL database...")
        conn = psycopg2.connect(**DB_CONFIG)
        cursor = conn.cursor()

        # 1. Drop existing student_records table
        print("[DB] Dropping old student_records table...")
        cursor.execute("DROP TABLE IF EXISTS student_records CASCADE;")

        # 2. Create the expanded student_records table with all ML features
        print("[DB] Creating new student_records table with all 17 features...")
        create_table_query = """
        CREATE TABLE student_records (
            record_id SERIAL PRIMARY KEY,
            student_id VARCHAR(50) NOT NULL,
            student_name VARCHAR(100) NOT NULL,
            ug_specialization VARCHAR(100),
            ug_percentage NUMERIC(5,2),
            entrance_score NUMERIC(5,2),
            semester INT,
            subject_id INT REFERENCES subjects(subject_id) ON DELETE CASCADE,
            sem1_gpa NUMERIC(4,2),
            sem2_gpa NUMERIC(4,2),
            sem3_gpa NUMERIC(4,2),
            attendance_percentage NUMERIC(5,2),
            weekly_study_hours NUMERIC(4,1),
            hackathon_participation INT,
            certifications_count INT,
            backlog_history INT,
            lab_internal_marks NUMERIC(4,1),
            theory_internal_marks NUMERIC(4,1)
        );
        """
        cursor.execute(create_table_query)
        conn.commit()
        print("[DB] student_records table created successfully.")

        # 3-5. Seeding student records is skipped
        print("[DB] Skipping student record seeding per user request. Use the UI to add students.")

    except Exception as error:
        print(f"[Error] Error during migration and seeding: {error}")
        if 'conn' in locals() and conn:
            conn.rollback()
    finally:
        if 'conn' in locals() and conn:
            cursor.close()
            conn.close()
            print("[DB] Connection closed.")

if __name__ == "__main__":
    migrate_and_seed()

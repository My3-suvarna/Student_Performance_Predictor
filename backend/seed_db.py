import os
import csv
import psycopg2

# --- DATABASE CONFIGURATION ---
DB_CONFIG = {
    "dbname": "edupulse_db",
    "user": "postgres",
    "password": "0820",  # <-- YOUR PGADMIN PASSWORD
    "host": "localhost",
    "port": "5432"
}

CSV_FILE_PATH = os.path.join("dataset", "student_data.csv")

def seed_database():
    try:
        print("🔌 Connecting to PostgreSQL...")
        conn = psycopg2.connect(**DB_CONFIG)
        cursor = conn.cursor()

        # 1. Clear existing test data
        print("🧹 Cleaning tables...")
        cursor.execute("TRUNCATE student_records, class_assignments, subjects, teachers, users RESTART IDENTITY CASCADE;")

        # 2. Insert Base Users
        print("👥 Provision Faculty Logins...")
        cursor.execute("""
            INSERT INTO users (user_id, email, password_hash, role) VALUES
            (100, 'admin@edupulse.com', 'admin123', 'ADMIN');
        """)

        # 3. Insert Teachers (Skipped - add manually via Admin UI)
        print("🧑‍🏫 Skipping Teacher Profiles...")

        # 4. Insert Real MCA Curriculum
        print("📚 Loading Real MCA Curriculum...")
        subjects_data = [
            (1, 'C Programming', 1),
            (2, 'Database Management Systems', 1),
            (3, 'Web Technologies', 1),
            (4, 'Discrete Mathematics', 1),
            (5, 'Operating Systems', 1),
            (6, 'C programming Lab', 1),
            (7, 'Database Management Systems Lab', 1),
            (8, 'Machine Learning Techniques', 2),
            (9, 'Software Engineering', 2),
            (10, 'Data Structures and algorithm', 2),
            (11, 'Object oriented programming in Java', 2),
            (12, 'Object oriented programming in Java Lab', 2),
            (13, 'Data Structures and algorithm Lab', 2),
            (14, 'Machine learning', 3),
            (15, 'Deep Learning', 3),
            (16, 'Maths', 3),
            (17, 'Machine Learning Lab', 3),
            (18, 'Deep Learning Lab', 3),
            (19, 'Internship', 4)
        ]
        
        for sub_id, sub_name, sem in subjects_data:
            cursor.execute("INSERT INTO subjects (subject_id, subject_name, semester) VALUES (%s, %s, %s);", 
                           (sub_id, sub_name, sem))

        # 5. Class Assignments (Skipped - add manually via Admin UI)
        print("🔗 Skipping Class Assignments...")

        # 6. Bulk Insert Student Records (Skipped - add manually via Admin UI)
        print("📥 Skipping Student Records bulk insert...")

        conn.commit()
        print("🎉 Database successfully seeded with records and roles!")

    except Exception as error:
        print(f"❌ Error while connecting/seeding database: {error}")
    finally:
        if 'conn' in locals() and conn:
            cursor.close()
            conn.close()
            print("🔌 Connection closed.")

if __name__ == "__main__":
    seed_database()
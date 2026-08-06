import psycopg2

DB_CONFIG = {
    "dbname": "edupulse_db",
    "user": "postgres",
    "password": "0820",
    "host": "localhost",
    "port": "5432"
}

def migrate():
    print("🔌 Connecting to PostgreSQL...")
    conn = psycopg2.connect(**DB_CONFIG)
    cursor = conn.cursor()

    try:
        # 1. Update system_settings table
        print("⚙️  Updating system_settings table...")
        cursor.execute("DROP TABLE IF EXISTS system_settings;")
        cursor.execute("""
            CREATE TABLE system_settings (
                setting_id INT PRIMARY KEY,
                active_session VARCHAR(50) NOT NULL
            );
        """)
        cursor.execute("INSERT INTO system_settings (setting_id, active_session) VALUES (1, '2026-Odd');")

        # 2. Update class_assignments table
        print("📚 Updating class_assignments table...")
        # Check if column exists first to avoid errors if run multiple times
        cursor.execute("""
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_name='class_assignments' AND column_name='academic_session';
        """)
        if not cursor.fetchone():
            cursor.execute("ALTER TABLE class_assignments ADD COLUMN academic_session VARCHAR(50) DEFAULT '2026-Odd';")
            cursor.execute("UPDATE class_assignments SET academic_session = '2026-Odd';")
            print("  ✅ Added academic_session to class_assignments")

        # 3. Update student_records table
        print("🎓 Updating student_records table...")
        cursor.execute("""
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_name='student_records' AND column_name='academic_session';
        """)
        if not cursor.fetchone():
            cursor.execute("ALTER TABLE student_records ADD COLUMN academic_session VARCHAR(50) DEFAULT '2026-Odd';")
            cursor.execute("UPDATE student_records SET academic_session = '2026-Odd';")
            print("  ✅ Added academic_session to student_records")

        conn.commit()
        print("🎉 Migration completed successfully!")

    except Exception as e:
        conn.rollback()
        print(f"❌ Error during migration: {e}")
    finally:
        cursor.close()
        conn.close()
        print("🔌 Connection closed.")

if __name__ == "__main__":
    migrate()

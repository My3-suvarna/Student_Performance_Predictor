import psycopg2

DB_CONFIG = {
    "dbname": "edupulse_db",
    "user": "postgres",
    "password": "0820",
    "host": "localhost",
    "port": "5432"
}

def migrate():
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        cursor = conn.cursor()
        print("[Migration] Checking / altering subjects table...")
        cursor.execute("""
            ALTER TABLE subjects 
            ADD COLUMN IF NOT EXISTS completion_percentage INT DEFAULT 100;
        """)
        conn.commit()
        print("[Migration] Column 'completion_percentage' added successfully (or already exists).")
        
        # Verify columns
        cursor.execute("""
            SELECT column_name, data_type 
            FROM information_schema.columns 
            WHERE table_name = 'subjects';
        """)
        for col in cursor.fetchall():
            print(f"  - {col[0]}: {col[1]}")
            
        cursor.close()
        conn.close()
    except Exception as e:
        print("[Migration Error] Failed to migrate database:", e)

if __name__ == '__main__':
    migrate()

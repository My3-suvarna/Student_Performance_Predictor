import psycopg2

DB_CONFIG = {
    "dbname": "edupulse_db",
    "user": "postgres",
    "password": "0820",
    "host": "localhost",
    "port": "5432"
}

def dump_data():
    conn = psycopg2.connect(**DB_CONFIG)
    cursor = conn.cursor()
    
    # Dump system_settings
    try:
        cursor.execute("SELECT * FROM system_settings;")
        print("System Settings:")
        for row in cursor.fetchall():
            print(row)
    except Exception as e:
        print("Error fetching system_settings:", e)
        
    # Dump subjects
    try:
        cursor.execute("SELECT * FROM subjects LIMIT 5;")
        print("\nSubjects (5 samples):")
        for row in cursor.fetchall():
            print(row)
    except Exception as e:
        print("Error fetching subjects:", e)

    cursor.close()
    conn.close()

if __name__ == '__main__':
    dump_data()

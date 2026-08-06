import psycopg2

def clear_db():
    conn = None
    cur = None
    try:
        conn = psycopg2.connect("dbname=edupulse_db user=postgres password=0820")
        cur = conn.cursor()
        print("Truncating subjects, class_assignments, and student_records...")
        cur.execute("TRUNCATE subjects CASCADE;")
        conn.commit()
        print("Success! Database academic data cleared.")
    except Exception as e:
        print("Error:", e)
    finally:
        if cur: cur.close()
        if conn: conn.close()

if __name__ == '__main__':
    clear_db()

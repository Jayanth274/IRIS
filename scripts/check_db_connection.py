from Services.kg_driver.connection import get_connection, release_connection

def check():
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT 1")
            cur.fetchone()
        print("DB CONNECTION OK")
    except Exception as e:
        print(f"DB CONNECTION FAILED: {e}")
    finally:
        release_connection(conn)


if __name__ == "__main__":
    check()

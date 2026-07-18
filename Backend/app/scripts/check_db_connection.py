from dotenv import load_dotenv

import os
import sys
from pathlib import Path

# Ensure repo root is on sys.path so `Services` package can be imported when running script
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

# Load the project's .env explicitly from Backend/app/.env
env_path = ROOT / 'Backend' / 'app' / '.env'
load_dotenv(dotenv_path=str(env_path))

from Services.kg_driver.connection import get_connection, release_connection

conn = None
try:
    conn = get_connection()
    with conn.cursor() as cur:
        cur.execute("SELECT 1")
        res = cur.fetchone()
    print("DB CONNECTION OK")
except Exception as e:
    import traceback

    traceback.print_exc()
finally:
    try:
        if conn:
            release_connection(conn)
    except Exception:
        pass

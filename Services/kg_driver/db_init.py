"""
Helper to apply the schema.sql to the configured Postgres DB.
Use sparingly; intended for local setup by the module owner.
"""

from pathlib import Path
from Services.kg_driver.connection import get_connection, release_connection


def apply_schema(schema_path: str = None) -> None:
    schema_file = schema_path or str(Path(__file__).parent / "schema.sql")
    sql = Path(schema_file).read_text()
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql)
        conn.commit()
    finally:
        release_connection(conn)

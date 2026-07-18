from typing import Optional
from Services.kg_driver.connection import get_connection, release_connection
from Services.kg_driver.models import CaseRecord


def write_case(case: CaseRecord) -> bool:
    conn = None
    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO cases (case_id, equipment_type, failure_mode, description, resolution, embedding_vector, timestamp)
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (case_id) DO UPDATE SET
                    equipment_type = EXCLUDED.equipment_type,
                    failure_mode = EXCLUDED.failure_mode,
                    description = EXCLUDED.description,
                    resolution = EXCLUDED.resolution,
                    embedding_vector = EXCLUDED.embedding_vector,
                    timestamp = EXCLUDED.timestamp
                """,
                (
                    case.case_id,
                    case.equipment_type,
                    case.failure_mode,
                    case.description,
                    case.resolution,
                    case.embedding_vector,
                    case.timestamp,
                ),
            )
        conn.commit()
        return True
    except Exception:
        if conn:
            try:
                conn.rollback()
            except Exception:
                pass
        return False
    finally:
        if conn:
            release_connection(conn)
"""
Step 8: Case Logging.
Writes a resolved case back into the DB - upsert on case_id.
"""

from Services.kg_driver.connection import get_connection, release_connection
from Services.kg_driver.models import CaseRecord


def write_case(case: CaseRecord) -> bool:
    """
    Persists a resolved case. Upserts on case_id. Returns True on success.
    """
    query = """
    INSERT INTO cases (case_id, equipment_type, failure_mode, description,
                       resolution, embedding_vector, timestamp)
    VALUES (%s, %s, %s, %s, %s, %s, COALESCE(%s, NOW()))
    ON CONFLICT (case_id) DO UPDATE SET
        equipment_type = EXCLUDED.equipment_type,
        failure_mode = EXCLUDED.failure_mode,
        description = EXCLUDED.description,
        resolution = EXCLUDED.resolution,
        embedding_vector = EXCLUDED.embedding_vector,
        timestamp = EXCLUDED.timestamp
    """
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(query, (
                case.case_id,
                case.equipment_type,
                case.failure_mode,
                case.description,
                case.resolution,
                case.embedding_vector,
                case.timestamp,
            ))
        conn.commit()
        return True
    except Exception as e:
        conn.rollback()
        print(f"[write_back] Failed to write case {case.case_id}: {e}")
        return False
    finally:
        release_connection(conn)

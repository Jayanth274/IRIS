from typing import List
from Services.kg_driver.connection import get_connection, release_connection
from Services.kg_driver.models import CaseRecord


def filter_cases(equipment_type: str, failure_mode: str) -> List[CaseRecord]:
    conn = None
    try:
        conn = get_connection()
        with conn.cursor() as cur:
            cur.execute(
                """
                SELECT case_id, equipment_type, failure_mode, description, resolution, embedding_vector, timestamp
                FROM cases
                WHERE equipment_type = %s AND failure_mode = %s
                """,
                (equipment_type, failure_mode),
            )
            rows = cur.fetchall()

        results: List[CaseRecord] = []
        for row in rows:
            case_id, eq_t, fm, description, resolution, embedding_vector, timestamp = row
            results.append(
                CaseRecord(
                    case_id=case_id,
                    equipment_type=eq_t,
                    failure_mode=fm,
                    description=description,
                    resolution=resolution,
                    embedding_vector=embedding_vector,
                    timestamp=timestamp.isoformat() if timestamp is not None else None,
                )
            )
        return results
    finally:
        if conn:
            release_connection(conn)
"""
Step 3: Structured Filter.
Filters cases by equipment_type + failure_mode BEFORE similarity ranking.
This is the "not full-corpus search" principle from the architecture doc.
"""

from Services.kg_driver.connection import get_connection, release_connection
from Services.kg_driver.models import CaseRecord


def filter_cases(equipment_type: str, failure_mode: str) -> list[CaseRecord]:
    """
    Returns past cases matching equipment_type + failure_mode only.
    """
    query = """
    SELECT case_id, equipment_type, failure_mode, description,
           resolution, embedding_vector, timestamp
    FROM cases
    WHERE equipment_type = %s AND failure_mode = %s
    """
    conn = get_connection()
    results = []
    try:
        with conn.cursor() as cur:
            cur.execute(query, (equipment_type, failure_mode))
            rows = cur.fetchall()
            for row in rows:
                results.append(CaseRecord(
                    case_id=row[0],
                    equipment_type=row[1],
                    failure_mode=row[2],
                    description=row[3],
                    resolution=row[4],
                    embedding_vector=list(row[5]) if row[5] else None,
                    timestamp=str(row[6]) if row[6] else None,
                ))
    finally:
        release_connection(conn)
    return results

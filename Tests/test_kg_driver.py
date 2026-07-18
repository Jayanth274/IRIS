"""
NOTE: requires a running Postgres instance with credentials in Backend/app/.env
"""

from pathlib import Path
from dotenv import load_dotenv

# Load environment variables before importing modules that read them
ROOT = Path(__file__).resolve().parents[1]
load_dotenv(dotenv_path=str(ROOT / 'Backend' / 'app' / '.env'))

from Services.kg_driver.models import CaseRecord
from Services.kg_driver.queries import filter_cases
from Services.kg_driver.write_back import write_case
from Services.kg_driver.connection import get_connection, release_connection


def test_write_and_filter_case():
    case = CaseRecord(
        case_id="test_case_1",
        equipment_type="Centrifugal Pump",
        failure_mode="Bearing wear",
        description="Test bearing wear case",
        resolution="Replaced bearing",
    )
    try:
        assert write_case(case) is True

        results = filter_cases("Centrifugal Pump", "Bearing wear")
        assert any(r.case_id == "test_case_1" for r in results)
    finally:
        # cleanup so repeated test runs don't accumulate data
        conn = None
        try:
            conn = get_connection()
            with conn.cursor() as cur:
                cur.execute("DELETE FROM cases WHERE case_id = %s", ("test_case_1",))
            conn.commit()
        finally:
            if conn:
                release_connection(conn)

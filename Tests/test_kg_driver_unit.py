from Services.kg_driver import queries, write_back
from Services.kg_driver.models import CaseRecord


class FakeCursor:
    def __init__(self, rows=None):
        self._rows = rows or []

    def execute(self, query, params=None):
        pass

    def fetchall(self):
        return self._rows

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False


class FakeConn:
    def __init__(self, rows=None):
        self._rows = rows or []

    def cursor(self):
        return FakeCursor(self._rows)

    def commit(self):
        pass

    def rollback(self):
        pass


def test_filter_cases_mapping(monkeypatch):
    rows = [
        ("id1", "Pump", "Bearing wear", "desc", "res", [0.01]*384, None)
    ]

    def fake_get_connection():
        return FakeConn(rows)

    def fake_release_connection(conn):
        pass

    monkeypatch.setattr(queries, "get_connection", fake_get_connection)
    monkeypatch.setattr(queries, "release_connection", fake_release_connection)

    results = queries.filter_cases("Pump", "Bearing wear")
    assert len(results) == 1
    assert results[0].case_id == "id1"


def test_write_case_upsert(monkeypatch):
    committed = {"ok": False}

    class WBConn(FakeConn):
        def __init__(self):
            super().__init__()

        def cursor(self):
            return FakeCursor()

    def fake_get_connection():
        return WBConn()

    def fake_release_connection(conn):
        pass

    monkeypatch.setattr(write_back, "get_connection", fake_get_connection)
    monkeypatch.setattr(write_back, "release_connection", fake_release_connection)

    case = CaseRecord(
        case_id="u1",
        equipment_type="Pump",
        failure_mode="Leak",
        description="desc",
        resolution="fix",
        embedding_vector=[0.0]*384,
    )

    assert write_back.write_case(case) is True

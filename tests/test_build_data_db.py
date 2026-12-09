"""data/build_data_db.py가 만든 DB가 저장소의 data/data.db와 같은지 비교한다 (앱이 읽는 테이블 4개)."""
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ksitscma-sef" / "data"
SCRIPT = DATA / "build_data_db.py"
TABLES = ["drinks_price", "drinks_menu", "drinks_img_path", "order_table"]


def connect_ro(path):
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def table_snapshot(con, table):
    ddl = con.execute("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?", (table,)).fetchone()
    columns = con.execute(f'PRAGMA table_info("{table}")').fetchall()
    names = [c[1] for c in columns]
    # 값과 저장 타입(typeof)을 함께 비교한다: '0'(TEXT)과 0(INTEGER)을 구분하기 위해
    select = ", ".join(f'"{n}", typeof("{n}")' for n in names)
    rows = con.execute(f'SELECT {select} FROM "{table}" ORDER BY rowid').fetchall()
    return {"ddl": ddl[0] if ddl else None, "columns": columns, "rows": rows}


@pytest.fixture(scope="module")
def built_db(tmp_path_factory):
    out = tmp_path_factory.mktemp("db") / "data.db"
    proc = subprocess.run([sys.executable, str(SCRIPT), "--output", str(out)],
                          capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return out


@pytest.mark.parametrize("table", TABLES)
def test_built_table_matches_tracked_data_db(built_db, table):
    with connect_ro(DATA / "data.db") as expected_con, connect_ro(built_db) as built_con:
        expected = table_snapshot(expected_con, table)
        built = table_snapshot(built_con, table)
    assert built["ddl"] == expected["ddl"]
    assert built["columns"] == expected["columns"]
    assert len(built["rows"]) == len(expected["rows"])
    assert built["rows"] == expected["rows"]


def test_order_table_starts_empty(built_db):
    # 주문은 실행 중에 쌓였다가 결제 완료·전체 삭제 때 지워진다 (delete_order_table_values). 초기 상태는 빈 테이블.
    with connect_ro(built_db) as con:
        assert con.execute('SELECT COUNT(*) FROM "order_table"').fetchone()[0] == 0


def test_refuses_to_overwrite_without_force(tmp_path):
    out = tmp_path / "data.db"
    out.write_bytes(b"keep me")
    proc = subprocess.run([sys.executable, str(SCRIPT), "--output", str(out)],
                          capture_output=True, text=True, timeout=60)
    assert proc.returncode == 1
    assert "--force" in proc.stderr
    assert out.read_bytes() == b"keep me"
    proc = subprocess.run([sys.executable, str(SCRIPT), "--output", str(out), "--force"],
                          capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stderr
    with connect_ro(out) as con:
        assert {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")} == set(TABLES)

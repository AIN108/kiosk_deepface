"""data/build_data_db.py가 만든 DB가 seed CSV와 테이블 정의 상수(TABLES)에 맞는지 검증한다.

저장소에는 data.db가 없으므로(실행 중 바뀌는 파일) 기준 DB 없이 seed만으로 비교한다.
"""
import csv
import importlib.util
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "ksitscma-sef" / "data"
SCRIPT = DATA / "build_data_db.py"
SEED = DATA / "seed"
APP_TABLES = ["drinks_price", "drinks_menu", "drinks_img_path", "order_table"]


def load_script():
    spec = importlib.util.spec_from_file_location("build_data_db_under_test", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def connect_ro(path):
    return sqlite3.connect(f"file:{path}?mode=ro", uri=True)


def read_seed(table):
    with open(SEED / f"{table}.csv", encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))
    return rows[0], rows[1:]


def declared_columns(ddl):
    """CREATE TABLE 문에서 (열 이름, 선언 타입) 목록을 뽑는다. PRIMARY KEY 줄은 제외."""
    return re.findall(r'"(\w+)"\s+(INTEGER|TEXT)', ddl)


@pytest.fixture(scope="module")
def built_db(tmp_path_factory):
    out = tmp_path_factory.mktemp("db") / "data.db"
    proc = subprocess.run([sys.executable, str(SCRIPT), "--output", str(out)],
                          capture_output=True, text=True, timeout=60)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    return out


def test_script_defines_the_tables_the_app_reads():
    assert list(load_script().TABLES) == APP_TABLES


@pytest.mark.parametrize("table", APP_TABLES)
def test_built_table_matches_ddl_constant_and_seed(built_db, table):
    ddl = load_script().TABLES[table]
    header, seed_rows = read_seed(table)
    with connect_ro(built_db) as con:
        assert con.execute("SELECT sql FROM sqlite_master WHERE type = 'table' AND name = ?",
                           (table,)).fetchone()[0] == ddl
        columns = [(c[1], c[2]) for c in con.execute(f'PRAGMA table_info("{table}")')]
        assert columns == declared_columns(ddl)
        assert [name for name, _ in columns] == header
        select = ", ".join(f'"{name}", typeof("{name}")' for name, _ in columns)
        rows = con.execute(f'SELECT {select} FROM "{table}" ORDER BY rowid').fetchall()
    assert len(rows) == len(seed_rows)
    expected_type = {"INTEGER": "integer", "TEXT": "text"}
    for row, seed in zip(rows, seed_rows):
        values, types = row[0::2], row[1::2]
        assert [str(v) for v in values] == seed  # seed 문자열 그대로 (정수 열은 정수로 저장된 뒤 같은 문자열)
        assert list(types) == [expected_type[t] for _, t in columns]  # '0'(TEXT)과 0(INTEGER)을 구분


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
        assert {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")} == set(APP_TABLES)


def test_data_db_is_not_tracked_by_git():
    # data.db는 앱이 실행 중에 바꾸므로 저장소에서 추적하지 않는다 (build_data_db.py로 만든다)
    proc = subprocess.run(["git", "ls-files", "--error-unmatch", "ksitscma-sef/data/data.db"],
                          cwd=ROOT, capture_output=True, text=True)
    if proc.returncode not in (0, 1) or "not a git repository" in proc.stderr:
        pytest.skip("git 저장소가 아님")
    assert proc.returncode == 1, "ksitscma-sef/data/data.db가 아직 git에서 추적되고 있습니다"
    ignored = subprocess.run(["git", "check-ignore", "-q", "--no-index", "ksitscma-sef/data/data.db"], cwd=ROOT)
    assert ignored.returncode == 0, ".gitignore에 data.db 규칙이 없습니다"

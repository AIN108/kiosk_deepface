"""테스트 공통 준비: 앱이 읽는 data/data.db가 없으면(새로 클론한 상태·CI) seed로 만든다.

data.db는 앱이 실행 중에 바꾸는 파일이라 저장소에서 추적하지 않는다. 앱을 처음 실행하기 전에
ksitscma-sef/data/build_data_db.py로 만드는 것과 같은 일을 테스트 시작 전에 한다.
"""
import subprocess
import sys
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "ksitscma-sef" / "data"


def pytest_sessionstart(session):
    if (DATA / "data.db").exists():
        return  # 로컬에서 이미 만든(또는 앱이 쓰던) DB는 건드리지 않는다
    proc = subprocess.run([sys.executable, str(DATA / "build_data_db.py")],
                          capture_output=True, text=True, timeout=60)
    if proc.returncode != 0:
        raise RuntimeError(f"data.db 생성 실패:\n{proc.stdout}{proc.stderr}")

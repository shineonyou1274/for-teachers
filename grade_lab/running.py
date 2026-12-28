"""이 컴퓨터에 성적 상담실이 이미 켜져 있는지 확인한다. 두 번 켜서 주소가 바뀌거나, 옛 판 화면을 계속 쓰는 일을 막는다.

켜질 때 자기 정보(ME)를 적어 두고, 같은 컴퓨터에서 /hello를 물으면 답한다. 자료 위치는 그대로 알리지 않고 짧은 표시로 바꾼다.
"""
from __future__ import annotations

import hashlib
import http.client
import json
import os
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
PORT, TRIES = 8765, 20
ME: dict | None = None


def db_mark(db) -> str:
    return hashlib.sha256(os.path.normcase(str(Path(db).resolve())).encode()).hexdigest()[:16]


def code_mark(folder: Path = HERE) -> str:
    """프로그램 파일의 내용 표시. 업데이트로 파일이 바뀌면 달라진다."""
    h = hashlib.sha256()
    for p in sorted([*folder.glob("*.py"), *folder.glob("admissions/*.json")]):
        h.update(p.name.encode() + b"\0" + p.read_bytes())
    return h.hexdigest()[:16]


def describe(db, demo=False, shared=False) -> dict:
    return {"app": "grade-lab", "db": db_mark(db), "code": code_mark(), "demo": bool(demo), "shared": bool(shared)}


def _get(port, path):
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=0.5)
    try:
        c.connect()
        c.sock.settimeout(4)
        c.request("GET", path)
        r = c.getresponse()
        return r.status, r.read(200_000)
    finally:
        c.close()


def ask(port: int) -> dict | None:
    """그 포트의 성적 상담실 정보. 아니거나 꺼져 있으면 None. 이 기능이 없던 옛 판은 code가 빈 글이다."""
    try:
        st, body = _get(port, "/hello")
        if st == 200:
            d = json.loads(body)
            if isinstance(d, dict) and d.get("app") == "grade-lab":
                return {"db": "", "code": "", "demo": False, "shared": False, **d, "port": port}
        st, body = _get(port, "/login")
        if st == 200 and "성적 상담실" in body.decode("utf-8", "ignore") and b"name='password'" in body.replace(b'"', b"'"):
            return {"db": "", "code": "", "demo": False, "shared": False, "port": port}
    except (OSError, ValueError, http.client.HTTPException):
        pass
    return None


def find(port: int = PORT, tries: int = TRIES) -> list[dict]:
    with ThreadPoolExecutor(tries) as ex:
        return [r for r in ex.map(ask, range(port, port + tries)) if r]


def url(r: dict) -> str:
    return f"http://127.0.0.1:{r['port']}/"


CLOSE = ("먼저 켜 둔 성적 상담실의 검은 창을 닫고 다시 눌러 주세요. 창이 보이지 않으면 컴퓨터를 다시 시작하면 됩니다.")


def decide(me: dict, others: list[dict]) -> tuple[str, dict | None]:
    """('start', None) 새로 켠다 · ('open', r) 켜져 있는 것을 연다 · ('old', r) 옛 판이 켜져 있다 · ('share', r) 공유로 다시 켜야 한다"""
    same = [r for r in others if r["db"] == me["db"]]
    for r in same:
        if r["code"] == me["code"]:
            return ("share", r) if me["shared"] and not r["shared"] else ("open", r)
    old = next((r for r in [*same, *others] if not r["code"] or r in same), None)
    return ("old", old) if old else ("start", None)

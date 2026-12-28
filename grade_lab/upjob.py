"""올린 파일을 뒤에서 읽는다. 읽는 동안 다른 화면으로 가도 되고, 끝나면 결과를 볼 수 있다.

- 선생님마다 한 번에 하나. 여러 선생님이 함께 올리면 한 줄로 서서 차례로 읽는다(컴퓨터가 느려지지 않게).
- 금방 끝나는 파일은 예전처럼 바로 결과가 나온다(WAIT초 기다려 본다).
- 결과는 올린 선생님에게만 보이고, 프로그램을 끄면 사라진다(저장된 성적은 그대로).
"""
from __future__ import annotations

import html
import threading
import time

import store
import uploads

E = lambda s: html.escape("" if s is None else str(s))  # noqa: E731
WAIT = 2.0                    # 이만큼 안에 끝나면 진행 화면 없이 결과를 바로 보인다
KEEP = 3600                   # 끝난 결과를 두는 시간(초)
_turn = threading.Lock()      # 한 번에 한 묶음만 읽는다
_guard = threading.Lock()
_jobs: dict[int, "Job"] = {}


class Job:
    def __init__(self, names):
        self.names = names
        self.state = "줄"                 # 줄(차례 기다림) → 읽음 → 끝
        self.file = self.page = self.pages = 0
        self.started = self.ended = None
        self.results = None
        self.seen = False
        self.over = threading.Event()

    def step(self, file=None, page=None, pages=None):
        """uploads.handle이 파일을 바꿀 때와 쪽을 읽을 때마다 부른다."""
        if file is not None:
            self.file, self.page, self.pages, self.started = file, 0, 0, time.monotonic()
        if page is not None:
            self.page, self.pages = page, pages

    def text(self) -> str:
        if self.state == "줄":
            return "다른 선생님이 올린 파일을 먼저 읽고 있습니다"
        many = f"파일 {self.file}/{len(self.names)} · " if len(self.names) > 1 else ""
        if not self.pages:
            return many + "파일을 읽는 중"
        if self.page >= self.pages:
            return many + f"{self.pages}쪽을 다 읽고 저장하는 중"
        s = many + f"{self.pages}쪽 가운데 {self.page}쪽 읽음"
        gone = time.monotonic() - (self.started or time.monotonic())
        if self.page >= 5 and gone > 3:
            left = gone / self.page * (self.pages - self.page)
            s += f" · 약 {round(left / 60)}분 남음" if left >= 90 else f" · 약 {max(5, round(left / 5) * 5)}초 남음"
        return s

    def percent(self) -> int:
        n = max(1, len(self.names))
        part = self.page / self.pages if self.pages else 0
        return min(99, round(100 * (max(0, self.file - 1) + part) / n)) if self.state != "끝" else 100


def of(user) -> Job | None:
    with _guard:
        j = _jobs.get(user.get("id")) if user else None
        if j and j.ended and time.monotonic() - j.ended > KEEP:
            del _jobs[user["id"]]
            return None
        return j


def start(db_path, user, fields, files) -> Job | None:
    """읽기를 시작한다. 이 선생님이 올린 파일을 아직 읽는 중이면 None."""
    with _guard:
        old = _jobs.get(user["id"])
        if old and old.state != "끝":
            return None
        job = _jobs[user["id"]] = Job([n for n, _ in files])

    def run():
        try:
            with _turn:
                job.state = "읽음"
                con = store.connect(db_path)
                try:
                    job.results = uploads.handle(con, db_path, user, fields, files, job.step)
                finally:
                    con.close()
        except Exception as e:  # 화면이 끝없이 기다리지 않게 까닭을 결과로 남긴다
            job.results = [{"name": ", ".join(job.names), "ok": False, "title": "끝까지 읽지 못했습니다", "summary": "", "held": [],
                            "problems": [uploads.why_failed(e) + " 같은 파일을 다시 올려도 겹쳐 저장되지 않습니다."]}]
        finally:
            files.clear()                  # 원본을 메모리에 남기지 않는다
            job.state, job.ended = "끝", time.monotonic()
            job.over.set()

    threading.Thread(target=run, daemon=True).start()
    return job


def status(user) -> dict:
    j = of(user)
    return {"state": "없음"} if not j else {"state": j.state, "text": j.text() if j.state != "끝" else "다 읽었습니다", "percent": j.percent()}


CSS = """
.me .upchip{display:inline-block;font-size:13px;font-weight:600;border:1px solid var(--line);border-radius:999px;padding:5px 12px;background:var(--surface);color:var(--ink);text-decoration:none;white-space:nowrap}
.upgauge{height:12px;border-radius:999px;background:var(--grid);overflow:hidden;margin:14px 0 8px}
.upgauge i{display:block;height:100%;background:var(--navy);border-radius:999px;transition:width .4s}
"""
# 진행 화면은 숫자를 고치고, 다른 화면에서는 위쪽 표시만 바꾼다
JS = """<script>(function(){const $=i=>document.getElementById(i);
const go=()=>fetch('/upload/status',{cache:'no-store'}).then(r=>r.ok?r.json():null).then(s=>{if(!s)return;const c=$('upchip'),t=$('uptext'),g=$('upfill');
if(s.state==='끝'){if(t)location.reload();else if(c)c.textContent='✓ 자료를 다 읽음 · 결과 보기';return}
if(s.state==='없음'){if(t)location.href='/upload';else if(c)c.remove();return}
if(t){t.textContent=s.text;g.style.width=s.percent+'%'}if(c)c.textContent='자료 읽는 중 '+s.percent+'%';setTimeout(go,t?1000:3000)}).catch(()=>setTimeout(go,5000));
setTimeout(go,1000)})();</script>"""


def chip(user) -> str:
    """어느 화면에서나 위쪽에 보이는 표시. 결과를 보고 나면 사라진다."""
    j = of(user)
    if not j or (j.state == "끝" and j.seen):
        return ""
    if j.state == "끝":
        return "<a class='upchip noprint' id='upchip' href='/upload/now'>✓ 자료를 다 읽음 · 결과 보기</a>"
    return f"<a class='upchip noprint' id='upchip' href='/upload/now'>자료 읽는 중 {j.percent()}%</a>{JS}"


def wait_html(job) -> str:
    return (f"<h1>자료를 읽고 있습니다</h1><p class='sub'>{E(', '.join(job.names[:5]))}{f' 외 {len(job.names) - 5}개' if len(job.names) > 5 else ''}</p>"
            f"<div class='card' style='max-width:640px'><b id='uptext' role='status'>{E(job.text())}</b>"
            f"<div class='upgauge'><i id='upfill' style='width:{job.percent()}%'></i></div>"
            "<p class='sub' style='margin:0'>다른 화면으로 가도 계속 읽습니다. 다 읽으면 위쪽에 '결과 보기'가 나옵니다. "
            "같은 파일을 다시 올리지 않아도 됩니다. 프로그램(검은 창)만 끄지 마세요.</p></div>")

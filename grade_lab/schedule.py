"""학사일정: 학교 연간 계획표 엑셀을 읽어 달마다 보여 주고, 첫 화면에 다가오는 일정을 띄운다.

읽는 모양: 한 줄에 '2027년 3월', '2027년 4월' …이 있고, 그 아래에 '1(월)' 같은 날짜, 날짜 바로 오른쪽 칸에 행사.
학교마다 다른 자료이므로 프로그램에는 넣지 않고, 올린 학교의 저장 파일에만 둔다. 같은 학년도를 다시 올리면 그 학년도만 바뀐다.
"""
from __future__ import annotations

import html
import json
import re
from datetime import date, datetime, timedelta

E = html.escape
TABLE = """CREATE TABLE IF NOT EXISTS school_calendar (
  year INTEGER PRIMARY KEY, events TEXT NOT NULL, created_at TEXT NOT NULL)"""
WD = "월화수목금토일"
MONTH = re.compile(r"(20\d\d)\s*년\s*(\d{1,2})\s*월")
DAY = re.compile(r"(\d{1,2})\s*(?:일)?\s*\(\s*([월화수목금토일])\s*\)")
GRADE = re.compile(r"([123](?:\s*[,·]\s*[123])*)\s*(?:학년|년)\s*(?=\S)|([123](?:\s*[,·]\s*[123])+)\s+")
UNTIL = re.compile(r"\(\s*[~∼～\-–]\s*(?:(\d{1,2})\s*[/.]\s*)?(\d{1,2})\s*\)")
KINDS = (("입시", re.compile("수시|정시|성적\\s*통지|원서")),
         ("시험", re.compile("정기\\s*시험|정기\\s*고사|중간\\s*고사|기말\\s*고사|지필|전국연합|학력평가|모의평가|모의고사|수학능력시험|수능")),
         ("휴일", re.compile("삼일절|광복절|개천절|한글날|제헌절|성탄절|어린이날|현충일|석가탄신일|부처님|근로자|노동절|신정|설날|추석|연휴|휴일|휴업")))

CSS = """
.sc .scbar{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0 16px}.sc .scbar button{font:inherit;font-size:14px;border:1px solid var(--line);border-radius:99px;background:var(--surface);color:var(--ink);padding:7px 15px;cursor:pointer}
.sc .scbar button[aria-pressed=true]{background:var(--ink);color:var(--bg);border-color:var(--ink)}
.sc .months{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,300px),1fr));gap:12px;align-items:start}
.sc .months .card.now{border-color:var(--accent)}.sc .months h3{margin:0 0 6px;font-size:18px}
.scl{list-style:none;margin:0;padding:0}.scl li{display:grid;grid-template-columns:104px 1fr auto;gap:4px 10px;padding:7px 0;border-top:1px solid var(--line);font-size:14px;line-height:1.5;word-break:keep-all}
.scl li:first-child{border-top:0}.scl time{color:var(--ink-2);font-variant-numeric:tabular-nums}.scl .dd{font-size:12.5px;color:var(--ink-2);white-space:nowrap}
.scl .past{color:var(--muted)}.scl .past time{color:var(--muted)}.scl .k{display:inline-block;font-size:11.5px;font-weight:600;border-radius:5px;padding:0 6px;margin-right:6px}
.scl .k.k1{background:var(--up-bg);color:var(--ink)}.scl .k.k2{background:var(--tag);color:var(--tag-ink)}.scl .g{font-size:12.5px;color:var(--ink-2);margin-left:6px;white-space:nowrap}.scl .off{color:var(--ink-2)}
"""


# ---------- 읽기 ----------

def _find(wb):
    """(시트, 달 줄 번호, {열: (해, 달)}). 달이 석 달 넘게 한 줄에 있고 그 아래에 '1(월)' 꼴이 있어야 한다."""
    for ws in wb.worksheets:
        for r in range(1, min(ws.max_row, 15) + 1):
            cols = {}
            for c in range(1, min(ws.max_column, 60) + 1):
                m = MONTH.fullmatch(str(ws.cell(r, c).value or "").strip())
                if m and 1 <= int(m[2]) <= 12:
                    cols[c] = (int(m[1]), int(m[2]))
            if len(cols) >= 3 and all(DAY.match(str(ws.cell(r + 1, c).value or "").strip()) for c in cols):
                return ws, r, cols
    return None, None, {}


def is_calendar(path) -> bool:
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True)
    try:
        return _find(wb)[0] is not None
    finally:
        wb.close()


def _pieces(text) -> list[str]:
    """한 칸의 글을 행사로 나눈다. 줄마다 하나이고, 괄호로 시작하는 줄은 윗줄에 붙인다. 괄호 밖의 '/'에서도 나눈다."""
    lines = []
    for ln in str(text).replace("\r", "\n").split("\n"):
        ln = re.sub(r"\s+", " ", ln).strip()
        if ln.startswith("(") and lines:
            lines[-1] += " " + ln
        elif ln:
            lines.append(ln)
    out = []
    for ln in lines:
        ps = [p.strip() for p in re.split(r"/(?![^(]*\))", ln) if p.strip()]
        for i, p in enumerate(ps):               # '1,2년 1차/3년 2차 정기시험': 앞쪽에 빠진 말을 뒤에서 채운다
            if re.search(r"\d차$", p) and i + 1 < len(ps):
                m = re.search(r"\d차\s+(\S.*)$", ps[i + 1])
                if m:
                    ps[i] = f"{p} {m[1]}"
        out += ps
    return out


def parse(text, day: date) -> list[dict]:
    out = []
    for p in _pieces(text):
        grades, end = [], day
        m = GRADE.match(p)
        if m:
            grades, p = sorted({int(x) for x in re.findall("[123]", m[1] or m[2])}), p[m.end():].strip()
        if grades == [1, 2, 3]:
            grades = []
        m = UNTIL.search(p)
        if m:
            mon = int(m[1] or day.month)
            try:
                e = date(day.year + (mon < day.month), mon, int(m[2]))
            except ValueError:
                e = None
            if e and e >= day:
                end, p = e, (p[:m.start()] + p[m.end():]).strip()
        p = re.sub(r"^\((.*)\)$", r"\1", p)
        if p:
            out.append({"start": day.isoformat(), "end": end.isoformat(), "text": p, "grades": grades,
                        "kind": next((k for k, rx in KINDS if rx.search(p)), "행사")})
    return out


def read_xlsx(path) -> dict:
    """{'year': 학년도, 'events': [...], 'problems': [...]}"""
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True)
    try:
        ws, r0, cols = _find(wb)
        if not ws:
            return {"year": None, "events": [], "problems": ["달과 날짜가 있는 표를 찾지 못함"]}
        merged = {}
        for g in ws.merged_cells.ranges:         # 여러 날을 합친 칸은 날마다 같은 행사로 읽는다
            for r in range(g.min_row, g.max_row + 1):
                for c in range(g.min_col, g.max_col + 1):
                    merged[(r, c)] = (g.min_row, g.min_col)
        ev, bad = [], []
        for c, (y, mo) in cols.items():
            for r in range(r0 + 1, ws.max_row + 1):
                m = DAY.match(str(ws.cell(r, c).value or "").strip())
                if not m:
                    continue
                text = ws.cell(*merged.get((r, c + 1), (r, c + 1))).value
                try:
                    d = date(y, mo, int(m[1]))
                except ValueError:
                    bad.append(f"{y}년 {mo}월 {m[1]}일: 없는 날짜라 건너뜀")
                    continue
                if WD[d.weekday()] != m[2]:
                    bad.append(f"{y}년 {mo}월 {m[1]}일: 표에는 {m[2]}요일인데 달력으로는 {WD[d.weekday()]}요일입니다. 날짜대로 넣었습니다")
                if text is not None and str(text).strip():
                    ev += parse(text, d)
        y, mo = min(cols.values())
        return {"year": y if mo >= 3 else y - 1, "events": join(ev), "problems": bad}
    finally:
        wb.close()


def join(ev) -> list[dict]:
    """이어진 날에 같은 행사가 있으면 하나로 묶는다."""
    out, last = [], {}
    for e in sorted(ev, key=lambda e: e["start"]):
        k = (e["text"], tuple(e["grades"]))
        p = last.get(k)
        if p and date.fromisoformat(e["start"]) <= date.fromisoformat(p["end"]) + timedelta(days=1):
            p["end"] = max(p["end"], e["end"])
        else:
            last[k] = dict(e)
            out.append(last[k])
    return out


# ---------- 저장 ----------

def save(con, res):
    con.execute(TABLE)
    con.execute("INSERT OR REPLACE INTO school_calendar (year, events, created_at) VALUES (?,?,?)",
                (res["year"], json.dumps(res["events"], ensure_ascii=False), datetime.now().isoformat(timespec="seconds")))
    con.commit()


def load(con) -> dict[int, list[dict]]:
    con.execute(TABLE)
    return {y: json.loads(e) for y, e in con.execute("SELECT year, events FROM school_calendar ORDER BY year")}


# ---------- 화면 ----------

def _span(e) -> str:
    a, b = date.fromisoformat(e["start"]), date.fromisoformat(e["end"])
    s = f"{a.month}/{a.day}({WD[a.weekday()]})"
    return s if a == b else f"{s}~{b.month}/{b.day}" if a.month != b.month else f"{s}~{b.day}"


def _left(e, today) -> str:
    a, b = date.fromisoformat(e["start"]), date.fromisoformat(e["end"])
    return "" if b < today else "오늘" if a == b == today else "진행 중" if a <= today else f"{(a - today).days}일 뒤"


def _li(e, today, soon=False) -> str:
    past = date.fromisoformat(e["end"]) < today
    tag = {"시험": "<span class='k k1'>시험</span>", "입시": "<span class='k k2'>입시</span>"}.get(e["kind"], "")
    g = f"<span class='g'>{'·'.join(map(str, e['grades']))}학년</span>" if e["grades"] else ""
    left = f"<span class='dd'>{_left(e, today)}</span>" if soon else ""
    return (f"<li class='{'past' if past else ''}{' off' if e['kind'] == '휴일' else ''}' data-g='{''.join(map(str, e['grades'])) or '123'}' data-k='{e['kind']}'>"
            f"<time datetime='{e['start']}'>{_span(e)}</time><span>{tag}{E(e['text'])}{g}</span>{left}</li>")


def upcoming(cal, today, grades_of, n=5) -> list[dict]:
    """오늘부터의 일정 n개(쉬는 날은 뺀다). grades_of(학년도) → 맡은 학년 집합, 비어 있으면 모든 학년."""
    out = []
    for y, ev in cal.items():
        mine = grades_of(y)
        out += [e for e in ev if date.fromisoformat(e["end"]) >= today and e["kind"] != "휴일"
                and (not mine or not e["grades"] or mine & set(e["grades"]))]
    return sorted(out, key=lambda e: e["start"])[:n]


def home_html(cal, today, grades_of) -> str:
    ev = upcoming(cal, today, grades_of)
    if not ev:
        return ""
    return ("<h2>다가오는 일정</h2><div class='card'><ul class='scl'>" + "".join(_li(e, today, True) for e in ev)
            + "</ul><p style='margin:8px 0 0;font-size:14px'><a href='/schedule'>학사일정 모두 보기</a></p></div>")


def page_html(cal, today, year=None) -> str:
    if not cal:
        return "<h1>학사일정</h1><div class='notice'>아직 올린 학사일정이 없습니다. 관리자가 '자료 올리기'에서 연간 계획표 엑셀을 올리면 여기에 보입니다.</div>"
    now = today.year if today.month >= 3 else today.year - 1
    y = year if year in cal else now if now in cal else min((k for k in cal if k > now), default=max(cal))
    other = " · ".join(f"<a href='/schedule?y={k}'>{k}학년도 보기</a>" for k in cal if k != y)
    cards = ""
    for i in range(12):
        yy, mo = (y, 3 + i) if i < 10 else (y + 1, i - 9)
        ev = [e for e in cal[y] if e["start"].startswith(f"{yy}-{mo:02d}")]
        if ev:
            cards += (f"<div class='card{' now' if (yy, mo) == (today.year, today.month) else ''}'><h3>{yy}년 {mo}월</h3>"
                      f"<ul class='scl'>{''.join(_li(e, today) for e in ev)}</ul></div>")
    bar = "".join(f"<button type='button' data-f='{f}' aria-pressed='{str(f == 'all').lower()}'>{t}</button>"
                  for f, t in (("all", "전체"), ("1", "1학년"), ("2", "2학년"), ("3", "3학년")))
    return (f"<div class='sc'><h1>{y}학년도 학사일정</h1><p class='sub'>학교에서 올린 연간 계획표입니다. 일정이 바뀌면 관리자가 새 파일을 올립니다. {other}</p>"
            f"<div class='scbar noprint'>{bar}<button type='button' data-x aria-pressed='false'>시험·입시만</button></div><div class='months'>{cards}</div>"
            "<script>(function(){const b=[...document.querySelectorAll('.sc [data-f]')],x=document.querySelector('.sc [data-x]');let g='all';"
            "function go(){const o=x.getAttribute('aria-pressed')==='true';document.querySelectorAll('.sc .months .card').forEach(c=>{let n=0;"
            "c.querySelectorAll('li').forEach(l=>{const s=(g==='all'||l.dataset.g.includes(g))&&(!o||l.dataset.k==='시험'||l.dataset.k==='입시');l.style.display=s?'':'none';n+=s;});c.style.display=n?'':'none';});}"
            "b.forEach(k=>k.addEventListener('click',()=>{g=k.dataset.f;b.forEach(z=>z.setAttribute('aria-pressed',z===k));go();}));"
            "x.addEventListener('click',()=>{x.setAttribute('aria-pressed',x.getAttribute('aria-pressed')!=='true');go();});})();</script></div>")

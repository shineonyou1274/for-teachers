"""빈 엑셀 양식과 '처음 설정'·'새 학년 준비' 화면. 어느 학교에서나 같은 양식을 쓴다. 학생 자료는 없다.

중심은 나이스 파일(학생부·학년이력 PDF, 전과목 일람표)과 모의고사 성적통지표 PDF라서 양식이 필요 없다.
양식은 통지표 PDF가 없는 모의고사와, 학교가 스스로 정리하는 참고 자료(선배 대입 기록·권장과목·대입 자료)에만 쓴다.
"""
from __future__ import annotations

import html
import io
from datetime import date
from pathlib import Path

import accounts
import alumni
import backup
import courses
import schedule
import univdata

E = lambda s: html.escape("" if s is None else str(s))  # noqa: E731
FULL = ("원점수", "표준점수", "백분위", "등급")
MOCK = (("한국사", ("원점수", "등급")), ("국어", FULL), ("수학", FULL), ("영어", ("원점수", "등급")), ("통합사회", FULL), ("통합과학", FULL))
GUIDE = {
    "mock": ("학년에 맞는 시트에 한 줄에 한 학생씩 적습니다. 쓰지 않는 학년 시트는 비워 둡니다.",
             "시트 이름과 맨 위 두 줄은 바꾸지 마세요. 응시하지 않은 영역은 비워 둡니다.",
             "파일 이름에 시험 연도와 달을 적으면 시험을 저절로 알아봅니다. 예) 2027년 6월 모의고사.xlsx",
             "선택 과목으로 본 시험은 묶음 이름을 '사회탐구'나 '과학탐구'로 바꾸면 됩니다."),
    "alumni": ("한 줄에 지원 하나를 적습니다. 졸업연도, 내신등급, 대학, 결과는 꼭 있어야 합니다.",
               "학생 이름은 적지 마세요. '학생ID'에는 같은 학생의 지원을 묶을 번호만 적습니다(예: 2026-001). 저장할 때는 다른 번호로 바뀝니다.",
               "결과는 합격, 추합, 1차합격, 불합격처럼 적습니다. 내신등급은 9등급 기준입니다. 올릴 때마다 통째로 바뀝니다."),
    "course": ("한 줄에 모집단위 하나를 적습니다. 대학과 모집단위는 꼭 있어야 합니다.",
               "권장과목은 대학이 발표한 글을 그대로 옮기고, 과목 이름은 교육과정 이름으로 적습니다. 올릴 때마다 통째로 바뀝니다."),
}
SHEETS = {
    "alumni": ("선배 대입 기록", ("학생ID", "졸업연도", "농어촌", "내신등급", "백분위합", "시기", "대학", "학과", "전형유형", "결과")),
    "course": (courses.SHEET, ("대학", "모집단위", "계열분류", "핵심권장과목", "권장과목", "비고")),
}
FILES = {"mock": "모의고사_양식.xlsx", "alumni": "선배대입기록_양식.xlsx", "course": "학과별권장과목_양식.xlsx", "univ": "대입자료_양식.xlsx"}


def xlsx(kind: str) -> bytes:
    if kind == "univ":
        return univdata.form_xlsx()
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter as L
    font, fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1B2440")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "안내"
    for g in GUIDE[kind]:
        ws.append([g])
    ws.column_dimensions["A"].width = 110
    if kind == "mock":
        top, sub = ["", "", ""], ["반", "번호", "이름"]
        for name, fields in MOCK:
            top += [name] + [""] * (len(fields) - 1)
            sub += fields
        for g in (1, 2, 3):
            ws = wb.create_sheet(f"{g}학년 data")
            ws.append(top)
            ws.append(sub)
            ws.freeze_panes = "D3"
    else:
        name, heads = SHEETS[kind]
        ws = wb.create_sheet(name)
        ws.append(heads)
        ws.freeze_panes = "A2"
        for i, h in enumerate(heads, 1):
            ws.column_dimensions[L(i)].width = 34 if h in ("핵심권장과목", "권장과목", "비고", "학과") else 14
    for ws in wb.worksheets[1:]:
        for row in ws.iter_rows():
            for c in row:
                c.font, c.fill, c.alignment = font, fill, Alignment(horizontal="center")
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


# ---------- 처음 설정 ----------

def steps(con) -> list[dict]:
    """처음 쓰는 학교가 할 일과 지금 상태. need: 꼭 할 일."""
    one = lambda sql: con.execute(sql).fetchone()[0]  # noqa: E731
    name = accounts.get_school(con)["name"]
    pupils = one("SELECT COUNT(DISTINCT uid) FROM enrollments")
    pend = one("SELECT COUNT(*) FROM roster_pending")
    teachers = one("SELECT COUNT(*) FROM users WHERE active=1 AND is_admin=0")
    naesin = one("SELECT COUNT(*) FROM (SELECT uid FROM naesin_official UNION SELECT uid FROM naesin_scores)")
    mocks = one("SELECT COUNT(DISTINCT exam_id) FROM mock_sheets")
    refs = {"선배 대입 기록": len(alumni.load(con)), "학과별 권장과목": len(courses.load(con)), "대입 자료": univdata.stat(con)["rows"]}
    got = [k for k, n in refs.items() if n]
    return [
        {"t": "학교 이름 정하기", "how": "로그인 화면에 나오는 학교 이름입니다.", "href": "/admin", "go": "관리자 화면", "have": name, "need": True},
        {"t": "명부 넣기", "how": "나이스 '학교생활기록부 학년이력'을 반마다 PDF로 저장해 올립니다. 지난 학년의 반·번호까지 함께 이어집니다.",
         "href": "/upload", "go": "자료 올리기", "have": f"학생 {pupils}명" + (f" · 확인 필요 {pend}명" if pend else "") if pupils else "", "need": True},
        {"t": "내신 넣기", "how": "나이스 '학교생활기록부' PDF가 가장 정확합니다. 학기 중에는 '전과목 성적 일람표' 엑셀을 학년 전체로 올립니다.",
         "href": "/upload", "go": "자료 올리기", "have": f"학생 {naesin}명" if naesin else "", "need": True},
        {"t": "모의고사 넣기", "how": "학교로 온 개인별 성적통지표 PDF를 그대로 올립니다. PDF가 없으면 <a href='/form?k=mock'>모의고사 양식</a>에 적어 올립니다.",
         "href": "/upload", "go": "자료 올리기", "have": f"시험 {mocks}개" if mocks else "", "need": True},
        {"t": "선생님 계정 만들기", "how": "담임·교과·학년을 정해 주면 맡은 학년의 학생만 보입니다. 혼자 쓴다면 건너뛰어도 됩니다.",
         "href": "/admin", "go": "관리자 화면", "have": f"{teachers}명" if teachers else "", "need": False},
        {"t": "참고 자료 올리기", "how": "선배 대입 기록, 학과별 권장과목, 대입 자료입니다. 양식은 '자료 올리기' 아래쪽에 있습니다. 없어도 성적 화면은 모두 쓸 수 있습니다.",
         "href": "/upload", "go": "자료 올리기", "have": ", ".join(got), "need": False},
    ]


def left(con) -> int:
    return sum(1 for s in steps(con) if s["need"] and not s["have"])


def setup_html(con) -> str:
    ss = steps(con)
    n = sum(1 for s in ss if s["need"] and not s["have"])
    rows = ""
    for i, s in enumerate(ss, 1):
        state = (f"<span class='tag good'>✓ 마침</span><div class='na' style='font-size:12.5px;margin-top:3px'>{E(s['have'])}</div>" if s["have"]
                 else "<span class='tag todo'>할 일</span>" if s["need"] else "<span class='tag line'>안 해도 됨</span>")
        rows += (f"<tr><td class='l' style='white-space:normal'><b>{i}. {s['t']}</b><div class='sub' style='margin:2px 0 0;white-space:normal'>{s['how']}</div></td>"
                 f"<td class='l' style='white-space:normal;min-width:110px'>{state}<div style='margin-top:6px'><a href='{s['href']}'>{s['go']} 열기</a></div></td></tr>")
    head = f"꼭 할 일이 {n}가지 남았습니다. 위에서부터 차례로 하면 됩니다." if n else "꼭 할 일을 모두 마쳤습니다."
    return ("<h1>처음 설정</h1>" + f"<p class='sub'>{head}</p><div class='tablewrap'><table><tr><th class='l'>할 일</th><th class='l'>지금</th></tr>{rows}</table></div>"
            "<div class='card' style='margin-top:14px'><b>넣기 전에 확인해 주세요</b><ul class='facts prose' style='margin-top:8px'>"
            "<li class='info'>학생 성적은 이 컴퓨터의 '성적자료' 폴더에만 저장됩니다. 학교 개인정보 담당 선생님께 사용을 먼저 확인받으세요.</li>"
            "<li class='info'>처음에는 <b>한 반만</b> 넣어 나이스 화면의 등급과 같은지 견주어 보세요. 다르면 나머지를 넣지 말고 알려 주세요.</li>"
            "<li class='info'>석차등급은 2022 개정 교육과정의 5등급 기준(누적 10·34·66·90%)으로 계산합니다. 학생부 PDF를 넣으면 학생부에 적힌 등급을 먼저 씁니다.</li></ul></div>")


# ---------- 새 학년 준비 ----------

def new_year(today: date | None = None) -> int:
    """준비할 학년도. 11월부터는 다음 학년도를 본다(1·2월은 그해 3월에 시작하는 학년도)."""
    d = today or date.today()
    return d.year + 1 if d.month >= 11 else d.year


def year_steps(con, y) -> list[dict]:
    """새 학년도 y를 여는 데 할 일. 저장된 자료를 보고 마친 일을 가린다. when: 보통 하는 때, state: done·todo·wait(앞의 일이 먼저)·look(직접 확인)."""
    q = lambda sql, *a: con.execute(sql, a).fetchall()  # noqa: E731
    one = lambda sql, *a: q(sql, *a)[0][0]  # noqa: E731
    # 지난 학년 마무리: 졸업하지 않는 1·2학년의 2학기 학생부 성적
    olds = one("SELECT COUNT(*) FROM enrollments WHERE school_year=? AND grade<3", y - 1)
    fin = one("SELECT COUNT(DISTINCT o.uid) FROM naesin_official o JOIN enrollments e ON e.uid=o.uid AND e.school_year=o.school_year WHERE o.school_year=? AND o.semester=2 AND e.grade<3", y - 1)
    db = con.execute("PRAGMA database_list").fetchone()[2]
    baks = sorted(p.stem[-10:] for p in backup.backup_dir(Path(db)).glob("school_*.db")) if db else []
    classes = q("SELECT grade, class, COUNT(*) FROM enrollments WHERE school_year=? GROUP BY grade, class ORDER BY grade, class", y)
    n = sum(r[2] for r in classes)
    pend = one("SELECT COUNT(*) FROM roster_pending WHERE school_year=?", y)
    homes = {tuple(r) for r in q("SELECT a.grade, a.class FROM assignments a JOIN users u ON u.id=a.user_id WHERE a.school_year=? AND a.kind='담임' AND u.active=1", y)}
    left_ = [f"{g}-{c}" for g, c, _ in classes if (g, c) not in homes]
    idle = [r[0] for r in q("SELECT name FROM users u WHERE active=1 AND is_admin=0 AND NOT EXISTS (SELECT 1 FROM assignments a WHERE a.user_id=u.id AND a.school_year>=?) ORDER BY name", y)]
    cal = y in schedule.load(con)
    by = {}
    for g, _, k in classes:
        by[g] = by.get(g, 0) + k
    short = lambda xs, k=8: ", ".join(xs[:k]) + (f" 외 {len(xs) - k}" if len(xs) > k else "")  # noqa: E731
    return [
        {"t": f"{y - 1}학년도 마무리", "when": "2월", "how": "2학기 성적이 확정된 나이스 '학교생활기록부'를 반마다 한 파일(PDF)로 받아 올립니다. 아직 적지 않은 상담 기록도 이때 적어 둡니다.",
         "href": "/upload", "go": "자료 올리기", "state": "done" if olds and fin >= olds * 0.9 else "todo",
         "have": f"1·2학년 {olds}명 가운데 2학기 학생부 성적 {fin}명" if olds else "지난 학년도 명부가 없습니다"},
        {"t": "백업 확인", "when": "2월", "how": "명부를 바꾸기 전에 '11_자료_백업하기.bat'을 두 번 눌러 한 벌 만들어 둡니다. USB나 학교 저장소에도 복사해 두세요.",
         "state": "look", "have": f"마지막 백업 {baks[-1]}" if baks else "백업 파일을 찾지 못했습니다"},
        {"t": f"{y}학년도 새 명부 넣기", "when": "반 편성 뒤", "how": "나이스 '학교생활기록부 학년이력' PDF를 반마다 받아 한꺼번에 올립니다. 지난해 반·번호로 같은 학생을 이어 성적과 상담 기록이 따라옵니다.",
         "href": "/upload", "go": "자료 올리기", "state": "done" if n else "todo", "have": " · ".join(f"{g}학년 {k}명" for g, k in by.items())},
        {"t": "이어지지 않은 학생 확인", "when": "명부를 넣은 바로 뒤", "how": "전입생이나 이름이 같은 학생은 직접 골라 줍니다. 잇기 전에는 지난 성적이 새 반에 보이지 않습니다.",
         "href": "/admin/roster", "go": "명부 확인", "state": "wait" if not n and not pend else "todo" if pend else "done", "have": f"확인할 학생 {pend}명" if pend else "모두 이어졌습니다" if n else ""},
        {"t": f"{y}학년도 맡은 일 더하기", "when": "담임 발표 뒤", "how": "선생님마다 새 담임·교과·학년을 더합니다. 지난해 맡은 일은 지우지 않아도 됩니다. 더해야 새 반이 보입니다.",
         "href": "/admin", "go": "선생님 계정", "state": "wait" if not n else "done" if not left_ else "todo",
         "have": "" if not n else "모든 반에 담임이 있습니다" if not left_ else f"담임이 없는 반: {short(left_)}"},
        {"t": "떠난 선생님 계정 막기", "when": "3월", "how": "전근·휴직한 선생님의 계정을 막습니다. 쓴 의견과 상담 기록은 그대로 남습니다.",
         "href": "/admin", "go": "선생님 계정", "state": "wait" if not homes else "look" if idle else "done",
         "have": "" if not homes else f"{y}학년도에 맡은 일이 없는 계정: {short(idle)}" if idle else "맡은 일이 없는 계정이 없습니다"},
        {"t": f"{y}학년도 학사일정 넣기", "when": "3월", "how": "연간 학사일정 엑셀을 올리면 첫 화면에 다가오는 시험과 행사가 나옵니다.",
         "href": "/upload", "go": "자료 올리기", "state": "done" if cal else "todo", "have": "넣었습니다" if cal else ""},
        {"t": "대입 자료 새로 바꾸기", "when": "4~5월", "how": "대학이 새 모집요강을 내면 대입 자료와 모집요강 PDF를 새것으로 올립니다. 지난해 자료로 상담하지 않도록 자료의 학년도를 꼭 확인하세요.",
         "href": "/guides", "go": "모집요강", "state": "look", "have": ""},
    ]


def year_left(con, today: date | None = None) -> tuple[int, int]:
    """첫 화면 알림: (준비할 학년도, 남은 일). 1~4월에, 이미 쓰고 있는 학교에만 알린다."""
    d = today or date.today()
    y = new_year(d)
    if d.month > 4 or not con.execute("SELECT 1 FROM enrollments WHERE school_year<? LIMIT 1", (y,)).fetchone():
        return y, 0
    return y, sum(1 for s in year_steps(con, y) if s["state"] in ("todo", "wait"))


def year_html(con, y) -> str:
    ss = year_steps(con, y)
    tag = {"done": "<span class='tag good'>✓ 마침</span>", "todo": "<span class='tag todo'>할 일</span>", "wait": "<span class='tag line'>앞의 일을 먼저</span>", "look": "<span class='tag navy'>직접 확인</span>"}
    rows = ""
    for i, s in enumerate(ss, 1):
        rows += (f"<tr><td class='l' style='white-space:normal'><b>{i}. {E(s['t'])}</b> <span class='na'>· {E(s['when'])}</span><div class='sub' style='margin:2px 0 0;white-space:normal'>{E(s['how'])}</div></td>"
                 f"<td class='l' style='white-space:normal;min-width:110px'>{tag[s['state']]}" + (f"<div class='na' style='font-size:12.5px;margin-top:3px'>{E(s['have'])}</div>" if s["have"] else "")
                 + (f"<div style='margin-top:6px'><a href='{s['href']}'>{s['go']} 열기</a></div>" if s.get("href") else "") + "</td></tr>")
    done, todo = sum(1 for s in ss if s["state"] == "done"), sum(1 for s in ss if s["state"] in ("todo", "wait"))
    return (f"<h1>{y}학년도 새 학년 준비</h1><p class='sub'>위에서부터 차례로 하면 됩니다. 저장된 자료를 보고 마친 일을 표시합니다. 마침 {done}가지 · 남은 일 {todo}가지</p>"
            f"<div class='tablewrap'><table><tr><th class='l'>할 일</th><th class='l'>지금</th></tr>{rows}</table></div>"
            "<div class='card' style='margin-top:14px'><b>알아 두세요</b><ul class='facts prose' style='margin-top:8px'>"
            "<li class='info'>지난 성적, 의견, 상담 기록은 학생을 따라 새 반으로 이어집니다. 따로 옮기지 않습니다.</li>"
            "<li class='info'>새 명부를 넣는 순간 상담 기록과 학생부 글은 새 담임·학년부장만 봅니다. 지난 담임은 더 볼 수 없으니, 남은 기록을 먼저 적고 명부를 넣으세요.</li>"
            "<li class='info'>올해 첫 모의고사 전에는 반 화면에 지난해 마지막 모의고사가 나옵니다.</li>"
            "<li class='info'>졸업한 학생의 자료를 언제까지 둘지는 학교의 개인정보 보관 기간을 따르세요.</li></ul></div>")

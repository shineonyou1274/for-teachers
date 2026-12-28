"""빈 엑셀 양식과 '처음 설정' 화면. 어느 학교에서나 같은 양식을 쓴다. 학생 자료는 없다.

중심은 나이스 파일(학생부·학년이력 PDF, 전과목 일람표)과 모의고사 성적통지표 PDF라서 양식이 필요 없다.
양식은 통지표 PDF가 없는 모의고사와, 학교가 스스로 정리하는 참고 자료(선배 대입 기록·권장과목·대입 자료)에만 쓴다.
"""
from __future__ import annotations

import html
import io

import accounts
import alumni
import courses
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
        state = (f"<span class='slot on'>✓ 마침</span><div class='na' style='font-size:12.5px;margin-top:3px'>{E(s['have'])}</div>" if s["have"]
                 else "<span class='slot off'>할 일</span>" if s["need"] else "<span class='slot' style='border:1px solid var(--line);color:var(--muted)'>안 해도 됨</span>")
        rows += (f"<tr><td class='l'><b>{i}. {s['t']}</b><div class='sub' style='margin:2px 0 0;white-space:normal'>{s['how']}</div></td>"
                 f"<td class='l' style='white-space:normal;min-width:120px'>{state}<div style='margin-top:6px'><a href='{s['href']}'>{s['go']} 열기</a></div></td></tr>")
    head = f"꼭 할 일이 {n}가지 남았습니다. 위에서부터 차례로 하면 됩니다." if n else "꼭 할 일을 모두 마쳤습니다."
    return ("<h1>처음 설정</h1>" + f"<p class='sub'>{head}</p><div class='tablewrap'><table><tr><th class='l'>할 일</th><th class='l'>지금</th></tr>{rows}</table></div>"
            "<div class='card' style='margin-top:14px'><b>넣기 전에 확인해 주세요</b><ul class='facts prose' style='margin-top:8px'>"
            "<li class='info'>학생 성적은 이 컴퓨터의 '성적자료' 폴더에만 저장됩니다. 학교 개인정보 담당 선생님께 사용을 먼저 확인받으세요.</li>"
            "<li class='info'>처음에는 <b>한 반만</b> 넣어 나이스 화면의 등급과 같은지 견주어 보세요. 다르면 나머지를 넣지 말고 알려 주세요.</li>"
            "<li class='info'>석차등급은 2022 개정 교육과정의 5등급 기준(누적 10·34·66·90%)으로 계산합니다. 학생부 PDF를 넣으면 학생부에 적힌 등급을 먼저 씁니다.</li></ul></div>")

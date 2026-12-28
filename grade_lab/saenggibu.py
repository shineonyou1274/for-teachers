"""나이스(4세대) '학교생활기록부' PDF에서 교과 성적 표와 학생부 글(세특·창체·행특)을 읽는다. AI는 쓰지 않는다.

읽는 것
  - 쪽마다 맨 아래 표: 반 · 번호 · 성명, 출력한 날짜, 쪽 번호 → 학생마다 쪽을 나눈다(반 PDF 하나에 여러 명이 있어도 된다).
  - 1쪽 '학년 | 학과 | 반 | 번호 | 담임성명' 표의 학년·반·번호(담임 이름은 읽지 않는다) → 학년마다 학번.
  - '7. 교과학습발달상황'의 [1학년]·[2학년] 아래 성적 표:
      일반 과목      학기 | 교과 | 과목 | 학점 | 원점수/과목평균 | 성취도 | 성취도별 분포비율 | 석차등급 | 수강자수 | 비고
      체육·예술/과학탐구실험   학기 | 교과 | 과목 | 학점 | 성취도 | 비고
      교양          학기 | 교과 | 과목 | 학점 | 이수여부 | 비고
    학기 칸이 비면 위 줄과 같은 학기다. 표가 다음 쪽으로 이어져도 된다. '이수학점 합계'로 학점을 검산한다.

  - 글: '6. 창의적 체험활동상황'(자율·동아리·진로, 희망분야), 과목별 '세부능력 및 특기사항', '행동특성 및 종합의견'.
    칸에 맞춰 잘린 줄은 그 파일에 온전히 나온 낱말을 보고 잇는다(반 전체 파일일수록 낱말이 많아 정확하다).

읽지 않는 것: 주민등록번호·주소·가족 등 인적사항, 담임 이름, 출결, 수상, 자격증, 학교폭력 조치, 봉사 실적, 독서.
  이 부분의 글자는 저장하지도, 화면에 내보내지도 않는다.

학년도: 출력 날짜로 지금 학년도를 정하고(3월부터 새 학년도), 1쪽 표의 마지막 학년을 지금 학년으로 본다.
  예) 2026년 12월에 출력, 마지막 학년이 2학년 → 2학년은 2026학년도, 1학년은 2025학년도.
"""
from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import sys
import threading
from pathlib import Path

logging.getLogger("pdfminer").setLevel(logging.ERROR)     # 글꼴 정보 경고는 화면에 내지 않는다

PE_KIND, LIB_KIND, MAIN_KIND = "체육예술", "교양", "일반"
COLS = {"학기": "semester", "교과": "area", "과목": "subject", "학점": "credits", "단위수": "credits",
        "원점수/과목평균": "raw_avg", "원점수/과목평균(표준편차)": "raw_avg", "성취도": "achievement",
        "성취도(수강자수)": "achievement", "성취도별분포비율": "dist", "석차등급": "rank_grade",
        "수강자수": "takers", "이수여부": "achievement", "비고": "note"}


def _t(v) -> str:
    return re.sub(r"\s+", "", str(v)) if v is not None else ""


def _int(s):
    m = re.fullmatch(r"\d+", _t(s))
    return int(m.group()) if m else None


def is_saenggibu(path) -> bool:
    import pdfplumber
    with pdfplumber.open(path) as pdf:
        for p in pdf.pages[:12]:
            t = _t(p.extract_text() or "")
            if "교과학습발달상황" in t or ("담임성명" in t and "학적사항" in t):
                return True
    return False


def footer(table) -> dict | None:
    """맨 아래 표: [학교, 출력일, 쪽, '/', 전체쪽, '반', 3, '번호', 12, '성명', 이름] 모양. 칸 이름을 보고 찾는다."""
    cells = [_t(c) for row in table for c in row]
    if not {"반", "번호", "성명"} <= set(cells):
        return None

    def after(label):
        i = cells.index(label)
        for c in cells[i + 1:]:
            if c:
                return c
        return ""
    out = {"class": _int(after("반")), "number": _int(after("번호")), "name": after("성명")}
    for c in cells:
        m = re.search(r"(20\d\d)년(\d{1,2})월", c)
        if m:
            out["printed"] = (int(m.group(1)), int(m.group(2)))
            break
    if "/" in cells:
        i = cells.index("/")
        out["page"] = next((_int(c) for c in reversed(cells[:i]) if _int(c) is not None), None)
    return out


def _kind_of_title(title: str) -> str | None:
    if title.startswith("<"):
        if "체육" in title or "예술" in title or "실험" in title:
            return PE_KIND
        if "교양" in title:
            return LIB_KIND
    return None


def _header_map(row) -> dict | None:
    names = [_t(c) for c in row]
    if not names or names[0] != "학기" or "과목" not in names:
        return None
    return {i: COLS[n] for i, n in enumerate(names) if n in COLS}


def _parse_row(cells: dict, kind: str, problems: list) -> dict:
    r = {"kind": kind, "area": re.sub(r"\s+", "", cells.get("area") or "") or None,
         # 칸이 좁아 줄이 바뀐 과목명('인공지능 기⏎초')은 줄바꿈을 지우고 붙인다
         "subject": re.sub(r"\s+", " ", re.sub(r"\s*\n\s*", "", cells.get("subject") or "")).strip(),
         "credits": _int(cells.get("credits")), "raw": None, "avg": None, "std": None, "achievement": None,
         "dist": None, "rank_grade": None, "takers": None}
    ra = _t(cells.get("raw_avg"))
    if ra:
        m = re.fullmatch(r"(\d+(?:\.\d+)?)/(\d+(?:\.\d+)?)(?:\((\d+(?:\.\d+)?)\))?", ra)
        if m:
            r["raw"], r["avg"] = float(m.group(1)), float(m.group(2))
            r["std"] = float(m.group(3)) if m.group(3) else None
        else:
            problems.append(f"{r['subject']}: 원점수/과목평균 '{ra}'을 읽지 못함")
    ach = _t(cells.get("achievement"))
    if ach:
        m = re.fullmatch(r"([A-EP])(?:\((\d+)\))?", ach)
        if m:
            r["achievement"] = m.group(1)
            if m.group(2):
                r["takers"] = int(m.group(2))
        else:
            problems.append(f"{r['subject']}: 성취도 '{ach}'를 읽지 못함")
    dist = _t(cells.get("dist"))
    if dist:
        r["dist"] = dist
    rg = _t(cells.get("rank_grade"))
    if rg:
        m = re.fullmatch(r"(\d)(?:\((\d+)\))?", rg)
        if m:
            r["rank_grade"] = int(m.group(1))
            if m.group(2):
                r["takers"] = int(m.group(2))
        else:
            problems.append(f"{r['subject']}: 석차등급 '{rg}'을 읽지 못함")
    tk = _t(cells.get("takers"))
    if tk:
        if _int(tk) is None:
            problems.append(f"{r['subject']}: 수강자수 '{tk}'를 읽지 못함")
        else:
            r["takers"] = _int(tk)
    if r["raw"] is not None and not 0 <= r["raw"] <= 100:
        problems.append(f"{r['subject']}: 원점수가 0~100이 아님")
    if r["rank_grade"] is not None and not 1 <= r["rank_grade"] <= 9:
        problems.append(f"{r['subject']}: 석차등급이 1~9가 아님")
    if r["credits"] is None:
        problems.append(f"{r['subject']}: 학점을 읽지 못함")
    return r


class _Student:
    def __init__(self, foot):
        self.foot = foot
        self.history = []          # [{grade, class, number}]
        self.rows = []
        self.problems = []
        self.started = False       # '교과학습발달상황'에 들어왔는지
        self.grade = None          # 지금 읽는 [N학년]
        self.kind = None           # 지금 이어지는 표의 종류
        self.hmap = None
        self.ncols = 0
        self.semester = None
        self.credit_sum = 0
        self.credit_subjects = []  # 검산이 틀렸을 때 어떤 과목을 읽었는지 보여 주려고
        self.pages = 0
        self.texts = []            # [학년, 영역, 글 조각(줄바꿈 그대로)]  세특은 학년마다 한 덩이로 모아 나중에 과목으로 나눈다
        self.tkind = None          # 지금 이어지는 글 표: act(창체) · beh(행특) · sek(세특)
        self.tgrade = self.tarea = None
        self.tcols = 0

    def add_text(self, area, body):
        body = RRN.sub("******-*******", body or "").strip()
        if len(_t(body)) < 2 or _t(body) == "해당사항없음":
            return
        for x in self.texts:
            if x[0] == self.tgrade and x[1] == area:
                x[2] += "\n" + body
                return
        self.texts.append([self.tgrade, area, body])


def _history(table) -> list[dict] | None:
    """1쪽 '학년 | 학과 | 반 | 번호 | 담임성명' 표. 담임 이름 칸은 읽지 않는다."""
    for i, row in enumerate(table):
        names = [_t(c) for c in row]
        if "담임성명" in names and "반" in names and "번호" in names:
            ci, ni = names.index("반"), names.index("번호")
            out = []
            for r in table[i + 1:]:
                g, c, n = _int(r[0]), _int(r[ci]), _int(r[ni])
                if g and c and n:
                    out.append({"grade": g, "class": c, "number": n})
            return out
    return None


RRN = re.compile(r"\d{6}\s*-\s*[1-4]\d{6}")
ACT = {"자율·자치활동": "자율", "자율활동": "자율", "자율자치활동": "자율", "동아리활동": "동아리", "진로활동": "진로", "봉사활동": "봉사"}


def _take_text(st: _Student, rows: list[list]) -> bool:
    """창체·행특·세특 글이 든 표면 읽고 True."""
    top = "".join(_t(c) for c in rows[0]).replace("ㆍ", "·")
    if "창의적체험활동상황" in top or "행동특성및종합의견" in top:
        kind, rows = ("act" if "창의적" in top else "beh"), rows[1:]
    elif "세부능력및특기사항" in top and st.started and len(top) < 40:
        kind, rows = "sek", rows[1:]
    elif st.tkind and len(rows[0]) == st.tcols and _t(rows[0][0]) in ("", "1", "2", "3") and st.tkind != "sek":
        kind = st.tkind                            # 머리줄 없이 다음 쪽으로 이어진 표
    elif st.tkind == "sek" and st.started and len(rows[0]) == 1 and len(top) > 40 and not top.startswith("<"):
        kind = "sek"
    else:
        st.tkind = None
        return False
    st.tkind = kind
    if rows:
        st.tcols = len(rows[0])
    for row in rows:
        cells = [_t(c).replace("ㆍ", "·") for c in row]
        if kind == "sek":
            st.tgrade = st.grade
            st.add_text("세특", "\n".join(c for c in row if c))
            continue
        if "영역" in cells or cells[0] == "학년":
            continue
        if cells[0] in ("1", "2", "3"):
            st.tgrade = int(cells[0])
        if st.tgrade is None:
            continue
        if kind == "beh":
            st.add_text("행특", max((c or "" for c in row[1:]), key=len, default=""))
            continue
        st.tarea = next((ACT[c] for c in cells if c in ACT), st.tarea)
        if "희망분야" in cells:
            st.add_text("희망분야", next((c for c in row[cells.index("희망분야") + 1:] if _t(c)), ""))
            continue
        body = max((c or "" for c, k in zip(row[1:], cells[1:]) if k not in ACT), key=len, default="")
        if st.tarea and len(_t(body)) > 5:
            st.add_text(st.tarea, body)
    return True


def _word(s):
    return re.sub(r"^[^가-힣A-Za-z0-9]+|[^가-힣A-Za-z0-9]+$", "", s)


def words_in(bodies) -> dict:
    """줄 가운데 낱말(줄 끝에서 잘리지 않은 것)과 나온 횟수."""
    out = {}
    for b in bodies:
        for ln in b.split("\n"):
            for w in ln.split()[1:-1]:
                w = _word(w)
                if w:
                    out[w] = out.get(w, 0) + 1
    return out


ALONE_NO = set("를을이가은는의에와과도만로서께랑적제성화들함임음력감점상율량체법며고여")     # 줄 앞에 혼자 오면 앞말에 붙는 글자
ENDS = re.compile(r"(을|를|은|는|이|가|의|에|에서|에게|으로|로|와|과|도|만|며|하여|하고|하는|해|한|할|된|및|고|게|던|보다|부터|까지|통해|대해|위해)$")


TAIL = re.compile(r"(하[는려여며고였]|적[인으]|[었였았겠]|성[이을은과]|되[는어며었]|해$)")               # 앞말에 붙여 쓰는 꼬리
ALONE_OK = set("및등이그한수것더각팀글데후시중때전본두세네첫또잘못꼭왜곧내제새온옛몸말물빛열힘점면선원값식글책꿈길일날곳쪽뒤앞속밖위")     # 한 글자로도 쓰는 말


def join_lines(body: str, words: dict) -> str:
    """칸 너비에 맞춰 잘린 줄을 잇는다. 낱말 한가운데서 잘린 자리는 붙이고, 낱말 사이는 띄운다."""
    out = ""
    for ln in body.split("\n"):
        ln = re.sub(r"\s+", " ", ln).strip()
        if not ln:
            continue
        if not out:
            out = ln
            continue
        a, b = _word(out.split(" ")[-1]), _word(ln.split(" ")[0])
        glue = False
        if re.match(r"[.,)\]'’”·]", ln):
            glue = True
        elif re.search(r"[가-힣A-Za-z0-9]$", out) and re.match(r"[가-힣A-Za-z0-9]", ln):
            j, na, nb = words.get(_word(out.split(" ")[-1] + ln.split(" ")[0]), 0), words.get(a, 0), words.get(b, 0)
            if len(b) == 1 and b in ALONE_NO or TAIL.match(b) and (b[0] in "었였았겠" or not ENDS.search(a)) or len(a) == 1 and a not in ALONE_OK and re.match("[가-힣]", a):
                glue = True
            elif j:
                glue = not na or not nb or j >= na + nb
            else:
                glue = not na and not nb and not ENDS.search(a)
        out += ln if glue else " " + ln
    return out


def split_subjects(text: str, known) -> list[tuple[str, str]]:
    """세특 한 덩이 → [(과목, 글)]. 줄 앞의 '과목: '에서 나눈다. 아는 과목 이름일 때만 나눈다(본문의 쌍점과 헷갈리지 않게)."""
    import subjects
    keys = {_t(k): k for k in known}

    def ok(name):
        n = _t(name)
        parts = n.split("·")
        real = lambda x: x in keys or bool(subjects.norm(x) in subjects.FULL)  # noqa: E731
        return real(n) or all(real(p) for p in parts)
    heads = [m for m in re.finditer(r"(?:^|\n)[ \t]*(?:\(([12])학기\)[ \t]*)?([^\n:.]{1,30}(?:\n[^\n:.]{1,16})?)[ \t]*:(?=\s)", text) if ok(m.group(2))]
    if not heads:
        return [("", text)] if len(_t(text)) >= 15 else []
    out = [("", text[:heads[0].start()])] if len(_t(text[:heads[0].start()])) >= 15 else []
    for m, nx in zip(heads, heads[1:] + [None]):
        # 이름이 줄 끝에서 잘렸으면 띄어쓰기를 알 수 없으므로 성적 표에 적힌 이름을 쓴다
        full = _t(m.group(2))
        name = keys.get(full) or "·".join(keys.get(p) or subjects.FULL.get(subjects.norm(p), p) for p in full.split("·"))
        body = text[m.end():nx.start() if nx else len(text)].strip()
        if body:
            out.append((name + (f" ({m.group(1)}학기)" if m.group(1) else ""), body))
    return out


def _texts(students: list):
    """읽은 글 조각을 줄을 이어 [{grade, area, subject, body}]로. 파일 전체의 낱말로 줄을 잇는다."""
    words = words_in(x[2] for s in students for x in s.texts)
    for s in students:
        got = {}
        for g, area, body in s.texts:
            if g is None:
                continue
            parts = split_subjects(body, [r["subject"] for r in s.rows]) if area == "세특" else [("", body)]
            for subj, b in parts:
                b = join_lines(b, words)
                got[(g, area, subj)] = got[(g, area, subj)] + " " + b if (g, area, subj) in got else b
        s.out_texts = [{"grade": g, "area": a, "subject": sj, "body": b} for (g, a, sj), b in got.items()]


def _take_table(st: _Student, rows: list[list]):
    if not rows:
        return
    first = _t(rows[0][0])
    kind = _kind_of_title(first)
    if kind:
        st.kind, st.hmap, st.semester, st.credit_sum = kind, _header_map(rows[1]) if len(rows) > 1 else None, None, 0
        st.credit_subjects = []
        st.ncols = len(rows[1]) if len(rows) > 1 else 0
        body = rows[2:]
    elif _header_map(rows[0]) and "원점수/과목평균" not in "".join(_t(c) for c in rows[0]):
        # 체육·예술 표나 교양 표가 다음 쪽으로 이어지면 제목('<체육·예술…>') 없이 머리줄만 다시 나온다
        k = LIB_KIND if "이수여부" in [_t(c) for c in rows[0]] else PE_KIND
        if st.kind != k:
            st.semester, st.credit_sum, st.credit_subjects = None, 0, []
        st.kind, st.hmap, st.ncols = k, _header_map(rows[0]), len(rows[0])
        body = rows[1:]
    elif _header_map(rows[0]):
        if st.kind != MAIN_KIND:                  # 새 일반 과목 표(이어지는 표면 학기·학점 합을 그대로 둔다)
            st.semester, st.credit_sum, st.credit_subjects = None, 0, []
        st.kind, st.hmap, st.ncols = MAIN_KIND, _header_map(rows[0]), len(rows[0])
        body = rows[1:]
    elif st.kind and st.hmap and len(rows[0]) == st.ncols and (first.isdigit() or first == ""):
        body = rows                               # 머리줄 없이 다음 쪽으로 이어진 표
    else:
        st.kind = st.hmap = None                  # 세부능력 및 특기사항 등: 읽지 않는다
        return
    if st.grade is None:
        st.problems.append("[N학년] 표시보다 성적 표가 먼저 나옴")
        return
    for row in body:
        c0 = _t(row[0])
        if c0.startswith("이수학점"):
            tot = next((_int(x) for x in row[1:] if _int(x) is not None), None)
            if tot is not None and tot != st.credit_sum:
                st.problems.append(f"{st.grade}학년 {st.kind} 과목: 학점 합 {st.credit_sum}이 이수학점 합계 {tot}와 다름 "
                                   f"(읽은 과목: {', '.join(st.credit_subjects) or '없음'})")
            st.credit_sum, st.semester, st.credit_subjects = 0, None, []
            continue
        if c0.startswith("※"):
            continue
        cells = {st.hmap[i]: row[i] for i in st.hmap if i < len(row)}
        if not _t(cells.get("subject")):
            continue
        sem = _int(cells.get("semester"))
        if sem is not None:
            st.semester = sem
        if st.semester not in (1, 2):
            st.problems.append(f"{st.grade}학년 {_t(cells.get('subject'))}: 학기를 알 수 없음")
            continue
        r = _parse_row(cells, st.kind, st.problems)
        r["grade"], r["semester"] = st.grade, st.semester
        st.credit_sum += r["credits"] or 0
        st.credit_subjects.append(f"{r['semester']}학기 {r['subject']} {r['credits']}")
        st.rows.append(r)


def _page(page) -> dict:
    """한 쪽에서 아래쪽 표(foot)와, 위에서 아래 순서로 [N학년] 표시·제목·표를 꺼낸다. 다른 쪽과 상관없어 여러 쪽을 함께 읽을 수 있다."""
    tables = page.find_tables()
    foot, foot_t = None, None
    for t in tables:
        f = footer(t.extract())
        if f:
            foot, foot_t = f, t
    events = []
    if foot:
        for w in page.extract_words():
            m = re.fullmatch(r"\[([123])학년\]", w["text"])
            if m:
                events.append((w["top"], 0, "grade", int(m.group(1))))
            if "교과학습발달상황" in w["text"]:
                events.append((w["top"], 0, "start", None))
            if w["text"] in ("독서활동상황", "행동특성"):
                events.append((w["top"], 0, "stop", None))
        for t in tables:
            if t is not foot_t:
                events.append((t.bbox[1], 1, "table", t.extract()))
    page.close()           # 반 전체 파일(수백 쪽)을 읽는 동안 메모리가 쌓이지 않게
    return {"foot": foot, "events": [[k, v] for _, _, k, v in sorted(events, key=lambda e: (e[0], e[1]))]}


def _helpers(n_pages: int) -> int:
    """함께 읽을 일꾼 수. 쪽이 적거나 컴퓨터가 작으면 1(혼자 읽음)."""
    cpu = os.cpu_count() or 1
    return min(4, cpu - 1 if cpu > 2 else cpu, max(1, n_pages // 4))


def _pages(path, on_page=None, helpers=None) -> list[dict]:
    """모든 쪽을 _page로 읽는다. 쪽이 많으면 파이썬을 몇 개 더 켜서 나누어 읽는다(글은 파일로 남기지 않고 바로 주고받는다).
    일꾼이 하나라도 잘못되면 못 읽은 쪽은 여기서 직접 읽는다."""
    import pdfplumber
    with pdfplumber.open(path) as pdf:
        n = len(pdf.pages)
        got, lock = {}, threading.Lock()

        def put(i, d):
            with lock:
                got[i] = d
                if on_page:
                    on_page(len(got), n)

        k = helpers or _helpers(n)
        if on_page:
            on_page(0, n)
        if k > 1:
            procs, threads = [], []

            def listen(p):
                try:
                    for line in p.stdout:
                        put(*json.loads(line))
                except ValueError:           # 끊긴 줄: 못 받은 쪽은 아래에서 읽는다
                    pass

            try:
                for w in range(k):
                    p = subprocess.Popen([sys.executable, str(Path(__file__).resolve()), str(path), str(w), str(k)], stdin=subprocess.DEVNULL,
                                         stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                    procs.append(p)
                    threads.append(threading.Thread(target=listen, args=(p,), daemon=True))
                    threads[-1].start()
            except OSError:                  # 새 파이썬을 켤 수 없는 컴퓨터
                pass
            for t in threads:
                t.join()
            for p in procs:
                p.stdout.close()
                p.wait()
        for i in range(n):
            if i not in got:
                put(i, _page(pdf.pages[i]))
    return [got[i] for i in range(n)]


def _help(path, w, k):
    """일꾼: w번째부터 k쪽씩 건너뛰며 읽어 한 줄에 한 쪽씩 내보낸다."""
    import pdfplumber
    with pdfplumber.open(path) as pdf:
        for i in range(w, len(pdf.pages), k):
            sys.stdout.write(json.dumps([i, _page(pdf.pages[i])]) + "\n")
            sys.stdout.flush()


def read_pdf(path, on_page=None, helpers=None) -> dict:
    """on_page(읽은 쪽, 전체 쪽): 진행을 알릴 때. → {students:[{name, class, number, printed, school_year, cur_grade, history, rows, problems, first_page}], problems}"""
    out = {"students": [], "problems": []}
    st = None
    for pno, pg in enumerate(_pages(path, on_page, helpers), start=1):
        foot = pg["foot"]
        if foot and foot.get("printed"):
            foot["printed"] = tuple(foot["printed"])        # 일꾼에게서 받으면 목록으로 온다
        if not foot:
            out["problems"].append(f"{pno}쪽: 아래쪽 반·번호·성명 표를 찾지 못함")
            continue
        key = (foot["class"], foot["number"], foot["name"])
        if st is None or foot.get("page") == 1 or key != (st.foot["class"], st.foot["number"], st.foot["name"]):
            st = _Student(foot)
            st.first_page = pno
            out["students"].append(st)
        st.pages += 1
        for kind, v in pg["events"]:
            if kind == "start":
                st.started = True
            elif kind == "stop":
                st.started = False
            elif kind == "grade" and st.started:
                st.grade, st.kind, st.hmap = v, None, None
            elif kind == "table":
                if not st.history:
                    h = _history(v)
                    if h:
                        st.history = h
                        continue
                if v and _take_text(st, v):
                    if st.started:
                        st.kind = st.hmap = None
                    continue
                if st.started:
                    _take_table(st, v)
    _texts(out["students"])
    res = []
    for s in out["students"]:
        f = s.foot
        d = {"name": f["name"], "class": f["class"], "number": f["number"], "printed": f.get("printed"),
             "history": s.history, "rows": s.rows, "problems": list(s.problems), "first_page": s.first_page, "texts": s.out_texts}
        if not s.history:
            d["problems"].append("1쪽의 학년·반·번호 표를 찾지 못함")
        if not f.get("printed"):
            d["problems"].append("출력 날짜를 찾지 못함(학년도를 정할 수 없음)")
        if s.history and f.get("printed"):
            y, m = f["printed"]
            d["school_year"] = y if m >= 3 else y - 1
            cur = s.history[-1]
            d["cur_grade"] = cur["grade"]
            if (cur["class"], cur["number"]) != (f["class"], f["number"]):
                d["problems"].append("1쪽 표의 지금 반·번호와 아래쪽 반·번호가 다름")
        d["who_ok"] = not d["problems"][len(s.problems):]        # 누구인지는 분명한지(성적 검산이 틀려도 글은 저장할 수 있다)
        if not s.rows and not d["problems"]:
            d["problems"].append("교과학습발달상황 성적 표를 찾지 못함")
        seen = set()
        for r in s.rows:
            k = (r["grade"], r["semester"], r["subject"])
            if k in seen:
                d["problems"].append(f"{r['grade']}학년 {r['semester']}학기 {r['subject']}이 두 번 나옴")
            seen.add(k)
        res.append(d)
    out["students"] = res
    if not res:
        out["problems"].append("학생부 쪽을 찾지 못함")
    return out


def year_of(stu: dict, grade: int) -> int:
    return stu["school_year"] - (stu["cur_grade"] - grade)


if __name__ == "__main__":
    _help(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]))

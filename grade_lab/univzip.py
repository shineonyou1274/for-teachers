"""대입 자료를 단원별 글 파일로 정리한 묶음(.zip) 읽기. 엑셀 양식(univdata.py)과 같은 자리에 저장된다. 학생 자료는 없다.

묶음 안의 '단원별/2-4_정시.md'처럼 단원 번호로 시작하는 글 파일에서 SPEC에 적은 절의 표만 읽는다. 칸의 글은 고치지 않는다.
"""
from __future__ import annotations

import re
import zipfile

from univdata import SKIP, base

MAX_FILE, MAX_TOTAL = 3 * 1024 * 1024, 20 * 1024 * 1024

# (열쇠, 보이는 이름, [(단원 파일 앞 글자, 절 제목 모양)])
SPEC = [
    ("jeongsi", "정시 모집인원", [("2-4", r"2-10\.")]),
    ("open", "무전공(전공자율선택)", [("4-4", r"3-1\.")]),
    ("local", "지역인재전형", [("3-2", r"3-3\.")]),
    ("local_n", "지역인재 인원 변화", [("3-2", r"3-1\.")]),
    ("balance", "지역균형(수도권)", [("2-1b", r"2-1\.")]),
    ("docs", "교과전형의 서류 반영", [("2-1a", r"2-4\.")]),
    ("elective", "진로·융합 과목 반영", [("2-1b", r"2-4\.")]),
    ("essay", "논술", [("2-3", r"3\. ")]),
    ("rural", "농어촌", [("3-1", r"4-[456]\.")]),
    ("equal", "기회균형(통합)", [("3-1", r"4-[123]\.")]),
    ("basic", "기초·차상위·한부모", [("3-1", r"4-[789]\.")]),
    ("voc", "특성화고", [("3-1", r"4-1[01]\.")]),
    ("special", "장애인 등 대상자", [("3-1", r"4-1[23]\.")]),
    ("indep", "자립지원 대상자", [("3-1", r"4-1[45]\.")]),
    ("merit", "국가보훈", [("3-1", r"4-16\.")]),
    ("med", "의·치·약·한·수의예", [("4-1a", r"3-1\."), ("2-2", r"3-4\."), ("4-1be", r"[1-4]-[12]\.")]),
    ("doctor", "지역의사제", [("4-1f", r"3-[13]\.")]),
    ("nurse", "간호 수능 최저(교과)", [("2-1a", r"3-3\.")]),
    ("edu", "교대·초등교육", [("4-2", r"대학별 모집인원 비교표|수시 일반전형|지역인재전형 대학별|정시 일반전형")]),
    ("sci", "이공계 특성화대학", [("4-2", r"대학별 모집인원 요약표|(?:KAIST|GIST|DGIST|UNIST|KENTECH)\(")]),
    ("contract", "계약학과", [("4-5", r"3-[12]\.")]),
    ("newtech", "첨단학과", [("4-5", r"3-[34]\.")]),
    ("arts", "예체능(실기 없는 전형)", [("4-6", r"3-[1-4]-\d+\.")]),
]


# ---------- 묶음 파일 읽기 ----------

def _names(z):
    """압축 안의 파일 이름. 한글 표시가 빠진 압축은 이름이 깨져 있어 되살린다."""
    for i in z.infolist():
        n = i.filename
        if not i.flag_bits & 0x800:
            for enc in ("utf-8", "cp949"):
                try:
                    n = i.filename.encode("cp437").decode(enc)
                    break
                except (UnicodeDecodeError, UnicodeEncodeError):
                    pass
        yield i, n.replace("\\", "/").rsplit("/", 1)[-1]


def _units(z):
    """{단원: 묶음 항목}. 이름이 '2-4_….md'인 파일만."""
    want = {p for _, _, xs in SPEC for p, _ in xs}
    out = {}
    for i, n in _names(z):
        m = re.match(r"(\d-\d[a-z]*)_.*\.md$", n)
        if m and "json" not in n and m[1] in want:
            out.setdefault(m[1], i)
    return out


def is_bundle(path) -> bool:
    try:
        with zipfile.ZipFile(path) as z:
            return len(_units(z)) >= 3
    except (zipfile.BadZipFile, OSError):
        return False


def _cells(line):
    return [re.sub(r"\*\*(.+?)\*\*", r"\1", c.strip()) for c in line.strip().strip("|").split("|")] if line.strip() != "|" else []


def _page(text):
    """'책 197~204쪽(PDF 2~9쪽)' → '197~204'."""
    m = re.search(r"책 ([\d~·, ]+)", re.sub(r"\(PDF[^)]*\)", "", text or ""))
    return m[1].strip(" ,·") if m else ""


KINDS4 = ("교과 일반전형", "종합 일반전형", "논술전형", "정시 일반전형")


def _sub(unit, title, parent, above, nth):
    """표 하나의 이름. 한 갈래에 표가 여럿일 때 구분하는 데 쓴다."""
    if unit == "4-1be":
        dept = re.sub(r"^\d+\. |대학.*|\(.*", "", parent).strip()
        return f"{dept} · " + ("모집인원" if re.match(r"\d-1\.", title) else KINDS4[min(nth, 3)])
    if unit == "4-1a":
        return "의예 · 모집인원"
    if unit == "2-2":
        return "의예 · 종합전형 수능 최저"
    if unit == "2-1a":
        return "간호 모집단위" if title.startswith("3-3") else "서류·성취도를 반영하는 교과전형"
    t = re.sub(r"^[\d-]+\. |\s*[—(].*$", "", title).strip()
    t = t.replace("기초생활수급자·차상위계층·한부모가족 지원대상자", "기초·차상위·한부모").replace(" 특별전형", "").replace("의치약한수계열", "의약계열")
    if unit == "4-1f":
        return "인원" if title.startswith("3-1") else "전형 방법과 수능 최저"
    if unit == "4-2":
        return re.sub(r"^(?:대학별 )?|대학별 전형 방법$", "", t).strip() or t
    m = re.match(r"\*\*(.+?)\*\*", above)
    if m and "의치약한수" in title:
        return f"{t} · {m[1]}"
    return t


def parse(text: str, unit: str):
    """단원 글 하나에서 SPEC에 맞는 표의 줄. [(갈래, 표 이름, 대학, 캠퍼스 이름, 지역, 칸 이름, 값, 쪽)], [읽지 못한 줄]"""
    want = [(k, re.compile(rx)) for k, _, xs in SPEC for p, rx in xs if p == unit]
    lines, out, bad = text.splitlines(), [], []
    title = parent = above = ""
    nth, i = 0, 0
    while i < len(lines):
        ln = lines[i]
        h = re.match(r"(#+) +(.*)", ln)
        if h:
            if len(h[1]) == 2:
                parent = h[2]
            title, above, nth = h[2].strip(), "", 0
        elif ln.strip() and not ln.startswith("|"):
            above = ln.strip()
        if not (ln.startswith("|") and i + 1 < len(lines) and re.fullmatch(r"\|[\s:|-]+", lines[i + 1].strip())):
            i += 1
            continue
        head, j = _cells(ln), i + 2
        while j < len(lines) and lines[j].startswith("|"):
            j += 1
        sec = next((k for k, rx in want if rx.match(title)), None)
        if sec:
            sub, last = _sub(unit, title, parent, above, nth), ""
            nth += 1
            own = re.match(r"(KAIST|GIST|DGIST|UNIST|KENTECH)\(", title)
            for k in range(i + 2, j):
                r = _cells(lines[k])
                if len(r) != len(head):
                    bad.append(f"{unit} {title[:30]} {k + 1}번째 줄: 칸 수가 다름")
                    continue
                d = dict(zip(head, r))
                name = own[1] if own else d.get("대학", "")
                reg = next((d[c] for c in ("지역", "권역", "광역권 묶음") if c in d), "")
                reg = last = reg or last
                if SKIP.search(name) or SKIP.search(base(name)):
                    continue
                page = next((_page(d[c]) or d[c] for c in ("쪽", "쪽수", "책 쪽", "근거") if d.get(c)), "") or _page(title) or _page(above)
                keep = [(c, re.sub(r";? ?세부 기록 3-2", "", v)) for c, v in d.items()
                        if c not in ("번호", "지역", "권역", "대학", "쪽", "쪽수", "책 쪽", "근거", "3-2 대조")]
                out.append((sec, sub, base(name), name, reg, tuple(c for c, _ in keep), tuple(v for _, v in keep), page))
        i = j
    return out, bad


def _col(c: str) -> str:
    return {"수능최저/모집단위 (원문)": "수능최저·모집단위"}.get(c, re.sub(r"[(]계산[)]|[(]명[)]", "", c))


def read_zip(path) -> dict:
    """univdata.read_xlsx와 같은 모양으로 돌려준다. 줄마다 모집요강과 대조한 것이 아니라 출처 칸은 비워 둔다."""
    rows, bad = [], []
    with zipfile.ZipFile(path) as z:
        units = _units(z)
        if sum(i.file_size for i in units.values()) > MAX_TOTAL or any(i.file_size > MAX_FILE for i in units.values()):
            raise ValueError("묶음 안의 글 파일이 너무 큽니다.")
        for u in sorted(units):
            got, b = parse(z.read(units[u]).decode("utf-8-sig"), u)
            rows += got
            bad += b
    out = []
    for key, label, _ in SPEC:                     # 갈래 차례대로
        rs = [r for r in rows if r[0] == key]
        if not rs:
            bad.append(f"'{label}' 표를 찾지 못했습니다.")
        one = len({r[1] for r in rs}) == 1
        out += [(label, "" if one else r[1], r[2], r[3], r[4], tuple(_col(c) for c in r[5]), r[6], "") for r in rs]
    return {"rows": out, "problems": bad}

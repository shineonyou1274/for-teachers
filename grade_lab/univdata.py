"""전국 대학 찾기와 대입 자료(모집요강 정리).

대학 이름과 지역(admissions/univ_list.json)은 프로그램에 들어 있고, 대학별 표(인원·방법·최저)는 관리자가 '대입 자료' 엑셀을
'자료 올리기'에 올려 넣는다. 빈 양식은 '자료 올리기'에서 받는다(forms.py). 새 파일을 넣으면 예전 자료는 통째로 바뀐다. 학생 자료는 없다.

엑셀 모양
  - '대입자료 안내' 시트: 이 이름의 시트가 있으면 대입 자료로 본다. 내용은 읽지 않는다.
  - 나머지 시트: 시트 이름이 갈래(예: 지역인재전형)이고 한 줄이 전형 하나. '대학'은 꼭 있어야 한다.
    '지역'은 권역으로 거를 때, '표'는 한 갈래 안에서 표를 나눌 때, '출처'는 맨 뒤에 보일 때 쓴다. 다른 칸은 이름을 마음대로 정한다.
  - 칸의 글은 적힌 그대로 보인다. 계산하거나 고치지 않는다.
학교 이름은 base()로 묶는다. 캠퍼스는 줄마다 그대로 보이고, 법으로 정한 분교는 다른 학교로 나눈다.
"""
from __future__ import annotations

import html
import io
import json
import re
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

import alumni
import univinfo

E = lambda s: html.escape("" if s is None else str(s))  # noqa: E731
FILE = Path(__file__).parent / "admissions" / "univ_list.json"
TABLE = """CREATE TABLE IF NOT EXISTS univ_data (
  id INTEGER PRIMARY KEY, sec TEXT NOT NULL, sub TEXT NOT NULL, univ TEXT NOT NULL, campus TEXT NOT NULL, region TEXT,
  cols TEXT NOT NULL, vals TEXT NOT NULL, src TEXT)"""
GUIDE = "대입자료 안내"
MAX_ROWS, MAX_COLS = 30000, 40
FORM = {        # 빈 양식의 시트와 칸
    "교과전형": ("지역", "대학", "전형명", "모집단위", "인원", "전형방법", "수능최저", "지원자격", "출처"),
    "종합전형": ("지역", "대학", "전형명", "모집단위", "인원", "전형방법", "수능최저", "지원자격", "출처"),
    "논술전형": ("지역", "대학", "전형명", "모집단위", "인원", "전형방법", "수능최저", "출처"),
    "정시 모집인원": ("지역", "대학", "모집군", "모집단위", "인원", "반영방법", "출처"),
    "지역인재전형": ("지역", "대학", "유형", "전형명", "인원", "전형방법", "수능최저", "출처"),
    "농어촌": ("지역", "대학", "유형", "전형명", "인원", "전형방법", "수능최저", "지원자격", "출처"),
}
NOTE = {        # 갈래 이름이 같으면 표 위에 보이는 안내
    "무전공(전공자율선택)": "'대학 알아 두기'의 자율전공·무전공 내용과 숫자가 다르면, 대학 시행계획으로 확인한 그쪽을 먼저 보세요.",
    "계약학과": "'대학 알아 두기'의 계약학과 내용과 숫자가 다르면, 대학 시행계획으로 확인한 그쪽을 먼저 보세요.",
    "지역인재전형": "지역인재는 그 대학이 있는 권역의 고교에서 입학부터 졸업까지 다녀야 합니다. 의·치·한·약·간호는 중학교 조건도 있습니다.",
    "농어촌": "지원 자격(거주·재학 기간, 6년·12년 유형)은 대학마다 다르니 학생마다 모집요강으로 확인해 주세요.",
}
AREAS = {"서울": ("서울",), "경기·인천": ("경기", "인천"), "강원": ("강원",), "충청": ("대전", "세종", "충남", "충북", "충청"), "대구·경북": ("대구", "경북", "경산"),
         "부산·울산·경남": ("부산", "울산", "경남"), "호남": ("광주", "전남", "전북", "호남"), "제주": ("제주",)}
# 법으로 정한 분교는 본교와 다른 학교로 나눈다(합격선과 지원 자격이 다르다)
BRANCH = {"고려대(세종)": "고려대 세종캠퍼스", "연세대(미래)": "연세대 미래캠퍼스", "한양대(ERICA)": "한양대 ERICA",
          "건국대(글로컬)": "건국대 글로컬캠퍼스", "동국대(WISE)": "동국대 WISE캠퍼스"}
SAME = {"한국외국어대": "한국외대", "포항공과대": "POSTECH", "서울과기대": "서울과학기술대", "차 의과학대": "차의과학대"}
SKIP = re.compile(r"합계|소계|공통|전체|^\(|^$")


def base(name: str) -> str:
    """책의 대학 이름(캠퍼스·모집단위가 붙은 것)을 한 학교 이름으로."""
    s = re.sub(r"\s+", " ", (name or "").strip())
    if s in BRANCH.values():
        return s
    for k, v in BRANCH.items():
        if s.startswith(k):
            return v
    s = re.sub(r"\(.*", "", s).strip()                      # 충북대(청주) 약학과 → 충북대
    s = re.sub(r"(?<=대) \S.*$", "", s)                      # 이화여대 약학 · 단국대 천안캠퍼스
    return SAME.get(s, s)


def area_of(region: str) -> str | None:
    r = region or ""
    return next((a for a, xs in AREAS.items() if any(x in r for x in xs)), None)


# ---------- 엑셀 ----------

def _t(v) -> str:
    if v is None:
        return ""
    if isinstance(v, float) and v.is_integer():
        v = int(v)
    return re.sub(r"[ \t]+", " ", str(v)).strip()


def _open(path):
    import openpyxl
    return openpyxl.load_workbook(path, read_only=True, data_only=True)


def is_workbook(path) -> bool:
    wb = _open(path)
    try:
        return GUIDE in wb.sheetnames
    finally:
        wb.close()


def read_xlsx(path) -> dict:
    """{"rows": [(갈래, 표, 대학, 적힌 이름, 지역, 칸 이름, 값, 출처)], "problems": [...]}"""
    wb, rows, bad = _open(path), [], []
    try:
        for ws in wb.worksheets:
            if ws.title == GUIDE:
                continue
            ws.reset_dimensions()
            head, sec, n = None, ws.title.strip(), 0
            for k, line in enumerate(ws.iter_rows(max_col=MAX_COLS, values_only=True), 1):
                r = [_t(v) for v in line]
                if head is None:
                    if "대학" in r:
                        head = r
                    elif k >= 10:
                        break
                    continue
                if not any(r):
                    continue
                d = {}
                for c, v in zip(head, r):
                    if c and c not in d:
                        d[c] = v
                name = d.pop("대학")
                if not name:
                    bad.append(f"'{sec}' {k}번째 줄: 대학 이름이 비어 있음")
                    continue
                if SKIP.search(name):
                    continue
                reg, sub, src = d.pop("지역", ""), d.pop("표", ""), d.pop("출처", "")
                rows.append((sec, sub, base(name), name, reg, tuple(d), tuple(d.values()), src))
                n += 1
                if len(rows) > MAX_ROWS:
                    raise ValueError(f"한 번에 {MAX_ROWS:,}줄까지 넣을 수 있습니다.")
            if head is None:
                bad.append(f"'{sec}' 시트: '대학' 칸이 있는 제목 줄을 찾지 못해 건너뜀")
            else:
                new = sorted({r[2] for r in rows[len(rows) - n:]} - {u for u, _, _ in univs()})
                if new:
                    bad.append(f"'{sec}' 시트: 대학 목록에 없는 이름이라 찾기에 나오지 않음(갈래별 표에는 나옴): " + ", ".join(new[:10]))
    finally:
        wb.close()
    return {"rows": rows, "problems": bad}


def write_xlsx(sheets: dict, guide=()) -> bytes:
    """{시트 이름: [제목 줄, 줄, …]} → 대입 자료 엑셀. 빈 양식도 이것으로 만든다."""
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = GUIDE
    for g in ("이 파일은 '대입 자료' 엑셀입니다. 이 시트는 지우지 마세요(이름으로 파일을 알아봅니다).",
              "시트 이름이 갈래가 되고, 한 줄에 전형 하나를 적습니다. 시트를 더하거나 지워도 됩니다.",
              "'대학'은 꼭 적습니다. '지역'은 권역으로 거를 때 씁니다(예: 경남). '출처'에는 모집요강 이름과 쪽, 또는 주소를 적습니다.",
              "그 밖의 칸은 이름을 바꾸거나 더해도 됩니다. 적은 글이 화면에 그대로 나옵니다.",
              "분교는 '고려대 세종캠퍼스'처럼 적고, 같은 대학의 캠퍼스는 '강원대(춘천)'처럼 적습니다.",
              "올릴 때마다 예전 대입 자료는 이 파일로 통째로 바뀝니다. 학생 이름이나 성적은 적지 마세요.", *guide):
        ws.append([g])
    ws.column_dimensions["A"].width = 110
    for name, lines in sheets.items():
        ws = wb.create_sheet(name)
        for i, line in enumerate(lines, 1):
            for j, v in enumerate(line, 1):
                if v != "":
                    c = ws.cell(i, j, str(v))
                    c.data_type = "s"            # '='로 시작하는 글이 계산식이 되지 않게
                    c.alignment = Alignment(vertical="top", wrap_text=i > 1)
                    if i == 1:
                        c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="1B2440")
        for j, h in enumerate(lines[0], 1):
            ws.column_dimensions[get_column_letter(j)].width = 34 if re.search("방법|최저|비고|자격|출처", h) else 16
        ws.freeze_panes = "A2"
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def form_xlsx() -> bytes:
    return write_xlsx({k: [v] for k, v in FORM.items()})


def save(con, res) -> dict:
    con.execute(TABLE)
    con.execute("DELETE FROM univ_data")
    con.execute("DROP TABLE IF EXISTS guide119")          # 예전 판이 쓰던 표
    con.executemany("INSERT INTO univ_data (sec, sub, univ, campus, region, cols, vals, src) VALUES (?,?,?,?,?,?,?,?)",
                    [(s, b, u, c, r, json.dumps(h, ensure_ascii=False), json.dumps(v, ensure_ascii=False), p) for s, b, u, c, r, h, v, p in res["rows"]])
    con.commit()
    return stat(con)


def stat(con) -> dict:
    con.execute(TABLE)
    n, u = con.execute("SELECT COUNT(*), COUNT(DISTINCT univ) FROM univ_data").fetchone()
    return {"rows": n, "univs": u}


def secs(con) -> list[str]:
    """올린 파일의 시트 차례대로."""
    con.execute(TABLE)
    return [s for s, in con.execute("SELECT sec FROM univ_data GROUP BY sec ORDER BY MIN(id)")]


def load(con, univ=None, sec=None) -> list[dict]:
    con.execute(TABLE)
    where = [(c, v) for c, v in (("univ", univ), ("sec", sec)) if v]
    sql = "SELECT sec, sub, univ, campus, region, cols, vals, src FROM univ_data" + (" WHERE " + " AND ".join(f"{c}=?" for c, _ in where) if where else "") + " ORDER BY id"
    return [{"sec": s, "sub": b, "univ": u, "campus": c, "region": r, "cols": tuple(json.loads(h)), "vals": json.loads(v), "src": p}
            for s, b, u, c, r, h, v, p in con.execute(sql, [v for _, v in where])]


# ---------- 대학 목록 ----------

@lru_cache(maxsize=1)
def univs() -> tuple:
    """((이름, (권역…), 자세한 탭 이름 또는 None), …) 이름순."""
    d = json.loads(FILE.read_text(encoding="utf-8"))
    return tuple((r["name"], tuple(r["areas"]), alumni.pane_of(r["name"])) for r in d["rows"])


def known(name) -> bool:
    return any(n == name for n, _, _ in univs())


# ---------- 화면 ----------

CSS = """
.uall{margin:0 0 12px;padding:12px 14px;border:1px solid var(--line);border-radius:12px;background:var(--surface)}
.uall .row{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-top:8px}
.uall button,.udata .chip2{font:inherit;font-size:13.5px;font-weight:600;padding:6px 12px;border-radius:99px;border:1px solid var(--line);background:var(--surface);color:var(--ink);cursor:pointer}
.uall button[aria-pressed=true]{background:var(--ink);color:var(--surface);border-color:var(--ink)}
.uall .names button{border-radius:9px;font-weight:500}.uall .names button.has{border-color:var(--navy);font-weight:700}
.uall input,.ufind input,.ufind select{font:inherit;font-size:14px;padding:8px 12px;border:1px solid var(--line);border-radius:10px;background:var(--surface);color:var(--ink);width:auto;max-width:100%}
.udata details{margin-top:8px}.udata summary{cursor:pointer;font-size:14px}
.gt{overflow:auto;max-height:560px;margin:6px 0 10px}.gt table{font-size:13px}.gt td,.gt th{padding:6px 8px;vertical-align:top}
.gt td{white-space:normal;text-align:left;min-width:44px}.gt td.w{min-width:170px}.gt td.m{min-width:92px}.gt th{text-align:left;white-space:nowrap;position:sticky;top:0;background:var(--surface)}
.gt td.u{font-weight:700;white-space:nowrap}.ufind form{min-width:0;max-width:100%}.ufind form div input{min-width:0;flex:1}.ufind .btn{white-space:nowrap}
"""


def _tables(rows, one=False) -> str:
    """같은 표끼리 모아 그린다. one: 한 대학 화면(캠퍼스가 하나뿐이면 대학 칸을 뺀다)."""
    by = {}
    for r in rows:
        by.setdefault((r["sub"], r["cols"]), []).append(r)
    out, areas = "", {n: a for n, a, _ in univs()}
    for (sub, cols), rs in by.items():
        full = [i for i, c in enumerate(cols) if any(r["vals"][i] for r in rs)]      # 모두 빈 칸은 내지 않는다
        who = not one or any(r["campus"] != r["univ"] for r in rs)
        wide = {i for i in full if max(len(r["vals"][i]) for r in rs) > 14}
        mid = {i for i in full if i not in wide and max(len(r["vals"][i]) for r in rs) > 5}
        th = ("<th>대학</th>" if who else "") + "".join(f"<th>{E(cols[i])}</th>" for i in full) + ("<th>출처</th>" if (pg := any(r["src"] for r in rs)) else "")
        trs = "".join(f"<tr data-name='{E(r['campus'])}' data-area='{E(area_of(r['region']) or '|'.join(areas.get(r['univ'], ())))}'>" + (f"<td class='u'>{E(r['campus'])}</td>" if who else "")
                      + "".join(f"<td{' class=w' if i in wide else ' class=m' if i in mid else ''}>{E(r['vals'][i])}</td>" for i in full) + (f"<td class='na'>{E(r['src'])}</td>" if pg else "") + "</tr>" for r in rs)
        out += (f"<div class='sub' style='margin-top:8px'><b>{E(sub)}</b></div>" if len(by) > 1 else "") + f"<div class='gt'><table><tr>{th}</tr>{trs}</table></div>"
    return out


FOOT = ("<div class='src' style='margin-top:8px'>관리자가 올린 대입 자료를 적힌 그대로 보여 줍니다. 앱이 모집요강과 대조한 자료가 아닙니다. "
        "지원 전에 대학 모집요강으로 다시 확인해 주세요.</div>")
EMPTY = "아직 대입 자료를 올리지 않았습니다. 관리자가 '자료 올리기'에 대입 자료 엑셀을 올리면 "


def part_html(con, name: str) -> str | None:
    """한 대학의 자료 조각. 학생 카드와 '대학 자료' 화면이 함께 쓴다."""
    if not known(name):
        return None
    import guides
    rows = load(con, univ=name)
    body = ""
    for t in secs(con):
        rs = [r for r in rows if r["sec"] == t]
        if rs:
            body += (f"<details><summary><b>{E(t)}</b> <span class='sub'>{len(rs)}줄</span></summary>"
                     + (f"<p class='sub' style='margin:4px 0'>{NOTE[t]}</p>" if t in NOTE else "") + _tables(rs, one=True) + "</details>")
    if body:
        body += FOOT
    elif stat(con)["rows"]:
        body = "<p class='sub'>올린 대입 자료에 이 대학이 없습니다.</p>"
    else:
        body = f"<p class='sub'>{EMPTY}이 자리에 나옵니다.</p>"
    return f"<div class='card adm udata' style='margin-top:12px'><h4>{E(name)} · 대입 자료</h4><p class='sub' style='margin:2px 0 0'>갈래를 누르면 표가 펼쳐집니다.</p>{body}</div>" + guides.univ_html(con, name)


def full_html(con, name: str) -> str | None:
    """자세한 탭이 없는 대학: 대입 자료와 '대학 알아 두기'를 함께."""
    p = part_html(con, name)
    if p is None:
        return None
    return (p + univinfo.name_html(name, base)
            + "<p class='sub' style='margin:10px 0 0'>이 대학은 모의고사와 견준 수능 최저, 교과 점수 계산이 아직 없습니다. 일반 전형의 최저와 반영 방법은 모집요강에서 확인해 주세요.</p>")


def lazy_html(pane: str) -> str:
    """자세한 탭 맨 아래: 누를 때 대입 자료를 불러온다(처음부터 넣으면 화면이 무거워진다)."""
    names = [n for n, _, p in univs() if p == pane]
    return "" if not names else ("<div class='udataload' style='margin-top:12px'><b>대입 자료</b> <span class='sub'>대학을 누르면 정시 인원, 지역인재, 농어촌 등의 표가 나옵니다.</span>"
                                    "<div style='display:flex;gap:6px;flex-wrap:wrap;margin-top:6px'>" + "".join(
        f"<button type='button' class='btn soft' data-u='{E(n)}'>{E(n)}</button>" for n in names) + "</div><div class='udatabox'></div></div>")


def finder_html() -> str:
    """대학 탭 아래의 '전국 대학'. 권역을 고르거나 이름을 적으면 그 대학 단추가 나온다."""
    n = len(univs())
    chips = "".join(f"<button type='button' data-a='{a}' aria-pressed='false'>{a} <span class='na'>{sum(a in x for _, x, _ in univs())}</span></button>" for a in AREAS)
    names = "".join(f"<button type='button' hidden data-u='{E(u)}' data-areas='{E('|'.join(a))}'" + (f" class='has' data-pane='{E(p)}'" if p else "") + f">{E(u)}</button>" for u, a, p in univs())
    return (f"<div class='uall noprint'><b>전국 대학 {n}곳에서 찾기</b> <a class='sub' href='/univ'>여러 대학 견주기</a>"
            "<p class='sub' style='margin:2px 0 0'>권역을 누르거나 이름을 적어 주세요. 진한 이름은 위 탭에 자세한 자료가 있는 대학입니다.</p>"
            f"<div class='row areas'>{chips}<input type='search' aria-label='대학 이름으로 찾기' placeholder='대학 이름'></div>"
            f"<div class='row names'>{names}</div></div>"
            "<section class='univother' hidden></section>"
            "<script>(function(){const box=document.querySelector('.uall'),as=[...box.querySelectorAll('.areas button')],ns=[...box.querySelectorAll('.names button')],"
            "q=box.querySelector('input'),other=document.querySelector('.univother'),tabs=[...document.querySelectorAll('.univbar button')];let area='';"
            "function show(){const w=q.value.trim();ns.forEach(b=>b.hidden=!((w&&b.dataset.u.toLowerCase().includes(w.toLowerCase()))||(!w&&area&&b.dataset.areas.split('|').includes(area))));"
            "as.forEach(b=>b.setAttribute('aria-pressed',!w&&b.dataset.a===area));}"
            "as.forEach(b=>b.addEventListener('click',()=>{q.value='';area=area===b.dataset.a?'':b.dataset.a;show();}));q.addEventListener('input',show);"
            "function get(u,full,el){el.innerHTML=\"<p class='sub'>불러오는 중입니다…</p>\";"
            "fetch('/univ/part?u='+encodeURIComponent(u)+(full?'&full=1':'')).then(r=>{if(!r.ok||r.redirected)throw 0;return r.text();}).then(t=>{if(el.dataset.now===u)el.innerHTML=t;})"
            ".catch(()=>{if(el.dataset.now===u)el.innerHTML=\"<div class='notice'>불러오지 못했습니다. 화면을 새로 고친 뒤 다시 눌러 주세요.</div>\";});}"
            "ns.forEach(b=>b.addEventListener('click',()=>{ns.forEach(x=>x.setAttribute('aria-pressed',x===b));"
            "if(b.dataset.pane){const t=tabs.find(x=>x.dataset.univ===b.dataset.pane);if(t){t.click();const g=[...document.querySelectorAll('.udataload button')].find(x=>x.dataset.u===b.dataset.u);if(g){g.click();}ns.forEach(x=>x.setAttribute('aria-pressed',x===b));return;}}"
            "tabs.forEach(x=>x.setAttribute('aria-selected',false));document.querySelectorAll('.univpane').forEach(p=>p.hidden=true);"
            "other.hidden=false;other.dataset.now=b.dataset.u;get(b.dataset.u,1,other);}));"
            "tabs.forEach(t=>t.addEventListener('click',()=>{other.hidden=true;ns.forEach(x=>x.setAttribute('aria-pressed',x.dataset.pane===t.dataset.univ));}));"
            "document.addEventListener('click',e=>{const b=e.target.closest('.udataload button');if(!b)return;const el=b.closest('.udataload').querySelector('.udatabox');"
            "el.dataset.now=b.dataset.u;get(b.dataset.u,0,el);});})();</script>")


def view(con, q: dict) -> str:
    """'대학 자료' 화면: 한 대학(u) 또는 한 갈래(sec)를 전국 대학끼리."""
    u, sec = q.get("u", ""), q.get("sec", "")
    ss = secs(con)
    sec = sec if sec in ss else next((s for s in ss if sec and sec in s), ss[0] if ss else "")
    if u and not known(u):
        near = [n for n, _, _ in univs() if u.strip().lower() in n.lower()]
        u = near[0] if len(near) == 1 else ""
    names = "".join(f"<option value='{E(n)}'>" for n, _, _ in univs())
    opts = "".join(f"<option{' selected' if t == sec and not u else ''}>{E(t)}</option>" for t in ss)
    top = ("<div class='card ufind' style='display:flex;gap:18px;flex-wrap:wrap'>"
           f"<form method='get' action='/univ'><b>한 대학 보기</b><div style='display:flex;gap:6px;margin-top:6px'><input name='u' list='ulist' value='{E(u or q.get('u', ''))}' placeholder='대학 이름' aria-label='대학 이름'>"
           f"<datalist id='ulist'>{names}</datalist><button class='btn' type='submit'>보기</button></div></form>"
           f"<form method='get' action='/univ'><b>갈래별로 견주기</b><div style='display:flex;gap:6px;margin-top:6px'><select name='sec' aria-label='갈래'>{opts}</select>"
           "<button class='btn' type='submit'>보기</button></div></form></div>")
    if u:
        return top + full_html(con, u)
    if q.get("u"):
        return top + f"<div class='notice'>'{E(q['u'])}'에 맞는 대학을 하나로 찾지 못했습니다. 이름을 조금 더 적어 주세요.</div>"
    rows = load(con, sec=sec) if sec else []
    if not rows:
        return top + f"<div class='notice'>{EMPTY}여기에서 전국 대학을 견줄 수 있습니다.</div>"
    areas = "".join(f"<option>{a}</option>" for a in AREAS)
    return (top + f"<div class='card udata' style='margin-top:12px'><h3 style='margin:0'>{E(sec)}</h3>"
            + (f"<p class='sub' style='margin:4px 0'>{NOTE[sec]}</p>" if sec in NOTE else "")
            + "<div class='ufind' style='display:flex;gap:8px;flex-wrap:wrap;margin:8px 0'>"
            f"<select id='uarea' aria-label='권역'><option value=''>모든 권역</option>{areas}</select><input type='search' id='uname' placeholder='대학 이름' aria-label='대학 이름으로 거르기'>"
            "<span class='sub' id='ucount' style='align-self:center'></span></div>" + _tables(rows) + FOOT + "</div>"
            "<script>(function(){const a=document.getElementById('uarea'),n=document.getElementById('uname'),rs=[...document.querySelectorAll('.gt tr[data-name]')];"
            "a.hidden=!rs.some(r=>r.dataset.area);function go(){let c=0;rs.forEach(r=>{const ok=(!a.value||r.dataset.area.split('|').includes(a.value))&&r.dataset.name.toLowerCase().includes(n.value.trim().toLowerCase());r.hidden=!ok;c+=ok;});"
            "document.getElementById('ucount').textContent=c+'줄';}a.addEventListener('input',go);n.addEventListener('input',go);go();})();</script>")

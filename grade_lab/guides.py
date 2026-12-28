"""대학 모집요강 PDF 보관함. 관리자가 PDF를 올리면 대학별로 모아 두고, 낱말로 찾아 그 쪽을 바로 연다. AI는 쓰지 않는다.

- 원본 PDF와 찾기용 글은 성적 자료 파일(school.db)이 아니라 그 옆 '모집요강' 폴더에 따로 둔다. 날마다 만드는 성적 백업이 커지지 않게.
- 대학·학년도·종류는 파일 이름과 앞쪽 글에서 짐작한다. 틀리면 관리자가 화면에서 고친다.
- 숫자나 조건을 해석하지 않는다. 찾은 글을 그대로 보이고 원문 쪽을 연다. 견주기 표는 '대입 자료' 양식(univdata)에서 온다.
"""
from __future__ import annotations

import hashlib
import html
import re
import sqlite3
import threading
from contextlib import closing
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

import univdata

E = lambda s: html.escape("" if s is None else str(s))  # noqa: E731
KINDS = ("수시 모집요강", "정시 모집요강", "시행계획", "모집요강", "기타")
QUICK = ("수능최저", "지역인재", "농어촌", "학교장추천", "교과 반영", "면접", "정시 반영비율")
MAX_PAGES, SHOW = 800, 60
_pdfium = threading.Lock()          # pdfium은 한 번에 한 곳에서만 쓸 수 있다
SCHEMA = """
CREATE TABLE IF NOT EXISTS guide (id INTEGER PRIMARY KEY, sha TEXT UNIQUE NOT NULL, univ TEXT NOT NULL, year INTEGER, kind TEXT NOT NULL,
  title TEXT NOT NULL, pages INTEGER NOT NULL, size INTEGER NOT NULL, blank INTEGER NOT NULL, at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS page (gid INTEGER NOT NULL, no INTEGER NOT NULL, text TEXT NOT NULL, flat TEXT NOT NULL, PRIMARY KEY (gid, no));
"""
# 줄여 부르는 이름과 정식 이름이 규칙대로 이어지지 않는 대학
FORMAL = {"한국외대": ("한국외국어대학교",), "POSTECH": ("포항공과대학교", "포스텍"), "KAIST": ("한국과학기술원", "카이스트"), "GIST": ("광주과학기술원", "지스트"),
          "DGIST": ("대구경북과학기술원", "디지스트"), "UNIST": ("울산과학기술원", "유니스트"), "KENTECH": ("한국에너지공과대학교", "켄텍"),
          "고려대 세종캠퍼스": ("고려대학교 세종", "고려대학교(세종"), "연세대 미래캠퍼스": ("연세대학교 미래", "연세대학교(미래"),
          "한양대 ERICA": ("한양대학교 ERICA", "한양대학교(ERICA", "한양대학교 에리카"), "건국대 글로컬캠퍼스": ("건국대학교 글로컬", "건국대학교(글로컬"),
          "동국대 WISE캠퍼스": ("동국대학교 WISE", "동국대학교(WISE")}


def _flat(s: str) -> str:
    return re.sub(r"\s+", "", s or "").lower()


# ---------- 저장 ----------

def folder(con) -> Path:
    path = next(r[2] for r in con.execute("PRAGMA database_list") if r[1] == "main")
    return Path(path).parent / "모집요강"


def _db(con, make=False):
    d = folder(con)
    if make:
        d.mkdir(parents=True, exist_ok=True)
    if not (d / "찾기.db").exists() and not make:
        return None
    db = sqlite3.connect(d / "찾기.db", timeout=20)
    db.row_factory = sqlite3.Row
    db.executescript(SCHEMA)
    return db


def _read(path, limit=None) -> tuple[int, list[str]]:
    """(전체 쪽수, 쪽마다의 글)"""
    import pypdfium2
    with _pdfium:
        pdf = pypdfium2.PdfDocument(str(path))
        try:
            n, out = len(pdf), []
            for i in range(min(n, limit or MAX_PAGES)):
                page = pdf[i]
                tp = page.get_textpage()
                out.append(tp.get_text_range().replace("\r\n", "\n").replace("\ufffe", ""))
                tp.close()
                page.close()
            return n, out
        finally:
            pdf.close()


GUIDE_WORD = re.compile(r"모집\s*요\s*강|시행\s*계획|전형\s*계획|(?:수\s*시|정\s*시|학\s*생)\s*모\s*집")
STUDENT_WORD = re.compile(r"학교생활세부사항기록부|학적사항|학년\s*이력|성적\s*통지표|주민등록번호\s*[:\d]")


def is_guide(path, fname: str) -> bool:
    """모집요강인지. 학생부·통지표를 잘못 담지 않도록, 이름이나 첫 세 쪽에 '모집요강' 같은 말이 있고 학생 서류의 말이 없을 때만."""
    try:
        head = "\n".join(_read(path, 3)[1])
    except Exception:            # 깨진 PDF는 원래 읽던 곳에서 까닭을 알려 준다
        return False
    if STUDENT_WORD.search(head):
        return False
    return bool(GUIDE_WORD.search(fname) or GUIDE_WORD.search(head))


@lru_cache(maxsize=1)
def _names():
    full, short = {}, {}
    for n, _, _ in univdata.univs():
        f = [*FORMAL.get(n, ())]
        if n not in FORMAL:
            f.append(re.sub(r"여대$", "여자대", n) + "학교" if not n.endswith("교대") else n[:-2] + "교육대학교")
        for x in f + ([n[2:] + "학교"] if n.startswith("국립") else []):
            full[_flat(x)] = n
        short[_flat(n)] = n
    rx = lambda d: re.compile("|".join(re.escape(k) for k in sorted(d, key=len, reverse=True)))  # noqa: E731
    return full, rx(full), {**full, **short}, rx({**full, **short})


def _univ(text: str) -> str:
    """앞쪽 글에서 가장 많이 나온 대학(정식 이름). 없으면 빈 글."""
    full, rx, _, _ = _names()
    hits = {}
    for m in rx.finditer(_flat(text)):
        hits[full[m[0]]] = hits.get(full[m[0]], 0) + 1
    if not hits:
        return ""
    best = max(hits, key=hits.get)
    branch = next((n for n in hits if n in FORMAL and " " in n and n.split()[0] == best), None)
    return branch or best


def guess(fname: str, head: str, whole: str = "") -> dict:
    stem = re.sub(r"\.pdf$", "", fname, flags=re.I)
    _, _, both, rx = _names()
    m = rx.search(_flat(stem))
    y = re.search(r"(20[2-4]\d)\s*학\s*년\s*도", stem) or re.search(r"(20[2-4]\d)\s*학\s*년\s*도", head) or re.search(r"(20[2-4]\d)", stem)
    years = [] if y else re.findall(r"(20[2-4]\d)\s*학\s*년\s*도", whole)     # 앞쪽에 없으면 전체에서 가장 많이 나온 것
    year = int(y[1]) if y else int(max(set(years), key=years.count)) if years else None
    kind = "모집요강"
    for t in (stem, head[:1500]):
        if re.search(r"시행\s*계획|전형\s*계획", t):
            kind = "시행계획"
        elif re.search(r"수시", t) and not re.search(r"정시", t):
            kind = "수시 모집요강"
        elif re.search(r"정시", t) and not re.search(r"수시", t):
            kind = "정시 모집요강"
        else:
            continue
        break
    return {"univ": both[m[0]] if m else _univ(head) or _univ(whole), "year": year, "kind": kind, "title": stem[:120]}


def add(con, path, fname: str) -> dict:
    data = Path(path).read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    n, texts = _read(path)
    g = guess(fname, "\n".join(texts[:3]), "\n".join(texts))
    blank = sum(1 for t in texts if len(_flat(t)) < 10)
    with closing(_db(con, make=True)) as db:
        old = db.execute("SELECT * FROM guide WHERE sha=?", (sha,)).fetchone()
        if old:
            return {**dict(old), "again": True}
        (folder(con) / f"{sha}.pdf").write_bytes(data)
        cur = db.execute("INSERT INTO guide (sha, univ, year, kind, title, pages, size, blank, at) VALUES (?,?,?,?,?,?,?,?,?)",
                         (sha, g["univ"], g["year"], g["kind"], g["title"], n, len(data), blank, datetime.now().isoformat(timespec="seconds")))
        db.executemany("INSERT INTO page VALUES (?,?,?,?)", [(cur.lastrowid, i, t, _flat(t)) for i, t in enumerate(texts, 1)])
        db.commit()
        return {**g, "id": cur.lastrowid, "pages": n, "read": len(texts), "blank": blank, "again": False}


def rows(con, univ=None) -> list[dict]:
    db = _db(con)
    if db is None:
        return []
    with closing(db):
        return [dict(r) for r in db.execute("SELECT * FROM guide" + (" WHERE univ=?" if univ else "") + " ORDER BY univ='' DESC, univ, year DESC, kind, id",
                                            (univ,) if univ else ())]


def pdf(con, gid: int) -> tuple[bytes, str] | None:
    r = next((g for g in rows(con) if g["id"] == gid), None)
    p = folder(con) / f"{r['sha']}.pdf" if r else None
    return (p.read_bytes(), r["title"] + ".pdf") if p and p.exists() else None


def edit(con, gid: int, univ: str, year: str, kind: str) -> str:
    if univ and not univdata.known(univ):
        raise ValueError(f"'{univ}'은(는) 대학 목록에 없습니다. 목록에서 골라 주세요")
    if kind not in KINDS:
        raise ValueError("종류를 목록에서 골라 주세요")
    if year and not re.fullmatch(r"20[2-4]\d", year):
        raise ValueError("학년도는 2028처럼 적어 주세요")
    with closing(_db(con, make=True)) as db:
        if not db.execute("UPDATE guide SET univ=?, year=?, kind=? WHERE id=?", (univ, int(year) if year else None, kind, gid)).rowcount:
            raise ValueError("이미 지운 모집요강입니다")
        db.commit()
    return f"{univ or '대학 미정'} {kind}(으)로 고쳤습니다."


def remove(con, gid: int) -> str:
    with closing(_db(con, make=True)) as db:
        r = db.execute("SELECT * FROM guide WHERE id=?", (gid,)).fetchone()
        if not r:
            raise ValueError("이미 지운 모집요강입니다")
        (folder(con) / f"{r['sha']}.pdf").unlink(missing_ok=True)
        db.execute("DELETE FROM page WHERE gid=?", (gid,))
        db.execute("DELETE FROM guide WHERE id=?", (gid,))
        db.commit()
    return f"'{r['title']}'을(를) 지웠습니다."


# ---------- 찾기 ----------

def search(con, q: str, univ=None) -> list[dict]:
    """낱말이 모두 들어 있는 쪽. 띄어쓰기는 보지 않는다."""
    words = [w for w in (_flat(w) for w in q.split()) if w][:5]
    db = _db(con)
    if db is None or not words:
        return []
    like = " AND ".join("p.flat LIKE ? ESCAPE '\\'" for _ in words)
    args = ["%" + re.sub(r"([\\%_])", r"\\\1", w) + "%" for w in words]
    with closing(db):
        return [dict(r) for r in db.execute(
            f"SELECT g.id, g.univ, g.year, g.kind, g.title, p.no, p.text FROM page p JOIN guide g ON g.id=p.gid WHERE {like}"
            + (" AND g.univ=?" if univ else "") + " ORDER BY g.univ, g.year DESC, g.id, p.no LIMIT ?", args + ([univ] if univ else []) + [SHOW + 1])]


def _snip(text: str, q: str) -> str:
    """찾은 낱말 둘레의 글. 낱말은 굵게."""
    one = re.sub(r"\s+", " ", text)
    ws = [r"\s*".join(map(re.escape, _flat(w))) for w in q.split() if _flat(w)][:5]
    rx = re.compile("|".join(ws), re.I)
    m = rx.search(one)
    a = max(0, (m.start() if m else 0) - 70)
    part, out, last = one[a:a + 260], "", 0
    for m in rx.finditer(part):
        out += E(part[last:m.start()]) + f"<mark>{E(m[0])}</mark>"
        last = m.end()
    return ("… " if a else "") + out + E(part[last:]) + " …"


# ---------- 화면 ----------

CSS = """
.gl{list-style:none;padding:0;margin:8px 0 0}.gl li{border-top:1px solid var(--line);padding:9px 2px;font-size:14px}.gl li:first-child{border-top:0}
.gl mark{background:var(--up-bg);color:inherit;font-weight:700;padding:0 2px;border-radius:3px}.gl .s{color:var(--ink-2);font-size:13.5px;margin-top:3px;overflow-wrap:anywhere}
.gq{display:flex;gap:6px;flex-wrap:wrap;margin-top:8px}.gq a{border:1px solid var(--line);border-radius:99px;padding:5px 11px;font-size:13px;text-decoration:none;color:var(--ink)}
.ged{display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-top:6px}.ged input,.ged select{width:auto;font-size:13px;padding:6px 8px}
"""


def _label(g) -> str:
    return f"{g['year']}학년도 {g['kind']}" if g["year"] else g["kind"]


def _file(g, page=None) -> str:
    return f"/guides/file?id={g['id']}" + (f"#page={page}" if page else "")


def univ_html(con, univ: str) -> str:
    """한 대학 화면에 붙는 모집요강 칸."""
    gs = rows(con, univ)
    if not gs:
        return ""
    lis = "".join(f"<li><b>{E(_label(g))}</b> · {g['pages']}쪽 <a href='{_file(g)}' target='_blank'>PDF 열기</a></li>" for g in gs)
    quick = "".join(f"<a href='/guides?u={quote(univ)}&q={quote(w)}'>{w}</a>" for w in QUICK)
    return (f"<div class='card adm' style='margin-top:12px'><h4>{E(univ)} · 모집요강</h4><ul class='gl'>{lis}</ul>"
            f"<p class='sub' style='margin:8px 0 0'>모집요강에서 바로 찾기</p><div class='gq'>{quick}</div></div>")


def view(con, q: dict, csrf=None, msg="") -> str:
    """모집요강 화면. csrf: 관리자면 고치고 지울 수 있다."""
    gs, word, u = rows(con), " ".join(q.get("q", "").split())[:60], q.get("u", "").strip()
    have = sorted({g["univ"] for g in gs if g["univ"]})
    u = u if u in have else ""
    out = "<h1>모집요강</h1><p class='sub'>올려 둔 대학 모집요강 PDF에서 낱말을 찾아 그 쪽을 바로 엽니다.</p>" + (f"<div class='notice'>{E(msg)}</div>" if msg else "")
    how = ("<a href='/upload'>자료 올리기</a>에 PDF를 끌어다 놓으면 됩니다. 여러 대학을 한꺼번에 올려도 됩니다." if csrf else "관리자가 '자료 올리기'에 PDF를 올리면 여기에 모입니다.")
    if not gs:
        return out + f"<div class='notice'>아직 올린 모집요강이 없습니다. {how}</div>"
    opts = "<option value=''>모든 대학</option>" + "".join(f"<option{' selected' if n == u else ''}>{E(n)}</option>" for n in have)
    at = f"&u={quote(u)}" if u else ""
    out += ("<div class='card'><form method='get' action='/guides' class='ufind' style='display:flex;gap:8px;flex-wrap:wrap'>"
            f"<select name='u' aria-label='대학'>{opts}</select><input type='search' name='q' value='{E(word)}' placeholder='예: 간호 수능최저' aria-label='찾을 낱말'>"
            "<button class='btn' type='submit'>찾기</button></form><div class='gq'>"
            + "".join(f"<a href='/guides?q={quote(w)}{at}'>{w}</a>" for w in QUICK) + "</div>")
    if word:
        hit = search(con, word, u or None)
        out += (f"<h3 style='margin:16px 0 0'>'{E(word)}' <span class='sub'>{f'{SHOW}쪽 넘게 있어 앞쪽만 보입니다. 대학을 고르거나 낱말을 더해 주세요' if len(hit) > SHOW else f'{len(hit)}쪽'}</span></h3>"
                + "<ul class='gl'>" + "".join(
                    f"<li><b>{E(h['univ'] or h['title'])}</b> <span class='sub'>{E(_label(h))}</span> <a href='{_file(h, h['no'])}' target='_blank'>{h['no']}쪽 열기</a>"
                    f"<div class='s'>{_snip(h['text'], word)}</div></li>" for h in hit[:SHOW]) + "</ul>"
                + ("" if hit else "<p class='sub'>찾는 글이 없습니다. 낱말을 짧게 바꾸어 보세요. 그림으로 된 쪽의 글은 찾지 못합니다.</p>"))
    out += "</div>"
    lis = ""
    for g in [g for g in gs if not u or g["univ"] == u or not g["univ"]]:
        ed = ""
        if csrf:
            tok = f"<input type='hidden' name='token' value='{E(csrf)}'><input type='hidden' name='id' value='{g['id']}'>"
            kinds = "".join(f"<option{' selected' if k == g['kind'] else ''}>{k}</option>" for k in KINDS)
            ed = (f"<details{'' if g['univ'] else ' open'}><summary class='sub' style='cursor:pointer'>고치기 · 지우기</summary><div class='ged'><form method='post' action='/guides/edit' class='ged' style='margin:0'>{tok}"
                  f"<input name='univ' list='gulist' value='{E(g['univ'])}' placeholder='대학' aria-label='대학'><input name='year' size='5' inputmode='numeric' value='{g['year'] or ''}' placeholder='학년도' aria-label='학년도'>"
                  f"<select name='kind' aria-label='종류'>{kinds}</select><button class='btn soft' type='submit'>저장</button></form>"
                  f"<form method='post' action='/guides/remove' class='confirm' data-msg='이 모집요강을 지울까요?'>{tok}<button class='linkbtn' type='submit'>지우기</button></form></div></details>")
        warn = (" <span class='slot off'>대학을 골라 주세요</span>" if not g["univ"] else "") + (
            f"<div class='sub'>{g['blank']}쪽은 그림이라 낱말로 찾을 수 없습니다. PDF로 열어 보세요.</div>" if g["blank"] > g["pages"] * 0.2 else "")
        lis += (f"<li><b>{E(g['univ'] or g['title'])}</b> {E(_label(g))} · {g['pages']}쪽 <a href='{_file(g)}' target='_blank'>PDF 열기</a>{warn}"
                f"<div class='sub'>{E(g['title'])} · {g['at'][:10]} 올림</div>{ed}</li>")
    dl = "<datalist id='gulist'>" + "".join(f"<option value='{E(n)}'>" for n, _, _ in univdata.univs()) + "</datalist>" if csrf else ""
    return out + (f"<div class='card' style='margin-top:12px'><b>올려 둔 모집요강</b> <span class='sub'>대학 {len(have)}곳 · 파일 {len(gs)}개</span>"
                  f"<ul class='gl'>{lis}</ul>" + (f"<p class='sub'>{how}</p>" if csrf else "") + f"</div>{dl}")

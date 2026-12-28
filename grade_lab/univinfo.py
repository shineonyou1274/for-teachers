"""대학별 알아 두기: 캠퍼스·분교, 복수전공·다전공, 교직 이수, 계약학과·기업 연계, 자율전공·무전공.

자료는 admissions/univ_info.json 한 곳에만 둔다. 확인한 것만 넣고, 비어 있으면 화면에 '아직 자료 없음'으로 보인다.
  {"updated": "2026-12-25", "rows": [{"univ": "○○대", "kind": "campus", "what": "제목", "text": "설명",
                                      "tag": "분교", "year": "2028", "src": "출처(문서 이름·쪽)", "pane": "○○대"}]}
  꼭 있어야 하는 칸: univ, kind(아래 KINDS의 앞 이름), what, text, src. 나머지는 없어도 된다.
  src: 주소가 여럿이면 ' ; '로 나눈다. univ가 '공통'이면 모든 대학에 두루 해당하는 설명이다.
  "none": {"○○대": ["contract"]} 은 찾아보았으나 확인된 것이 없는 갈래. 아예 자료가 없는 것과 구분해 보인다('없다'고 단정하지 않는다).
  pane: 어느 대학 탭에 보일지. 분교는 이름만으로 본교 탭에 잇지 않으므로(합격선이 다르다) 본교 탭에 함께 보이려면 적는다.
넣은 뒤 확인: python3 univinfo.py   (빠진 칸과 모르는 갈래를 알려 준다)
"""
from __future__ import annotations

import html
import json
import re
import sys
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote, unquote, urlsplit

import alumni
import univlook

FILE = Path(__file__).parent / "admissions" / "univ_info.json"
E = lambda s: html.escape("" if s is None else str(s))  # noqa: E731
KINDS = {"campus": "캠퍼스·분교", "double": "복수전공·다전공", "teacher": "교직 이수", "contract": "계약학과·기업 연계", "open": "자율전공·무전공"}
NEED = ("univ", "kind", "what", "text", "src")


def problems(rows) -> list[str]:
    """출처나 필요한 칸이 빠진 줄. 한 줄이라도 있으면 시험이 떨어진다(근거 없는 내용을 화면에 내지 않으려고)."""
    out = []
    for i, r in enumerate(rows, 1):
        miss = [k for k in NEED if not str(r.get(k) or "").strip()]
        if miss:
            out.append(f"{i}번째 줄({r.get('univ') or '대학 이름 없음'}): 빠진 칸 {', '.join(miss)}")
        elif r["kind"] not in KINDS:
            out.append(f"{i}번째 줄({r['univ']}): 모르는 갈래 {r['kind']}")
    return out


def load() -> dict:
    try:
        return _read(FILE, FILE.stat().st_mtime_ns)
    except FileNotFoundError:
        return {"updated": None, "rows": [], "none": {}}


@lru_cache(maxsize=2)
def _read(path, _mtime) -> dict:
    """대학 탭마다 부르므로 파일이 바뀔 때만 다시 읽는다."""
    d = json.loads(path.read_text(encoding="utf-8"))
    d["rows"] = [r for r in d["rows"] if not problems([r])]
    d.setdefault("none", {})
    return d


def pane(r) -> str | None:
    return r.get("pane") or alumni.pane_of(r["univ"])


def _tag(r):
    return f" <span class='tag soft'>{E(r['tag'])}</span>" if r.get("tag") else ""


def _link(u: str) -> str:
    """출처 주소를 짧은 이름의 링크로. 파일 이름에 한글이 있으면 그 이름을, 아니면 누리집 주소를 보인다."""
    if not re.match(r"https?://", u):
        return E(u)
    p = urlsplit(u)
    last = unquote(p.path.rstrip("/").rsplit("/", 1)[-1])
    name = re.sub(r"\.pdf$", "", last, flags=re.I).replace("_", " ") if re.search("[가-힣]", last) else p.netloc.removeprefix("www.")
    return f"<a href='{E(quote(u, safe=':/?&=%;+,!~@#$()*-._'))}' target='_blank' rel='noopener noreferrer'>{E(name)}</a>"


def _src(r):
    y = str(r.get("year") or "")
    return "출처: " + ", ".join(_link(u.strip()) for u in r["src"].split(" ; ")) + (f" · {E(y)} 기준" if y else "")


def pane_html(u: str) -> str:
    """대학 탭 안의 '알아 두기'. 갈래마다 접어 두고, 확인된 것이 없는 갈래와 자료가 아직 없는 갈래를 나누어 밝힌다."""
    return _card([r for r in load()["rows"] if pane(r) == u], u)


def _card(rows, u) -> str:
    d = load()
    if not rows:
        return ""
    body, none, wait = "", [], []
    for k, t in KINDS.items():
        xs = [r for r in rows if r["kind"] == k]
        if not xs:
            (none if k in d["none"].get(u, ()) else wait).append(t)
            continue
        lis = "".join(f"<li style='margin-top:6px'><b>{E(r['univ']) + ' · ' if r['univ'] != u else ''}{E(r['what'])}</b>{_tag(r)}<br>{E(r['text'])}"
                      f"<div class='src'>{_src(r)}</div></li>" for r in xs)
        body += (f"<details style='margin-top:8px'><summary style='cursor:pointer;font-size:14px'><b>{t}</b> <span class='sub'>{len(xs)}건</span></summary>"
                 f"<ul style='margin:4px 0 0;padding-left:18px;font-size:13.5px'>{lis}</ul></details>")
    tail = [f"찾아보았으나 확인된 것 없음: {' · '.join(none)}"] * bool(none) + [f"아직 자료 없음: {' · '.join(wait)}"] * bool(wait)
    return ("<div class='card adm' style='margin-top:12px'><h4>대학 알아 두기</h4>"
            "<p class='sub' style='margin:2px 0 0'>갈래를 누르면 펼쳐집니다. 해마다 바뀌므로 지원 전에 모집요강과 학칙을 다시 확인해 주세요.</p>" + univlook.campus_html(u) + univlook.double_html(u) + body
            + "".join(f"<p class='sub' style='margin:6px 0 0'>{x}</p>" for x in tail) + "</div>")


def name_html(name: str, base) -> str:
    """자세한 탭이 없는 대학의 '알아 두기'(분교·탭이 없는 대학). base: 캠퍼스 이름을 학교 이름으로 바꾸는 함수."""
    return _card([r for r in load()["rows"] if base(r["univ"]) == name], name)


def _li(r, u=None) -> str:
    """글 한 줄과 출처. u와 다른 이름(분교 등)이면 앞에 적는다."""
    return (f"<li data-kind='{r['kind']}'><b>{E(r['univ']) + ' · ' if r['univ'] != u else ''}{E(r['what'])}</b>{_tag(r)}<br>{E(r['text'])}"
            f"<div class='src'>{_src(r)}</div></li>")


def _more(rs, u, label="자세한 설명과 출처") -> str:
    return f"<details><summary>{label} {len(rs)}건</summary><ul class='src-l'>{''.join(_li(r, u) for r in rs)}</ul></details>" if rs else ""


def _campus(rows, by, picks) -> str:
    look, used, out = univlook.load(), set(), univlook.legend()
    for t, title in (("branch", "분교가 따로 있는 대학"), ("one", "한 대학에 캠퍼스가 여럿인 대학")):
        us = sorted((u for u, c in look["campus"].items() if c["type"] == t and u in by), key=lambda u: u not in picks)
        used |= set(us)
        cards = "".join(f"<div class='ucard{' pick' if u in picks else ''}' data-name='{E(u)}'><div class='hd'><b>{E(u)}</b><span class='sub'>{E(look['campus'][u]['note'])}</span></div>"
                        + univlook.cmap(look["campus"][u]) + univlook.moves(look["campus"][u]) + _more(by[u], u) + "</div>" for u in us)
        out += f"<div class='grp'><h5>{title} <span class='sub'>{len(us)}곳</span></h5><div class='ugrid'>{cards}</div></div>" if us else ""
    one = [u for u in look["single"] if u in by]
    if one:
        chips = "".join(f"<span data-name='{E(u)}'{' class=pick' if u in picks else ''}>{E(u)}</span>" for u in one)
        out += (f"<div class='grp'><h5>캠퍼스가 하나인 대학 <span class='sub'>{len(one)}곳</span></h5><div class='one'>{chips}</div>"
                + _more([r for u in one for r in by[u]], None) + "</div>")
    return out + _cards({u: rs for u, rs in by.items() if u not in used and u not in one}, picks)


def _double(rows, by, picks) -> str:
    look, trs, rest = univlook.load()["double"], "", {}
    names = {}
    for r in rows:
        names.setdefault(r["univ"], []).append(r)
    for u, rs in names.items():
        if u not in look:
            rest[u] = rs
            continue
        on = pane(rs[0]) in picks or u in picks
        trs += (f"<tr data-name='{E(u)}'{' class=pick' if on else ''}><td><b>{E(u)}</b>{_more(rs, u, '설명')}</td>{univlook.double_cells(look[u])}</tr>")
    table = ("<p class='sub' style='margin:0 0 8px'>파란 칸 하나가 한 학기이고, 막대는 입학정원 가운데 전과로 받을 수 있는 가장 큰 비율입니다. '둘째 전공이나 심화전공'은 둘 가운데 하나를 꼭 이수한다는 뜻입니다. 학과마다 조건이 다르니 가고 싶은 학과는 따로 확인해 주세요.</p>"
             "<table class='dbl'><tr><th>대학</th>" + "".join(f"<th>{h}</th>" for h in univlook.HEAD) + f"</tr>{trs}</table>") if trs else ""
    return table + _cards(rest, picks)


def _pill(r) -> str:
    t = r.get("tag")
    c = {"유형1": " rose", "유형2": " soft", "감축": "", "폐지·중단": ""}.get(t, " soft")
    return f"<span class='tag{c}'>{E(t)}</span> " if t else ""


def _cards(by, picks) -> str:
    """그림이 따로 없는 갈래: 대학마다 카드 하나. 제목만 먼저 보이고 누르면 설명과 출처가 나온다."""
    if not by:
        return ""
    return "<div class='ugrid'>" + "".join(
        f"<div class='ucard{' pick' if u in picks else ''}' data-name='{E(u)}'><div class='hd'><b>{E(u)}</b></div>" + "".join(
            f"<details class='uitem' data-kind='{r['kind']}'><summary>{_pill(r)}<b>{E(r['univ']) + ' · ' if r['univ'] != u else ''}{E(r['what'])}</b></summary>"
            f"<p>{E(r['text'])}</p><div class='src'>{_src(r)}</div></details>" for r in rs) + "</div>" for u, rs in by.items()) + "</div>"


INTRO = {"open": "유형1은 거의 모든 학과에서, 유형2는 계열이나 단과대학 안에서 전공을 고릅니다.",
         "teacher": "주황색 표시는 교직 이수 인원이 줄거나 없어지는 곳입니다.",
         "contract": "파란 표시는 연계한 기업이나 기관입니다. 입학이 곧 입사는 아니니 조건을 눌러 확인해 주세요."}


def table_html(picks=()) -> str:
    """대학 비교 카드의 '대학 정보' 보기: 한 갈래씩 골라 대학끼리 견준다. 관심 대학이 맨 위로 온다."""
    d = load()
    rows = sorted((r for r in d["rows"] if r["univ"] != "공통"), key=lambda r: pane(r) not in picks)
    first = next((k for k in KINDS if any(r["kind"] == k for r in rows)), "campus")
    secs = ""
    for k in KINDS:
        rs, by = [r for r in rows if r["kind"] == k], {}
        for r in rs:
            by.setdefault(pane(r) or r["univ"], []).append(r)
        draw = {"campus": _campus, "double": _double}.get(k)
        intro = f"<p class='sub' style='margin:0 0 8px'>{INTRO[k]}</p>" if k in INTRO else ""
        body = (draw(rs, by, picks) if draw else intro + _cards(by, picks)) if rs else "<p class='sub'>아직 자료가 없습니다.</p>"
        common = [r for r in d["rows"] if r["univ"] == "공통" and r["kind"] == k]
        more = f"<div style='margin-top:14px;font-size:13px'>{_more(common, '공통', '여러 대학에 두루 해당하는 설명')}</div>"
        secs += f"<section class='uk' data-k='{k}'{'' if k == first else ' hidden'}>{body}{more if common else ''}</section>"
    btns = "".join(f"<button type='button' data-k='{k}' aria-pressed='{str(k == first).lower()}'>{t}</button>" for k, t in KINDS.items())
    return ("<p class='sub' style='margin:2px 0 8px'>해마다 바뀔 수 있으니 지원 전에 모집요강과 학칙을 다시 확인해 주세요."
            + (f" 마지막으로 고친 날 {E(d['updated'])}." if d.get("updated") else "") + "</p>"
            f"<div class='kbar' role='group' aria-label='갈래'>{btns}<input type='search' aria-label='대학 이름' placeholder='대학 이름'><span class='sub' id='icount' role='status'></span></div>{secs}"
            "<script>(function(){const bar=document.querySelector('.kbar'),bs=[...bar.querySelectorAll('button')],n=bar.querySelector('input'),ss=[...document.querySelectorAll('section.uk[data-k]')];"
            "function go(){const q=n.value.trim();let c=0;ss.forEach(s=>{if(s.hidden)return;s.querySelectorAll('[data-name]').forEach(e=>{const ok=e.dataset.name.includes(q);e.hidden=!ok;c+=ok;});"
            "s.querySelectorAll('.grp').forEach(g=>g.hidden=!g.querySelector('[data-name]:not([hidden])'));});document.getElementById('icount').textContent=q?(c?c+'곳':'찾는 대학이 없습니다'):'';}"
            "bs.forEach(b=>b.addEventListener('click',()=>{bs.forEach(x=>x.setAttribute('aria-pressed',x===b));ss.forEach(s=>s.hidden=s.dataset.k!==b.dataset.k);go();}));"
            "n.addEventListener('input',go);n.addEventListener('keydown',e=>{if(e.key==='Enter')e.preventDefault();});})();</script>")


if __name__ == "__main__":
    got = json.loads(FILE.read_text(encoding="utf-8"))["rows"]
    bad = problems(got)
    print("\n".join(bad) if bad else f"{len(got)}줄 모두 괜찮습니다.")
    sys.exit(bool(bad))

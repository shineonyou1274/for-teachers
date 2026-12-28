"""대학 정보의 그림: 캠퍼스 관계도와 다전공·전과 견주기.

그림에 쓰는 짧은 값은 admissions/univ_look.json에 있다. univ_info.json의 글에서 뽑은 것이라 글을 고치면 함께 고친다.
값이 없는 칸은 '확인 안 됨'으로 보이고 '없다'고 적지 않는다.
"""
from __future__ import annotations

import html
import json
from functools import lru_cache
from pathlib import Path

FILE = Path(__file__).parent / "admissions" / "univ_look.json"
E = lambda s: html.escape("" if s is None else str(s))  # noqa: E731
STATE = {"ok": ("○", "가능"), "cond": ("△", "조건 있음"), "no": ("✕", "안 됨"), "unk": ("?", "확인 안 됨")}
GRAD = {"must": ("꼭 이수", "a"), "pick": ("둘째 전공이나 심화전공", "b"), "free": ("의무 아님", "c"), "unk": ("확인 안 됨", "d")}

CSS = """
.kbar{display:flex;gap:6px;flex-wrap:wrap;margin:0 0 10px;align-items:center}
.kbar button{font:inherit;font-size:13px;font-weight:600;padding:5px 12px;border-radius:10px;border:1px solid var(--line);background:var(--surface);color:var(--ink-2);cursor:pointer}
.kbar button[aria-pressed=true]{background:var(--navy-soft);color:var(--ink);border-color:var(--navy)}
.kbar input{width:auto;max-width:170px;margin:0;font:inherit;font-size:14px;padding:6px 12px;border:1px solid var(--line);border-radius:10px;background:var(--surface);color:var(--ink)}
.uk{word-break:keep-all;overflow-wrap:anywhere}.uk h5{font-size:14.5px;margin:20px 0 8px}.uk h5 .sub{font-weight:400}
.uk details>summary{cursor:pointer}.uk .grp>details{margin-top:10px;font-size:13px}.uk ul.src-l{margin:6px 0 0;padding-left:18px;font-size:13px}.uk ul.src-l li{margin-top:8px}.uk .src{font-size:11px;color:var(--muted)}
.ugrid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,300px),1fr));gap:12px;align-items:start}
.ucard{border:1px solid var(--line);border-radius:14px;padding:12px 14px;background:var(--surface);min-width:0}.ucard.pick{border-color:var(--rose);box-shadow:inset 3px 0 0 var(--rose)}
.ucard>.hd{display:flex;justify-content:space-between;align-items:baseline;gap:8px;margin-bottom:8px}.ucard>.hd b{font-size:15.5px}.ucard>.hd .sub{font-size:12px}
.ucard>details{margin-top:8px;font-size:12.5px;color:var(--ink-2)}
.camap{display:flex;align-items:stretch;flex-wrap:wrap;gap:6px}
.camap .box{flex:1 1 0;min-width:0;display:flex;flex-wrap:wrap;gap:6px;border:2px solid var(--navy);border-radius:12px;padding:6px;background:var(--navy-soft)}
.camap .box.br{border:2px dashed var(--rose);background:var(--rose-soft)}
.camap .at{flex:1 1 58px;min-width:0;display:flex;flex-direction:column;justify-content:center;text-align:center;font-size:13px;font-weight:700;line-height:1.3;padding:5px 4px;border-radius:8px;background:var(--surface);color:var(--ink)}
.camap .at small{display:block;font-weight:400;font-size:11px;color:var(--ink-2)}
.camap .cut{align-self:center;font-size:11px;color:var(--ink-2);text-align:center;line-height:1.25}
.cleg{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,230px),1fr));gap:12px;margin:0 0 4px}.cleg>div{background:var(--sunk);border-radius:14px;padding:12px 14px;font-size:13px}.cleg p{margin:8px 0 0}.cleg b.t{display:block;font-size:14.5px;margin-bottom:8px}
.mv{display:grid;grid-template-columns:auto auto minmax(0,1fr);gap:4px 8px;margin-top:10px;font-size:12.5px;align-items:baseline}.mv>b{font-weight:600;color:var(--ink-2)}
span.st{justify-self:start;white-space:nowrap;font-weight:700;font-size:12px;border-radius:99px;padding:1px 8px;background:var(--sunk);color:var(--ink-2)}span.st.ok{background:var(--good-soft);color:var(--ink)}span.st.cond{background:var(--navy-soft);color:var(--ink)}span.st.no{background:var(--warn-soft);color:var(--warn-ink)}
.one{display:flex;flex-wrap:wrap;gap:6px}.one span{border:1px solid var(--line);border-radius:99px;padding:3px 11px;font-size:13px}.one span.pick{border-color:var(--rose);background:var(--rose-soft)}
.dbl{width:100%;font-size:13px;table-layout:fixed}.dbl td,.dbl th{white-space:normal;vertical-align:top;text-align:left;padding:9px 8px}.dbl tr.pick>td{background:var(--rose-soft)}.dbl small{display:block;color:var(--ink-2);font-size:11.5px;line-height:1.4;margin-top:3px}
.dbl details summary{font-size:11.5px;color:var(--ink-2);font-weight:400}.dbl td:first-child{min-width:96px}
.gr{display:inline-block;font-weight:700;font-size:12px;border-radius:8px;padding:2px 8px;border:1px solid transparent}.gr.a{background:var(--rose);color:var(--surface)}.gr.b{background:var(--rose-soft);color:var(--rose-ink);border-color:var(--rose)}.gr.c{background:var(--sunk);color:var(--ink)}.gr.d{border:1px dashed var(--line);color:var(--ink-2)}
.tm{display:inline-flex;gap:4px;vertical-align:middle}.tm i{width:20px;height:10px;border-radius:3px;background:var(--sunk);border:1px solid var(--line)}.tm i.on{background:var(--navy);border-color:var(--navy)}
.cp{position:relative;height:10px;border-radius:5px;background:var(--sunk);max-width:150px;margin:5px 0 0;overflow:hidden}.cp i{position:absolute;inset:0 auto 0 0;background:var(--navy);border-radius:5px}
.uitem{border-top:1px solid var(--line);padding:7px 0 0;margin-top:7px;font-size:13px}.uitem>summary b{font-weight:600}.uitem p{margin:5px 0}.uk .pill.t1{background:var(--rose-soft);color:var(--rose-ink)}.uk .pill.t2{background:var(--navy-soft);color:var(--ink)}
@media (max-width:640px){.dbl,.dbl tbody,.dbl tr,.dbl td{display:block}.dbl tr:first-child{display:none}.dbl tr{border:1px solid var(--line);border-radius:12px;margin-bottom:10px;padding:4px 6px}.dbl td{border:0;padding:5px 6px}.dbl td[data-h]::before{content:attr(data-h);display:block;font-size:11px;color:var(--ink-2)}.dbl tr[hidden]{display:none}}
"""


def load() -> dict:
    try:
        return _read(FILE, FILE.stat().st_mtime_ns)
    except FileNotFoundError:
        return {"campus": {}, "single": [], "double": {}}


@lru_cache(maxsize=2)
def _read(path, _mtime) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def state(k: str) -> str:
    m, t = STATE[k]
    return f"<span class='st {k}'>{m} {t}</span>"


def _at(a):
    return f"<span class='at'>{E(a[0])}" + (f"<small>{E(a[1])}</small>" if a[1] else "") + "</span>"


def cmap(c) -> str:
    """캠퍼스 관계도. 실선 상자 하나가 대학 하나이고, 점선 상자는 따로 뽑는 분교다."""
    main = [a for a in c["at"] if a[2] != "분교"]
    out = f"<div class='box'>{''.join(map(_at, main))}</div>"
    for a in c["at"]:
        if a[2] == "분교":
            out += f"<span class='cut'>따로<br>모집</span><div class='box br'>{_at([a[0], '분교 · ' + a[1] if a[1] else '분교'])}</div>"
    return f"<div class='camap'>{out}</div>"


def moves(c) -> str:
    if c["double"] == c["move"] == ["unk", ""]:
        return "<p class='sub' style='margin:10px 0 0'>캠퍼스 사이의 복수전공과 이동은 확인되지 않았습니다.</p>"
    return "<div class='mv'>" + "".join(f"<b>{t}</b>{state(s)}<span>{E(n)}</span>" for t, (s, n) in
                                        (("다른 캠퍼스 복수전공", c["double"]), ("다른 캠퍼스로 옮기기", c["move"]))) + "</div>"


def legend() -> str:
    a = {"at": [["본교", "", "본교"], ["분교", "", "분교"]]}
    b = {"at": [["캠퍼스 1", "", ""], ["캠퍼스 2", "", ""]]}
    one = {"at": [["캠퍼스", "", ""]]}
    a["at"][1] = ["다른 지역", "", "분교"]
    return ("<div class='cleg'>"
            f"<div><b class='t'>본교와 분교</b>{cmap(a)}<p>모집요강과 합격선이 <b>따로</b>입니다. 분교 합격선을 본교 것으로 보면 안 됩니다.</p></div>"
            f"<div><b class='t'>한 대학, 여러 캠퍼스</b>{cmap(b)}<p>통합 캠퍼스와 제2캠퍼스가 여기에 듭니다. <b>모집요강은 하나</b>이고 캠퍼스마다 뽑는 학과가 다릅니다.</p></div>"
            f"<div><b class='t'>캠퍼스가 하나</b>{cmap(one)}<p>캠퍼스를 옮기는 문제가 없습니다.</p></div></div>")


def campus_html(u: str) -> str:
    """대학 탭의 '알아 두기' 맨 위에 두는 관계도."""
    c = load()["campus"].get(u)
    if not c:
        return ""
    kind = "본교와 분교" if c["type"] == "branch" else "한 대학, 여러 캠퍼스" + (f" · {E(c['note'])}" if c["note"] else "")
    return f"<div class='uk' style='margin-top:10px;max-width:460px'><b style='font-size:14px'>{kind}</b><div style='margin-top:6px'>{cmap(c)}</div>{moves(c)}</div>"


def grad(d) -> str:
    t, c = GRAD[d["grad"]]
    return f"<span class='gr {c}'>{t}</span>" + (f"<small>{E(d['gnote'])}</small>" if d["gnote"] else "")


def terms(d) -> str:
    if not d["terms"]:
        return state("unk")
    return ("<span class='tm' aria-hidden='true'>" + "".join(f"<i{' class=on' if i < d['terms'] else ''}></i>" for i in range(3))
            + f"</span><small>{E(d['when'])}</small>")


def transfer(d) -> str:
    if d["cap"]:
        top = f"<b>입학정원의 {d['cap']}% 이내</b><div class='cp' aria-hidden='true'><i style='width:{d['cap']}%'></i></div>"
    else:
        top = state(d["move"])
    return top + (f"<small>{E(d['mnote'])}</small>" if d["mnote"] else "")


HEAD = ("졸업 조건: 둘째 전공", "복수전공 신청 전에 다닐 학기", "전과로 받는 인원")


def double_cells(d) -> str:
    return "".join(f"<td data-h='{h}'>{f(d)}</td>" for h, f in zip(HEAD, (grad, terms, transfer)))


def double_html(u: str) -> str:
    d = load()["double"].get(u)
    if not d:
        return ""
    return ("<div class='uk' style='margin-top:12px'><b style='font-size:14px'>다전공과 전과</b><table class='dbl'><tr>" + "".join(f"<th>{h}</th>" for h in HEAD)
            + f"</tr><tr>{double_cells(d)}</tr></table></div>")

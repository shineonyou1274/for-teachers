"""학생 카드의 '상담' 화면: 왼쪽에 상담 전에 볼 것, 오른쪽에 상담 기록 칸. 한 화면에서 보면서 적는다."""
from __future__ import annotations

import html

E = lambda s: html.escape(str(s if s is not None else ""), quote=True)  # noqa: E731
TONE = {"down": "살펴볼 것", "up": "잘한 점", "info": "참고"}


def _put(text, on):
    return f"<button type='button' class='ins' data-to='ct' data-text='{E(text)}' title='상담 내용 칸에 넣기'>넣기</button> " if on else ""


def _sec(title, body, note="", link=None):
    more = f"<a href='#{link[0]}'>{link[1]}</a>" if link else ""
    return f"<section class='tks'><div class='tkh'><h4>{title}</h4>{more}</div>{f'<p class=sub>{note}</p>' if note else ''}{body}</section>"


def _fold(items, show, cls):
    more = (f"<details><summary class='sub'>더 보기 ({len(items) - show}개)</summary><ul class='{cls}'>{''.join(items[show:])}</ul></details>" if len(items) > show else "")
    return f"<ul class='{cls}'>{''.join(items[:show])}</ul>{more}"


def prep_html(facts, questions, notes=None, saeng=None, put=False, show_facts=True) -> str:
    """notes: 학생 조사에서 볼 점(조사를 볼 수 없는 선생님이면 None, 아직 없으면 빈 목록). saeng: 학생부에서 만든 질문(같은 규칙)."""
    qs = "".join(f"<li class='info'>{_put(q['text'] + ''.join(chr(10) + '  - ' + x for x in q.get('lines') or []), put)}{E(q['text'])}"
                 + "".join(f"<br>· {E(x)}" for x in q.get("lines") or []) + "</li>" for q in questions) \
        or "<li class='info'>특별히 확인할 점이 없습니다. 학생이 스스로 느끼는 어려움을 먼저 물어보세요.</li>"
    out = _sec("상담 때 확인할 것", f"<ul class='facts evid'>{qs}</ul>", "자료만으로는 실수인지 개념 부족인지 알 수 없어, 학생과 함께 확인할 방법을 적었습니다.")
    if show_facts:
        fs = [f"<li class='{f['tone']}'>{_put(f['text'], put)}<b>{TONE[f['tone']]}</b>{E(f['text'])}</li>" for f in facts]
        out += _sec("눈에 띄는 점", _fold(fs, 5, "facts evid") if fs else "<p class='sub'>최근 시험에서 특별히 눈에 띄는 점이 없습니다.</p>", link=("diag", "과목별 진단"))
    if notes is not None:
        ns = [f"<li class='info'>{_put(n, put)}{E(n)}</li>" for n in notes]
        out += _sec("학생 조사에서", _fold(ns, 4, "facts evid") if ns else "<p class='sub'>아직 학생 조사가 없습니다.</p>", link=("survey", "학생 조사"))
    if saeng is not None:
        xs = "".join(f"<li class='info'>{_put(q['q'], put)}{E(q['q'])}<br><span class='na'>근거 · {E(q['text'])}</span></li>" for q in saeng[:3])
        out += _sec("학생부에서 물어볼 것", f"<ul class='facts evid'>{xs}</ul>" if xs else "<p class='sub'>아직 학생부 글이 없습니다.</p>", link=("saeng", "학생부"))
    return out


CSS = """
.tabbar{display:block;overflow:visible;margin:32px 0 16px}
.tgrp{display:grid;grid-auto-flow:column;grid-auto-columns:1fr;gap:6px}
.tgrp button{padding:9px 9px 8px}.tgrp button span{display:block;margin-top:1px;font-size:12px;font-weight:400;opacity:.72;overflow:hidden;text-overflow:ellipsis}
.tgrp button[aria-current=true]{background:var(--ink);color:var(--bg);border-color:var(--ink);box-shadow:none;transform:none}
.tsub{display:flex;gap:4px;margin-top:6px;padding:4px;border-radius:12px;background:var(--sunk);overflow-x:auto;scrollbar-width:none}.tsub::-webkit-scrollbar{display:none}
.tabbar .tsub button{flex:0 0 auto;border:0;background:transparent;box-shadow:none;color:var(--ink-2);padding:7px 14px;font-size:14px;border-radius:9px}
.tabbar .tsub button:hover{background:var(--surface);color:var(--ink);transform:none}
.tabbar .tsub button[aria-selected=true]{background:var(--surface);color:var(--ink);box-shadow:0 1px 3px rgba(20,25,50,.15)}
.tabpane{scroll-margin-top:130px}
.tkw{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);gap:14px;align-items:start}
.tkw>.card{margin:0}.tkf{position:sticky;top:124px;max-height:calc(100vh - 136px);overflow-y:auto;box-sizing:border-box}
.tkf .formgrid{grid-template-columns:1fr 1fr}
.tks+.tks{margin-top:18px;padding-top:16px;border-top:1px solid var(--line)}.tkh{display:flex;justify-content:space-between;align-items:baseline;gap:10px}
.tkh h4{margin:0;font-size:15.5px}.tkh a{font-size:13px;white-space:nowrap}.tks .sub{margin:3px 0 0}.tks summary{cursor:pointer;margin-top:6px}
.btn.tkgo{display:none}
@media (max-width:900px){.tkw{grid-template-columns:minmax(0,1fr)}.tkf{position:static;max-height:none}.btn.tkgo{display:inline-block;margin:0 0 10px}}
@media (max-width:640px){.tabbar{margin-top:20px}.tgrp button{padding:8px 4px}.tgrp button span{display:none}.tabbar .tsub button{padding:6px 10px;font-size:13.5px}#cform{scroll-margin-top:110px}}
"""

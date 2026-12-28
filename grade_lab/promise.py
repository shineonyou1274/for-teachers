"""약속 확인: 상담 기록의 '약속한 것'을 다음에 만났을 때 지킴·일부·못 지킴으로 남긴다.

- 상담 기록 하나에 약속 칸이 하나이므로 표시도 하나다. 약속 글을 고치면 표시는 지워진다(다른 약속이 되므로).
- 상담한 날이 지나야 '확인할 약속'이 된다. 표시는 언제든 바꾸거나 되돌릴 수 있다.
- 볼 수 있는 사람은 상담 기록과 같다(지금 담임·학년부장·관리자).
"""
from __future__ import annotations

import html
from datetime import date

import records

E = lambda s: html.escape("" if s is None else str(s))  # noqa: E731
TAG = {"지킴": "good", "일부": "warn", "못 지킴": "late"}
SHOW = 3


def is_open(c, today: date | None = None) -> bool:
    return bool(c["agreed"]) and not c["kept"] and c["day"] < (today or date.today()).isoformat()


def tag(c) -> str:
    if not c["agreed"]:
        return ""
    if c["kept"]:
        return f"<span class='tag {TAG[c['kept']]}'>{c['kept']}</span>"
    return "<span class='tag todo'>확인 전</span>" if is_open(c) else "<span class='tag line'>다음에 확인</span>"


def item(c, uid, token, who="") -> str:
    """약속 한 줄. token이 없으면(쓸 수 없는 선생님) 단추 없이 보인다."""
    btns = ""
    if token:
        btns = (f"<form method='post' action='/counsel/kept' class='prmf'><input type='hidden' name='token' value='{E(token)}'><input type='hidden' name='uid' value='{E(uid)}'>"
                f"<input type='hidden' name='id' value='{c['id']}'>"
                + "".join(f"<button class='btn sm{' on ' + TAG[k] if c['kept'] == k else ''}' name='kept' value='{k}' aria-pressed='{'true' if c['kept'] == k else 'false'}'>{k}</button>" for k in records.KEPT)
                + ("<button class='linkbtn' name='kept' value=''>되돌리기</button>" if c["kept"] else "") + "</form>")
    seen = f" · {E(c['kept_day'])} 확인" if c["kept"] and c["kept_day"] else ""
    return (f"<li class='prm'><div class='prmt'><small>{who}{E(c['day'])}에 한 약속{seen}</small><span>{E(c['agreed'])}</span></div>{btns or tag(c)}</li>")


def counts(cs) -> str:
    n = {k: sum(1 for c in cs if c["agreed"] and c["kept"] == k) for k in records.KEPT}
    return " · ".join(f"{k} {v}" for k, v in n.items() if v)


def section(cs, uid, token) -> str:
    """학생 카드 '상담' 화면 맨 위. 약속을 적은 적이 없으면 내지 않는다."""
    if not any(c["agreed"] for c in cs):
        return ""
    xs, done = [item(c, uid, token) for c in cs if is_open(c)], [item(c, uid, token) for c in cs if c["agreed"] and c["kept"]]
    more = f"<details><summary class='sub'>더 보기 ({len(xs) - SHOW}개)</summary><ul class='prms'>{''.join(xs[SHOW:])}</ul></details>" if len(xs) > SHOW else ""
    old = f"<details><summary class='sub'>확인한 약속 {len(done)}개 · {counts(cs)}</summary><ul class='prms'>{''.join(done)}</ul></details>" if done else ""
    body = f"<ul class='prms'>{''.join(xs[:SHOW])}</ul>{more}" if xs else "<p class='sub'>지금 확인할 약속이 없습니다.</p>"
    return f"<section class='tks'><div class='tkh'><h4>확인할 약속 <span class='na'>· {len(xs)}개</span></h4></div>{body}{old}</section>"


# 적던 상담 기록이 사라지지 않게, 화면을 새로 열지 않고 그 줄만 바꾼다
JS = """<script>document.addEventListener('submit',e=>{const f=e.target;if(!f.classList||!f.classList.contains('prmf'))return;e.preventDefault();e.stopImmediatePropagation();
const li=f.closest('.prm'),d=new URLSearchParams(new FormData(f));d.set('kept',e.submitter?e.submitter.value:'');d.set('quick','1');f.querySelectorAll('button').forEach(b=>b.disabled=true);
fetch(f.getAttribute('action'),{method:'POST',body:d}).then(r=>r.ok?r.text():'').then(t=>{if(!t.startsWith("<li class='prm'"))throw 0;
const box=document.createElement('ul');box.innerHTML=t;const n=box.firstElementChild,a=li.querySelector('.prmt a');if(a)n.querySelector('small').prepend(a,' · ');li.replaceWith(n)})
.catch(()=>{f.querySelectorAll('button').forEach(b=>b.disabled=false);let m=li.querySelector('.prme');if(!m){m=document.createElement('span');m.className='prme';m.setAttribute('role','alert');li.append(m)}
m.textContent='저장하지 못했습니다. 다른 창에서 로그인이 되어 있는지 확인하고 다시 눌러 주세요.'})},true);</script>"""

CSS = """
.prms{list-style:none;margin:8px 0 0;padding:0;display:grid;gap:8px}
.prm{display:flex;gap:10px;justify-content:space-between;align-items:center;flex-wrap:wrap;border:1px solid var(--line);border-radius:12px;padding:10px 12px;background:var(--surface)}
.prmt{flex:1 1 200px;min-width:0}.prmt small{display:block;color:var(--muted);font-size:12.5px}.prmt span{white-space:pre-wrap;overflow-wrap:anywhere}
.prmf{display:flex;gap:6px;align-items:center;margin:0}.prmf .btn.on{font-weight:700;border-color:currentColor}
.prmf .btn.on.good{background:var(--good-soft);color:var(--ink)}.prmf .btn.on.warn{background:var(--warn-soft);color:var(--warn-ink)}.prmf .btn.on.late{background:var(--warn);color:var(--on-warn)}
.prme{flex:1 1 100%;color:var(--warn);font-size:13px}
"""

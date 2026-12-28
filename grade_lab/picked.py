"""담은 대학: 관심 대학과 관심 전형을 한곳에 모으고, 지난 상담 뒤에 무엇이 달라졌는지 이어 본다.

새로 저장하는 것은 없다. targets(관심 대학)와 goals(관심 전형)는 고칠 때마다 날짜가 있는 새 줄로 남으므로 그 기록을 읽는다.
- 견주는 날: 상담 기록을 볼 수 있는 선생님은 오늘 이전의 마지막 상담 날, 아니면 오늘 이전에 마지막으로 담거나 뺀 날.
  볼 수 없는 선생님에게는 상담한 날이 있었다는 것도 알리지 않는다.
- 하루 안에 여러 번 고쳤으면 그날 마지막 상태만 본다.
"""
from __future__ import annotations

import html
import json
from datetime import date

import admissions
import goals
import insights

E = lambda s: html.escape("" if s is None else str(s))  # noqa: E731

CSS = """
.pk table{font-size:14px}.pk td,.pk th{white-space:normal;word-break:keep-all;vertical-align:top;padding:9px 8px}.pk th.l,.pk td.l{text-align:left}
.pk th:first-child{width:42%}.pk small{display:block;font-size:12px;color:var(--muted);line-height:1.5}.pk .day{white-space:nowrap}
.pk .was{color:var(--muted)}
.pk .sum{display:flex;gap:6px 18px;flex-wrap:wrap;margin:8px 0 4px;font-size:14px}.dock{position:fixed;right:20px;bottom:20px;z-index:20;display:flex;flex-direction:column;align-items:flex-end;gap:8px;max-width:calc(100vw - 28px)}
.dockb{font:inherit;font-size:15px;font-weight:600;border:0;border-radius:99px;padding:12px 18px;background:var(--ink);color:var(--bg);cursor:pointer;box-shadow:0 6px 20px rgba(10,16,34,.28)}
.dockb b{display:inline-block;min-width:22px;padding:1px 6px;margin-left:4px;border-radius:99px;background:var(--rose);color:var(--surface);font-size:13px;text-align:center}
.dockp{width:min(340px,calc(100vw - 28px));box-sizing:border-box;max-height:min(60vh,520px);overflow:auto;background:var(--surface);color:var(--ink);border:1px solid var(--line);border-radius:16px;padding:14px 16px;box-shadow:0 12px 34px rgba(10,16,34,.28);font-size:14px}
.dockh{display:flex;justify-content:space-between}.dockp ul{list-style:none;margin:8px 0;padding:0}.dockp li{display:flex;justify-content:space-between;align-items:flex-start;gap:10px;padding:9px 0;border-top:1px solid var(--line);word-break:keep-all}
.dockp li form{margin:0}.dockp li small{display:block;font-size:12px;color:var(--muted);line-height:1.5}.dockp li div .linkbtn{padding:0;white-space:normal;text-align:left}
.dockm{position:absolute;right:0;bottom:calc(100% + 8px);max-width:min(340px,calc(100vw - 28px));width:max-content;font-size:13.5px;border-radius:10px;background:var(--good-soft);color:var(--ink);padding:7px 12px;box-shadow:0 4px 14px rgba(10,16,34,.2)}.dockm:empty{display:none}.dockm.bad{background:var(--warn-soft);color:var(--warn-ink)}
/* 화면이 넓지 않으면 표와 단추를 가리지 않게 둥글고 작게 */
@media (max-width:1420px){.dock{right:12px;bottom:14px}.dockb{width:64px;height:64px;padding:0;font-size:12.5px;line-height:1.35;border-radius:50%}.dockb b{display:block;width:max-content;margin:1px auto 0;padding:0 7px;font-size:12px}}
#adm:has(.dockb){padding-bottom:84px}
.pk details{margin-top:10px;font-size:13px}.pk details li{margin:3px 0}
"""


def _days(rows) -> list[tuple[str, list]]:
    """[(날짜, 그날 마지막 상태)] 오래된 것부터."""
    out = {}
    for at, items in rows:
        out[at[:10]] = items
    return sorted(out.items())


def _at(days, day):
    """그날이 끝났을 때 담겨 있던 것."""
    return next((xs for d, xs in reversed(days) if d <= day), [])


def _since(days, item):
    """지금 담겨 있는 것을 담은 날. 뺐다가 다시 담았으면 다시 담은 날."""
    got = None
    for d, xs in reversed(days):
        if item not in xs:
            break
        got = d
    return got


def history(con, uid):
    """(관심 대학, 관심 전형)의 날짜별 상태. 관심 전형은 (key, dept)로 적는다."""
    t = [(at, [u for u in s.split("|") if u]) for s, at in con.execute("SELECT univs, created_at FROM targets WHERE uid=? ORDER BY id", (uid,))]
    g = [(at, [(i["key"], i["dept"]) for i in json.loads(s)]) for s, at in con.execute("SELECT items, created_at FROM goals WHERE uid=? ORDER BY id", (uid,))]
    return _days(t), _days(g)


def base_day(tdays, gdays, counsels, today: str):
    """(견주는 날, 상담 날인지). 견줄 날이 없으면 (None, False)."""
    talk = max((c["day"] for c in counsels or () if c["day"] < today), default=None)
    if talk:
        return talk, True
    return max((d for d, _ in tdays + gdays if d < today), default=None), False


def _exam_day(e):
    """시험 날. 날짜가 없으면 그달 마지막 날로 본다(1·2월 시험은 다음 해)."""
    return e.get("date") or f"{e['year'] + (e['month'] <= 2):04d}-{e['month']:02d}-31"


def _grades(m):
    return {a: (m["areas"].get(a) or {}).get("grade") for a in goals.AREAS}


def _goal_state(ln, m):
    """담은 전형 하나의 (글, 견줄 값). 값이 작을수록 가깝다. 견줄 수 없으면 None. 아래 '관심 전형' 카드와 같은 셈이다."""
    g = _grades(m)
    ok, how, _ = admissions.judge(ln["rule"], g)
    if ok is None:
        return how, None
    if ok:
        return "맞춤", 0
    w = goals.ways(ln["rule"], g)
    up = sum(a - b for a, b in w[0].values()) if w else None
    return (f"{up}등급 더 올리면 맞춤", up) if up else ("아직 많이 모자람", 99)


def _univ_state(lines, m):
    """관심 대학의 최저 기준 전체. 견줄 값은 맞춘 기준 수가 먼저, 다음이 가장 적게 모자란 등급."""
    g = _grades(m)
    res = [admissions.judge(ln["rule"], g) for ln in lines]
    known = [r for r in res if r[0] is not None]
    if not known:
        return "성적이 없어 모름", None
    met = sum(r[0] for r in known)
    if met:
        return f"최저 기준 {len(lines)}개 중 {met}개 맞춤", (-met, 0)
    short = min((r[2] for r in known if r[2]), default=None)
    return f"최저 기준 {len(lines)}개 모두 못 맞춤" + (f" · 가장 가까운 것 {short:g}등급 모자람" if short else ""), (0, short or 99)


def _name(it):
    if isinstance(it, str):
        return f"{it}(관심 대학)"
    u, n, _ = it[0].split("|")
    return f"{u}{' ' + it[1] if it[1] else ''}({n})"


def build(con, uid, adm, mocks, counsels=None, today: str | None = None) -> dict:
    today = today or date.today().isoformat()
    tdays, gdays = history(con, uid)
    now_t, now_g = _at(tdays, "9999"), _at(gdays, "9999")
    base, talk = base_day(tdays, gdays, counsels, today)
    old = set(_at(tdays, base)) | set(_at(gdays, base)) if base else set()
    took = {e["exam_id"]: _exam_day(e) for e in insights.exams(con)}
    has = [m for m in mocks if any(_grades(m).values())]
    last = has[-1] if has else None
    prev = next((m for m in reversed(has) if took.get(m["exam_id"], "9999") <= base), None) if base else None
    if prev is last:
        prev = None

    def row(it, days, title, sub, lines, fn):
        r = {"item": it, "title": title, "sub": sub, "since": _since(days, it), "new": bool(base) and it not in old, "now": None, "was": None, "move": 0}
        rules = [ln for ln in lines if ln["rule"] is not None]
        if not lines:
            r["now"] = "올해 전형 자료에 없음"
        elif not rules:
            r["now"] = "수능 최저 없음"
        elif not last:
            r["now"] = "모의고사 성적 없음"
        else:
            r["now"], v = fn(rules, last)
            if prev and not r["new"]:
                r["was"], w = fn(rules, prev)
                r["move"] = 0 if v is None or w is None or v == w else (1 if v < w else -1)
        return r

    rows = []
    for u in admissions.UNIVS:
        for it in now_g:
            if it[0].split("|")[0] == u:
                _, n, label = it[0].split("|")
                lines = [ln for g in adm["groups"] for ln in g["lines"] if goals.key(g["r"], ln["label"]) == it[0]]
                rows.append(dict(row(it, gdays, u + (" " + it[1] if it[1] else ""), f"{n} · {label}", lines, lambda ls, m: _goal_state(ls[0], m)), univ=u))
        if u in now_t:
            lines = [ln for g in adm["groups"] if g["r"]["univ"] == u for ln in g["lines"]]
            rows.append(dict(row(u, tdays, u, "관심 대학", lines, _univ_state), univ=u))
    gone = [_name(x) for x in list(_at(tdays, base)) + list(_at(gdays, base)) if x not in now_t and x not in now_g] if base else []
    log, seen = {}, {"t": [], "g": []}
    for d, k, xs in sorted([(d, "t", xs) for d, xs in tdays] + [(d, "g", xs) for d, xs in gdays], key=lambda x: x[0]):
        a, b = [_name(x) for x in xs if x not in seen[k]], [_name(x) for x in seen[k] if x not in xs]
        seen[k] = xs
        if a or b:
            e = log.setdefault(d, ([], []))
            e[0].extend(a)
            e[1].extend(b)
    return {"rows": rows, "gone": gone, "base": base, "talk": talk, "last": last and last["label"], "prev": prev and prev["label"],
            "new": sum(r["new"] for r in rows), "moved": sum(r["move"] != 0 for r in rows), "log": sorted(log.items(), reverse=True)}


def dock(d, uid, csrf=None) -> str:
    """오른쪽 아래에 떠 있는 바구니. csrf: 담고 뺄 수 있는 선생님이면 요청 비밀값. 볼 것도 할 일도 없으면 내지 않는다."""
    if not d["rows"] and not csrf:
        return "<div id='dock'></div>"
    lis = ""
    for r in d["rows"]:
        name, out = E(r["title"]), ""
        if csrf and isinstance(r["item"], str):
            out = f"<button type='button' class='linkbtn' data-un='{E(r['item'])}' aria-label='{name} 빼기'>빼기</button>"
        elif csrf:
            k, dept = r["item"]
            out = (f"<form method='post' action='/goal/remove'><input type='hidden' name='token' value='{E(csrf)}'><input type='hidden' name='uid' value='{E(uid)}'>"
                   f"<input type='hidden' name='key' value='{E(k)}'><input type='hidden' name='dept' value='{E(dept)}'><button class='linkbtn' type='submit' aria-label='{name} 빼기'>빼기</button></form>")
        lis += (f"<li><div><button type='button' class='linkbtn' data-go='{E(r['univ'])}'><b>{name}</b></button><small>{E(r['sub'])}</small><small>{E(r['now'])}</small></div>{out}</li>")
    body = f"<ul>{lis}</ul>" if lis else "<p class='sub' style='margin:8px 0'>아직 비어 있습니다. 표의 '관심' 칸에 표시하면 바로 담깁니다.</p>"
    n = len(d["rows"])
    return (f"<div class='dock noprint' id='dock'><div class='dockp' id='dockp' role='region' aria-label='담은 대학' hidden><div class='dockh'><b>담은 대학</b><button type='button' class='linkbtn' data-dock='close'>닫기</button></div>"
            f"{body}<a href='#adm' data-dock='top'>담은 날과 달라진 점 보기</a></div>"
            f"<button type='button' class='dockb' data-dock='open' aria-expanded='false' aria-controls='dockp'>담은 대학 <b>{n}</b></button><div class='dockm' role='status'></div></div>")


# 관심 칸을 누르면 바로 저장한다. 차례로 보내고(빨리 여러 번 눌러도 순서가 바뀌지 않게), 저장하지 못하면 칸을 되돌리고 알린다.
SCRIPT = """<script>(function(){const $=s=>document.querySelector(s),all=s=>[...document.querySelectorAll(s)];let q=Promise.resolve(),t=0;
const same=v=>all('.ucmp input[name=univ]').filter(c=>c.value===v);
function open(v){const p=$('#dockp');if(!p)return;p.hidden=!v;$('.dockb').setAttribute('aria-expanded',v);}
function say(x,bad){const m=$('.dockm');if(!m)return;m.textContent=x;m.classList.toggle('bad',!!bad);clearTimeout(t);t=setTimeout(()=>{m.textContent='';},bad?8000:2200);}
function mark(v,on){same(v).forEach(c=>{c.checked=on;const b=c.closest('tbody'),n=b.nextElementSibling;
[b,n&&n.classList.contains('umore')?n:null].forEach(x=>x&&x.querySelectorAll('tr').forEach(r=>r.classList.toggle('pick',on)));});}
function save(v,on){const f=$('#tgt');if(!f)return;mark(v,on);q=q.then(async()=>{const b=new URLSearchParams(new FormData(f));b.set('quick','1');
try{const r=await fetch('/target',{method:'POST',body:b});const h=await r.text();const d=new DOMParser().parseFromString(h,'text/html'),k=d.getElementById('dock'),c=d.getElementById('picked');
if(!r.ok||!k||!c)throw 0;const was=$('#dockp')&&!$('#dockp').hidden;$('#picked').replaceWith(c);$('#dock').replaceWith(k);if(was)open(true);say(v+(on?' 담음':' 뺌'));}
catch(e){mark(v,!on);say(v+(on?': 담지':': 빼지')+' 못했습니다. 로그인이 끝났을 수 있으니 화면을 새로 고쳐 주세요.',true);}});}
document.addEventListener('change',e=>{if(e.target.matches('.ucmp input[name=univ]'))save(e.target.value,e.target.checked);});
document.addEventListener('click',e=>{const u=e.target.closest('#dock [data-un]');if(u){save(u.dataset.un,false);return;}
const b=e.target.closest('[data-dock]');if(!b)return;const k=b.dataset.dock;if(k==='top'){e.preventDefault();open(false);const c=$('#picked');window.scrollTo({top:c.getBoundingClientRect().top+scrollY-($('.tabbar')?$('.tabbar').offsetHeight+16:0),behavior:'smooth'});}
else open(k==='open'&&$('#dockp').hidden);if(k==='close')$('.dockb').focus();});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&$('#dockp')&&!$('#dockp').hidden){open(false);$('.dockb').focus();}});})();</script>"""


NEW = " <span class='tag rose'>새로 담음</span>"


def _day(s, year=None):
    y, m, d = s.split("-")
    return ("" if y == year else f"{y}년 ") + f"{int(m)}월 {int(d)}일"


def html_(d, year=None, can=True, admin=False) -> str:
    """year: 이해의 날짜는 달과 날만 적는다. can: 담을 수 있는 선생님(지금 담임)인지. 아니면 왜 못 담는지 적는다."""
    year = year or str(date.today().year)
    log = "".join(f"<li><b>{_day(day, year)}</b> " + " · ".join([f"담음 {E(', '.join(a))}"] * bool(a) + [f"뺌 {E(', '.join(b))}"] * bool(b)) + "</li>" for day, (a, b) in d["log"])
    log = f"<details><summary>담고 뺀 기록 {len(d['log'])}일</summary><ul style='margin:6px 0 0;padding-left:18px'>{log}</ul></details>" if d["log"] else ""
    head = f"<div class='card pk' id='picked' style='margin-top:12px'><b>담은 대학</b> <span class='na'>{len(d['rows'])}</span>"
    if not d["rows"] and not d["gone"]:
        if not can:
            how = " 담임을 맡고 있으면 <a href='/admin'>관리자 화면</a>에서 자기 이름 줄의 '맡은 일 더하기'로 담임을 넣어 주세요." if admin else " 담임을 맡고 있으면 관리자에게 담임으로 넣어 달라고 하세요."
            return head + f"<p class='sub' style='margin:4px 0 0'>아직 담은 대학이 없습니다. 담는 것은 이 반의 지금 담임 선생님만 할 수 있어, 이 계정에는 담는 칸이 보이지 않습니다.{how}</p>{log}</div>"
        return head + ("<p class='sub' style='margin:4px 0 0'>아직 담은 대학이 없습니다. 상담하면서 아래 '대학 한눈에 견주기' 표의 '관심' 칸에 표시하거나 '관심 전형'에 담으면 여기에 모이고, "
                       f"다음 상담 때 달라진 점이 나옵니다.</p>{log}</div>")
    what = "지난 상담" if d["talk"] else "지난번에 고친 날"
    top = ""
    if d["base"]:
        bits = ([f"<span>새로 담은 것 <b>{d['new']}</b></span>"] if d["new"] else []) + ([f"<span>뺀 것 <b>{len(d['gone'])}</b> <span class='na'>{E(', '.join(d['gone']))}</span></span>"] if d["gone"] else []) \
            + ([f"<span>최저가 달라진 것 <b>{d['moved']}</b></span>"] if d["moved"] else [])
        top = (f"<div class='sum'><span class='na'>{what}({_day(d['base'], year)}) 뒤로</span>{''.join(bits) or '<span>달라진 것이 없습니다</span>'}</div>")
    trs = ""
    for r in d["rows"]:
        arrow = {1: "<b class='up'>▲ 가까워짐</b>", -1: "<b class='down'>▼ 멀어짐</b>", 0: "<span class='na'>그대로</span>"}[r["move"]]
        was = "" if not r["was"] else (f"<small class='was'>{E(d['prev'])} 모의와 같음</small>" if r["was"] == r["now"] else
                                       f"<small class='was'>{E(d['prev'])} 모의 때는 {E(r['was'])} → {arrow}</small>")
        trs += (f"<tr><td class='l'><button type='button' class='linkbtn' data-go='{E(r['univ'])}' style='padding:0;white-space:normal;text-align:left'><b>{E(r['title'])}</b></button>"
                f"{NEW if r['new'] else ''}<small>{E(r['sub'])}</small></td><td class='day'>{_day(r['since'], year)}</td><td class='l'>{E(r['now'])}{was}</td></tr>")
    table = f"<table><tr><th class='l'>대학 · 전형</th><th>담은 날</th><th class='l'>수능 최저{'(' + E(d['last']) + ' 모의)' if d['last'] else ''}</th></tr>{trs}</table>" if trs else ""
    return head + top + table + log + "</div>"

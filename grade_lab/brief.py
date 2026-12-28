"""상담 한 장(선생님용 A4). 상담 바로 전에 훑어보고, 상담하면서 적는 종이다. 학생에게 주는 종이가 아니다.

지난 약속 → 지난 상담까지 담은 대학 → 지금 위치 → 달라진 점 → 물어볼 것 → 관심 대학 → 오늘 적을 칸.
상담 기록은 볼 수 있는 선생님(지금 담임·학년부장·관리자)에게만 넣고, 인쇄할 때 뺄 수 있다.
"""
from __future__ import annotations

import html
import re
from datetime import date

import goals
import overview_html
import visuals

E = lambda s: html.escape("" if s is None else str(s))  # noqa: E731

LINES, ROWS = 1, 4        # 관심 대학 표: 전형마다 적을 기준 수, 적을 전형 수(A4 한 장에 맞춤)

HELD = 4                  # '지난 상담까지 담은 대학'에 적을 줄 수

CSS = """
.paper-wrap.sheet{margin-bottom:18px;break-after:page;page-break-after:always}.paper-wrap.sheet:last-of-type{break-after:auto;page-break-after:auto}
@media print{.paper-wrap.sheet{margin:0}}
.brief ul{margin:0;padding-left:18px}.brief li{margin:3px 0;line-height:1.5}
.brief{-webkit-print-color-adjust:exact;print-color-adjust:exact}
.brief .last{background:#fbe9f0;border-left:4px solid #c23e70;border-radius:4px 10px 10px 4px;padding:9px 14px;line-height:1.6}
.brief .last .r{display:flex;justify-content:space-between;gap:12px;align-items:flex-start}
.brief .blank{border:1px solid #cfcad8;border-radius:10px;height:100px;padding:6px 12px;font-size:11.5px;color:#5c6280;background:repeating-linear-gradient(#fff 0 23px,#e9e5ee 23px 24px)}
.brief h5{color:#1a2140;font-size:13px}.brief h5::before{content:"";width:4px;height:13px;border-radius:2px;background:#1a2140}
.brief .bfr h5::before{background:#c23e70}.brief .bfn h5::before{background:#2c4a9a}
.bfp{display:inline-block;font-size:11px;font-weight:700;line-height:1.55;border-radius:99px;padding:0 8px;white-space:nowrap;border:1px solid transparent}
.bfp.ok{background:#2c4a9a;color:#fff}.bfp.no{background:#fff;color:#9c2c58;border-color:#dba3b9}.bfp.new{background:#f6e3a8;color:#5a4200}.bfp.gray{background:#eceaf0;color:#4a5070}
.brief .bfbox{border:1px solid #e4e0e9;border-radius:10px;padding:8px 12px}.brief .bfr .bfbox{background:#fdf4f7;border-color:#f0cfdb}.brief .bfn .bfbox{background:#f3f6fc;border-color:#cdd8ee}
.brief .bfq{list-style:none;padding:0}.brief .bfq li{display:flex;gap:9px}.brief .bfq li::before{content:"";flex:none;width:12px;height:12px;margin-top:4px;border:1.5px solid #1a2140;border-radius:3px}
.brief .bft{width:100%;border-collapse:separate;border-spacing:0;border:1px solid #dcd7e3;border-radius:8px;overflow:hidden}.brief .bft th{background:#1a2140;color:#fff;font-weight:600;font-size:11px;border:0}
.brief .bft td{border:0;border-top:1px solid #e9e5ee}.brief .bft tr:nth-child(odd) td{background:#faf8fb}.brief .bft .gone td{color:#686d86;text-decoration:line-through}.brief .bft .gone td:last-child{text-decoration:none}
.brief .card>b,.brief .card>.sub{display:none}.brief .posr{grid-template-columns:72px 1fr 62px 178px}.brief .posr small{grid-column:4;grid-row:1;margin:0}.brief .posr.ax{height:15px}.brief .posr{padding:1px 0}.brief .kpis+*{font-size:11px;margin:3px 0 0}.brief .psec{margin-top:9px}.brief h5{margin-bottom:5px}.brief .ptop{padding-bottom:8px}
.brief .vz{max-height:150px}.brief .posr{padding:2px 0}.brief .cols{columns:2;column-gap:28px}.brief .cols li{break-inside:avoid}
@media screen and (max-width:640px){.brief.paper{width:auto!important;min-height:0!important;padding:16px!important;zoom:1!important}.brief .two{grid-template-columns:1fr!important}.brief .kpis{grid-template-columns:1fr 1fr!important}}
.brief table{font-size:12px}.brief td,.brief th{padding:4px 6px;white-space:normal}
"""


# A4 한 장에 맞추기: 글이 길면 줄이되, 줄인 만큼 종이 폭을 넓게 써서 글자가 덜 작아지게 한다
FIT = ("function fitOne(P){const s=P.style;s.zoom=s.width='';s.minHeight='0';if(innerWidth<=640&&!matchMedia('print').matches){s.minHeight='';return;}"
       "let z=1;while(P.scrollHeight*z>1078&&z>.66){z=Math.round((z-.02)*100)/100;s.width=794/z+'px';}s.zoom=z<1?z:'';s.minHeight=z<1?1100/z+'px':'';}")


def _label(x):
    """'어려운 과목: 국어' → 이름만 굵게."""
    a, sep, b = x.partition(": ")
    return f"<b>{E(a)}</b> {E(b)}" if sep and len(a) <= 12 else E(x)


def _short(s):
    """담은 대학 카드의 긴 글을 종이 칸에 맞게 줄인다."""
    s = re.sub(r"^최저 기준 \d+개 모두 못 맞춤 · 가장 가까운 것 (\S+등급 모자람)$", r"\1", s or "—")
    return re.sub(r"^최저 기준 ", "", s)


def had_table(d):
    """지난 상담까지 담아 둔 대학과 그 뒤 달라진 점. d: picked.build 결과. (제목, 표)를 돌려준다. 많으면 줄인다."""
    y, m, day = d["base"].split("-")
    was = bool(d["prev"])
    # 달라진 것부터 보인다: 가까워짐·멀어짐, 새로 담은 것, 그대로인 것
    room = HELD - (1 if d["gone"] else 0)
    rs = sorted(d["rows"], key=lambda r: (r["move"] == 0, not r["new"]))
    tag = {1: ("ok", "▲ 가까워짐"), -1: ("no", "▼ 멀어짐")}
    out = ""
    for r in rs[:room]:
        c, t = ("new", "새로 담음") if r["new"] else tag.get(r["move"], ("gray", "그대로" if was and r["was"] else "담아 둠"))
        out += (f"<tr><td class='l'><b>{E(r['title'])}</b></td><td class='l'>{E(r['sub'])}</td>" + (f"<td>{E(_short(r['was']))}</td>" if was else "")
                + f"<td>{E(_short(r['now']))}</td><td><span class='bfp {c}'>{t}</span></td></tr>")
    gone = d["gone"][:max(1, HELD - len(rs))]
    for g in gone:
        out += f"<tr class='gone'><td class='l' colspan='{4 if was else 3}'>{E(g)}</td><td><span class='bfp gray'>뺌</span></td></tr>"
    more = len(rs) - len(rs[:room]) + len(d["gone"]) - len(gone)
    head = "<th class='l'>대학</th><th class='l'>담은 것</th>" + (f"<th>{E(d['prev'])}</th>" if was else "") + f"<th>{E(d['last'] or '마지막 모의')}</th><th>달라진 점</th>"
    return (f"{'지난 상담까지' if d['talk'] else '지난번까지'} 담은 대학 · {int(m)}월 {int(day)}일 뒤 달라진 점",
            f"<table class='bft'><tr>{head}</tr>{out}</table>" + (f"<p style='margin:3px 0 0;font-size:11.5px'>그 밖에 {more}개는 학생 카드 '진학 참고'의 '담은 대학'에 있습니다.</p>" if more else ""))


def render(pf, ov, fs, dg, counsels, uni, targets, cards=(), notes=(), bare=False, had=None):
    """counsels: 볼 수 없으면 None. uni: visuals.univ_rows 결과. targets: {univs, memo}|None.
    cards: 관심 전형(goals.build). 있으면 관심 대학 표 대신 넣는다. notes: 학생 조사에서 볼 점(볼 수 있는 선생님에게만)."""
    cur = pf["enrollments"][-1]
    sec = lambda t, b, k="", c="": f"<div class='psec {c}'{f' data-opt={k}' if k else ''}><h5>{t}</h5>{b}</div>"  # noqa: E731
    last = held = ""
    today = date.today()
    if counsels is not None:
        if counsels:
            c = counsels[0]
            due = ""
            if c["next_day"]:
                n = (date.fromisoformat(c["next_day"]) - today).days
                due = f"<span class='bfp {'no' if n < 0 else 'gray'}'>확인일 {E(c['next_day'])} · {f'{-n}일 지남' if n < 0 else '오늘' if n == 0 else f'{n}일 남음'}</span>"
            last = (f"<div class='last'><div class='r'><b>{E(c['day'])} · {E(c['target'])} · {E(c['topic'])}</b>{due}</div>"
                    + (f"약속: {E(c['agreed'])} <span class='na' style='white-space:nowrap'>{'→ ' + c['kept'] if c['kept'] else '□ 지킴 □ 일부 □ 못 지킴'}</span>" if c["agreed"] else "적어 둔 약속 없음") + "</div>")
        else:
            last = "<p style='margin:0'>첫 상담입니다(저장된 상담 기록 없음).</p>"
        last = sec("지난 상담에서", last, "last", "bfr")
    if had:
        held = sec(*had_table(had), "last", "bfr")
    downs = [f["text"] for f in fs if f["tone"] == "down"][:3]
    ups = [f["text"] for f in fs if f["tone"] == "up"][:3]
    li = lambda xs, no: "<ul>" + ("".join(f"<li>{E(x)}</li>" for x in xs) or f"<li>{no}</li>") + "</ul>"  # noqa: E731
    qs = [q["text"] + (" " + " / ".join(q["lines"][:2]) if q.get("lines") else "") for q in dg["questions"]][:3]
    pick = (targets or {}).get("univs") or []
    # 전형마다 한 줄. 의예·치의예처럼 따로 정한 기준은 종이가 넘치지 않게 뺀다(학생 카드에는 모두 있다)
    show = lambda r: [ln for ln in r["lines"] if "제외" in ln["label"] or not re.match("의예|치의예|약학부", ln["label"])]  # noqa: E731
    near = lambda ln: (not ln.get("ok"), ln.get("short") or (99 if ln["count"] else 0))  # noqa: E731

    def mins(r):
        """맞춘 기준과 적게 모자란 기준부터 LINES개. 기준이 열 개가 넘는 대학이 있어 다 적으면 두 장이 된다."""
        xs = sorted(show(r), key=near)
        return " ".join([f"{E(ln['label'])}: " + (f"{E(ln['count'])} <span class='bfp {'ok' if ln.get('ok') else 'no'}'>{E(ln['state'])}</span>" if ln["count"] else "<span class='bfp gray'>최저 없음</span>") for ln in xs[:LINES]]
                           + ([f"<span style='color:var(--muted)'>(외 {len(xs) - LINES}개)</span>"] if len(xs) > LINES else []))
    mine = sorted((r for r in uni if r["univ"] in pick), key=lambda r: pick.index(r["univ"]))
    rows = "".join(f"<tr><td class='l'><b>{E(r['univ'])}</b> {r['type']}</td><td class='l'>{E(r['name'])}</td><td class='l'>"
                   + mins(r) + f"</td><td style='white-space:nowrap'>{r['score']}</td></tr>" for r in mine[:ROWS])
    uni_t = (f"<table class='bft'><tr><th class='l'>대학</th><th class='l'>전형</th><th class='l'>최저 맞춘 회차 · 마지막 모의</th><th>교과 점수</th></tr>{rows}</table>" if rows else
             "<p style='margin:0'>아직 고른 관심 대학이 없습니다. 학생 카드 '진학 참고'에서 고르면 여기 나옵니다.</p>")
    if len(mine) > ROWS:
        uni_t += f"<p style='margin:4px 0 0'>그 밖에 {len(mine) - ROWS}개 전형은 학생 카드 '진학 참고'에 있습니다.</p>"
    if cards:
        uni_t = goals.brief_table(cards)
    if targets and targets.get("memo"):
        uni_t += f"<p style='margin:4px 0 0'>희망 학과·메모: {E(targets['memo'])}</p>"
    paper = ("<div class='paper brief' id='paper'>"
             f"<div class='ptop'><div><div class='k'>상담 한 장 · 선생님용</div><h4>{E(pf['name'])}</h4></div>"
             f"<div class='who'>{cur['year']}학년도 {cur['grade']}학년 {cur['class']}반 {cur['number']}번<br>{today:%Y년 %m월 %d일}</div></div>"
             + last + held + sec("지금", overview_html.kpis(ov, ranks=False) + visuals.position(ov))
             + "<div class='two'>" + sec("살펴볼 것", f"<div class='bfbox'>{li(downs, '특별히 살펴볼 점이 없습니다.')}</div>", c="bfr") + sec("먼저 칭찬할 것", f"<div class='bfbox'>{li(ups, '꾸준히 이어 온 점을 찾아 이야기해 주세요.')}</div>", c="bfn") + "</div>"
             + sec("물어볼 것", li(qs, "요즘 가장 어렵게 느끼는 과목이 무엇인지 먼저 물어보세요.").replace("<ul>", "<ul class='bfq'>", 1))
             + (sec("학생 조사에서", "<ul class='cols'>" + "".join(f"<li>{_label(x)}</li>" for x in notes) + "</ul>", "survey") if notes else "")
             + sec("관심 전형" if cards else "관심 대학", uni_t)
             + "<div class='two'>" + sec("오늘 나눈 이야기", "<div class='blank'></div>") + sec("다음까지 약속", "<div class='blank'>다음 확인일 &nbsp;&nbsp;&nbsp;&nbsp;월 &nbsp;&nbsp;&nbsp;&nbsp;일</div>") + "</div>"
             "<div class='foot'><span>선생님만 보는 종이입니다. 다 쓰면 파쇄해 주세요. 내용은 학생 카드 '상담'에 옮겨 적으면 다음 상담 때 다시 나옵니다.</span></div></div>")
    if bare:                       # 반 전체 인쇄: 종이만 돌려준다
        return paper.replace(" id='paper'", "", 1)
    opt = ("<label><input type='checkbox' id='nolast' checked> 지난 상담 내용 넣기</label>" if counsels is not None else "")
    return (f"<div class='noprint' style='display:flex;justify-content:space-between;align-items:flex-end;gap:12px;flex-wrap:wrap'><div><h1>상담 한 장</h1>"
            f"<p class='sub'>상담 전에 훑어보고, 상담하면서 적는 종이입니다.</p></div><div class='opts' style='display:flex;gap:14px;align-items:center'>{opt}"
            "<button class='btn pri' type='button' onclick='window.print()'>인쇄하기</button></div></div>"
            f"<div class='paper-wrap'>{paper}</div>"
            "<script>(function(){const P=document.getElementById('paper'),b=document.getElementById('nolast');"
            "" + FIT + "function fit(){fitOne(P);}"
            "if(b)b.addEventListener('change',()=>{document.querySelectorAll(\"[data-opt='last']\").forEach(e=>e.style.display=b.checked?'':'none');fit();});"
            "window.addEventListener('beforeprint',fit);fit();})();</script>")


def render_all(title, papers, has_last=True):
    """반 전체 인쇄. papers: render(..., bare=True)로 만든 종이들. 학생마다 한 장씩 끊어 찍는다."""
    opt = "<label><input type='checkbox' id='nolast' checked> 지난 상담 내용 넣기</label>" if has_last else ""
    return (f"<div class='noprint' style='display:flex;justify-content:space-between;align-items:flex-end;gap:12px;flex-wrap:wrap'><div><h1>{E(title)}</h1>"
            f"<p class='sub'>학생마다 상담 한 장을 번호순으로 이었습니다. 모두 {len(papers)}장입니다. 선생님만 보는 종이이니 다 쓰면 파쇄해 주세요.</p></div>"
            f"<div class='opts' style='display:flex;gap:14px;align-items:center'>{opt}"
            "<button class='btn pri' type='button' onclick='window.print()'>모두 인쇄하기</button></div></div>"
            + "".join(f"<div class='paper-wrap sheet'>{p}</div>" for p in papers)
            + "<script>(function(){const Ps=[...document.querySelectorAll('.paper.brief')],b=document.getElementById('nolast');"
            + FIT + "function fit(){Ps.forEach(fitOne);}"
            "if(b)b.addEventListener('change',()=>{document.querySelectorAll(\"[data-opt='last']\").forEach(e=>e.style.display=b.checked?'':'none');fit();});"
            "window.addEventListener('beforeprint',fit);fit();})();</script>")

"""학사일정: 학교 연간 계획표 엑셀을 읽어 달마다 보여 주고, 첫 화면에 다가오는 일정을 띄운다.

읽는 모양: 한 줄에 '2027년 3월', '2027년 4월' …이 있고, 그 아래에 '1(월)' 같은 날짜, 날짜 바로 오른쪽 칸에 행사.
학교마다 다른 자료이므로 프로그램에는 넣지 않고, 올린 학교의 저장 파일에만 둔다. 같은 학년도를 다시 올리면 그 학년도만 바뀐다.
"""
from __future__ import annotations

import html
import json
import re
from datetime import date, datetime, timedelta

E = html.escape
TABLE = """CREATE TABLE IF NOT EXISTS school_calendar (
  year INTEGER PRIMARY KEY, events TEXT NOT NULL, created_at TEXT NOT NULL)"""
WD = "월화수목금토일"
MONTH = re.compile(r"(20\d\d)\s*년\s*(\d{1,2})\s*월")
DAY = re.compile(r"(\d{1,2})\s*(?:일)?\s*\(\s*([월화수목금토일])\s*\)")
GRADE = re.compile(r"([123](?:\s*[,·]\s*[123])*)\s*(?:학년|년)\s*(?=\S)|([123](?:\s*[,·]\s*[123])+)\s+")
UNTIL = re.compile(r"\(\s*[~∼～\-–]\s*(?:(\d{1,2})\s*[/.]\s*)?(\d{1,2})\s*\)")
KINDS = (("입시", re.compile("수시|정시|성적\\s*통지|원서")),
         ("시험", re.compile("정기\\s*시험|정기\\s*고사|중간\\s*고사|기말\\s*고사|지필|전국연합|학력평가|모의평가|모의고사|수학능력시험|수능")),
         ("휴일", re.compile("삼일절|광복절|개천절|한글날|제헌절|성탄절|어린이날|현충일|석가탄신일|부처님|근로자|노동절|신정|설날|추석|연휴|휴일|휴업")))

CSS = """
.sc .scbar{display:flex;gap:8px;flex-wrap:wrap;margin:12px 0 16px}
.sc .months{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,300px),1fr));gap:12px;align-items:start}
.sc .months .card.now{border-color:var(--accent)}.sc .months h3{margin:0 0 6px;font-size:18px}
.scl{list-style:none;margin:0;padding:0}.scl li{display:grid;grid-template-columns:104px 1fr auto;gap:4px 10px;padding:7px 0;border-top:1px solid var(--line);font-size:14px;line-height:1.5;word-break:keep-all}
.scl li:first-child{border-top:0}.scl time{color:var(--ink-2);font-variant-numeric:tabular-nums}.scl .dd{font-size:12.5px;color:var(--ink-2);white-space:nowrap}
.scl .past{color:var(--muted)}.scl .past time{color:var(--muted)}.scl .k{display:inline-block;font-size:11.5px;font-weight:600;border-radius:5px;padding:0 6px;margin-right:6px}
.scl .k.k1{background:var(--up-bg);color:var(--ink)}.scl .k.k2{background:var(--tag);color:var(--tag-ink)}.scl .g{font-size:12.5px;color:var(--ink-2);margin-left:6px;white-space:nowrap}.scl .off{color:var(--ink-2)}
/* 첫 화면: 위에는 한 장씩 뜯는 달력 모양의 다가오는 일정 한 줄, 아래 오른쪽에는 달을 넘겨 보는 달력.
   달력에서만 쓰는 색: 시험=네이비, 입시=로즈, 행사=청록, 휴일=빨강 글자 */
:root{--cal1:var(--navy);--cal2:#bd3569;--cal0:#1b747b;--cal3:var(--bad);--cal0-soft:#e3f1f1}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--cal2:var(--rose);--cal0:#5cc0c6;--cal0-soft:#16302f}}
:root[data-theme="dark"]{--cal2:var(--rose);--cal0:#5cc0c6;--cal0-soft:#16302f}
.c0{--c:var(--cal0);--cs:var(--cal0-soft)}.c1{--c:var(--cal1);--cs:var(--navy-soft)}.c2{--c:var(--cal2);--cs:var(--rose-soft)}.c3{--c:var(--cal3);--cs:transparent}
.calup ul{list-style:none;margin:0;padding:6px;display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:4px;background:var(--surface);border:1px solid var(--line);border-radius:14px}
.calup li{display:grid;grid-template-columns:46px minmax(0,1fr);gap:11px;align-items:center;padding:7px 8px;border-radius:10px}.calup li:first-child{background:var(--cs)}
.calleaf{display:block;text-align:center;border:1px solid var(--line);border-radius:9px;overflow:hidden;background:var(--surface);box-shadow:0 2px 5px rgba(24,35,58,.1)}
.calleaf i{display:block;font-style:normal;font-size:11.5px;font-weight:700;line-height:18px;background:var(--c);color:var(--on-navy)}
.calleaf b{display:block;font-family:"Noto Serif KR","Batang",serif;font-size:21px;line-height:26px;font-variant-numeric:tabular-nums}
.calleaf small{display:block;font-size:11px;line-height:1;padding-bottom:4px;color:var(--ink-2)}
.calup .t{font-weight:600;font-size:14.5px;line-height:1.35;word-break:keep-all;overflow-wrap:anywhere}.calup .s{display:block;font-size:12.5px;font-weight:400;color:var(--ink-2);margin-top:2px}.calup .s b{color:var(--c)}
.calno{margin:0;font-size:14px;color:var(--ink-2)}#calm{padding:14px 16px}
.caltop{display:flex;align-items:center;gap:6px;margin-bottom:8px}.caltop h3{margin:0 auto 0 4px;font-family:"Noto Serif KR","Batang",serif;font-size:20px;line-height:1.3}
.caltop button{font:inherit;font-weight:600;font-size:14px;height:34px;min-width:34px;padding:0 11px;border:1px solid var(--line);border-radius:99px;background:var(--surface);color:var(--ink);cursor:pointer}
.caltop button:hover:not(:disabled){border-color:var(--ink-2)}.caltop button:disabled{opacity:.4;cursor:default}
.calwd,.calwk{display:grid;grid-template-columns:repeat(7,minmax(0,1fr))}.calwd{background:var(--navy);color:var(--on-navy);border-radius:10px;font-size:13px;font-weight:700;text-align:center;line-height:26px}
.calwk{position:relative;grid-template-rows:27px 17px 17px 2px;border-bottom:1px solid var(--grid)}.calwk:last-child{border-bottom:0}
.calwk button,.calwk .e{grid-row:1/-1;font:inherit;font-size:14px;font-variant-numeric:tabular-nums;border:0;background:none;color:var(--ink);padding:2px 0 0;display:flex;justify-content:center;align-items:flex-start;border-radius:9px;min-width:0}
.calwk button{cursor:pointer}.calwk button:hover{background:var(--sunk)}.calwk button[aria-pressed=true]{background:var(--sunk);box-shadow:inset 0 0 0 1.5px var(--ink-2)}
.calwk .n{min-width:24px;height:24px;line-height:24px;border-radius:99px;text-align:center;padding:0 3px}.calwk .sun .n{color:var(--cal3)}.calwk .sat .n{color:var(--navy)}
.calwk .today .n{background:var(--ink);color:var(--bg);font-weight:700}
.calbar{pointer-events:none;align-self:start;height:16px;line-height:16px;margin:0 1px;padding:0 4px;border-radius:5px;background:var(--c);color:var(--on-navy);font-size:11.5px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0;z-index:1}
.calbar.c3{background:none;color:var(--c);text-align:center;padding:0}
.calbar.l{border-top-left-radius:0;border-bottom-left-radius:0;margin-left:0}.calbar.r{border-top-right-radius:0;border-bottom-right-radius:0;margin-right:0}
.calday{margin-top:6px;padding-top:8px;border-top:1px solid var(--line);font-size:13.5px;line-height:1.55}.calday p{margin:0}.calday .o{display:flex;gap:8px;align-items:baseline}.calday .o::before{content:"";flex:none;width:9px;height:9px;border-radius:3px;background:var(--c)}
.calkey{display:flex;gap:4px 14px;flex-wrap:wrap;font-size:12.5px;color:var(--ink-2);margin-top:6px}.calkey span::before{content:"";display:inline-block;width:9px;height:9px;border-radius:3px;background:var(--c);margin-right:5px}
@media (max-width:900px){.calup ul{grid-template-columns:repeat(auto-fit,minmax(190px,1fr))}}
@media (max-width:560px){.calup ul{grid-template-columns:minmax(0,1fr);gap:0}.calup li:nth-child(n+4){display:none}.calwk{grid-template-rows:28px 8px 8px 3px}.calbar{height:6px;padding:0;font-size:0}}
"""


# ---------- 읽기 ----------

def _find(wb):
    """(시트, 달 줄 번호, {열: (해, 달)}). 달이 석 달 넘게 한 줄에 있고 그 아래에 '1(월)' 꼴이 있어야 한다."""
    for ws in wb.worksheets:
        for r in range(1, min(ws.max_row, 15) + 1):
            cols = {}
            for c in range(1, min(ws.max_column, 60) + 1):
                m = MONTH.fullmatch(str(ws.cell(r, c).value or "").strip())
                if m and 1 <= int(m[2]) <= 12:
                    cols[c] = (int(m[1]), int(m[2]))
            if len(cols) >= 3 and all(DAY.match(str(ws.cell(r + 1, c).value or "").strip()) for c in cols):
                return ws, r, cols
    return None, None, {}


def is_calendar(path) -> bool:
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True)
    try:
        return _find(wb)[0] is not None
    finally:
        wb.close()


def _pieces(text) -> list[str]:
    """한 칸의 글을 행사로 나눈다. 줄마다 하나이고, 괄호로 시작하는 줄은 윗줄에 붙인다. 괄호 밖의 '/'에서도 나눈다."""
    lines = []
    for ln in str(text).replace("\r", "\n").split("\n"):
        ln = re.sub(r"\s+", " ", ln).strip()
        if ln.startswith("(") and lines:
            lines[-1] += " " + ln
        elif ln:
            lines.append(ln)
    out = []
    for ln in lines:
        ps = [p.strip() for p in re.split(r"/(?![^(]*\))", ln) if p.strip()]
        for i, p in enumerate(ps):               # '1,2년 1차/3년 2차 정기시험': 앞쪽에 빠진 말을 뒤에서 채운다
            if re.search(r"\d차$", p) and i + 1 < len(ps):
                m = re.search(r"\d차\s+(\S.*)$", ps[i + 1])
                if m:
                    ps[i] = f"{p} {m[1]}"
        out += ps
    return out


def parse(text, day: date) -> list[dict]:
    out = []
    for p in _pieces(text):
        grades, end = [], day
        m = GRADE.match(p)
        if m:
            grades, p = sorted({int(x) for x in re.findall("[123]", m[1] or m[2])}), p[m.end():].strip()
        if grades == [1, 2, 3]:
            grades = []
        m = UNTIL.search(p)
        if m:
            mon = int(m[1] or day.month)
            try:
                e = date(day.year + (mon < day.month), mon, int(m[2]))
            except ValueError:
                e = None
            if e and e >= day:
                end, p = e, (p[:m.start()] + p[m.end():]).strip()
        p = re.sub(r"^\((.*)\)$", r"\1", p)
        if p:
            out.append({"start": day.isoformat(), "end": end.isoformat(), "text": p, "grades": grades,
                        "kind": next((k for k, rx in KINDS if rx.search(p)), "행사")})
    return out


def read_xlsx(path) -> dict:
    """{'year': 학년도, 'events': [...], 'problems': [...]}"""
    import openpyxl
    wb = openpyxl.load_workbook(path, data_only=True)
    try:
        ws, r0, cols = _find(wb)
        if not ws:
            return {"year": None, "events": [], "problems": ["달과 날짜가 있는 표를 찾지 못함"]}
        merged = {}
        for g in ws.merged_cells.ranges:         # 여러 날을 합친 칸은 날마다 같은 행사로 읽는다
            for r in range(g.min_row, g.max_row + 1):
                for c in range(g.min_col, g.max_col + 1):
                    merged[(r, c)] = (g.min_row, g.min_col)
        ev, bad = [], []
        for c, (y, mo) in cols.items():
            for r in range(r0 + 1, ws.max_row + 1):
                m = DAY.match(str(ws.cell(r, c).value or "").strip())
                if not m:
                    continue
                text = ws.cell(*merged.get((r, c + 1), (r, c + 1))).value
                try:
                    d = date(y, mo, int(m[1]))
                except ValueError:
                    bad.append(f"{y}년 {mo}월 {m[1]}일: 없는 날짜라 건너뜀")
                    continue
                if WD[d.weekday()] != m[2]:
                    bad.append(f"{y}년 {mo}월 {m[1]}일: 표에는 {m[2]}요일인데 달력으로는 {WD[d.weekday()]}요일입니다. 날짜대로 넣었습니다")
                if text is not None and str(text).strip():
                    ev += parse(text, d)
        y, mo = min(cols.values())
        return {"year": y if mo >= 3 else y - 1, "events": join(ev), "problems": bad}
    finally:
        wb.close()


def join(ev) -> list[dict]:
    """이어진 날에 같은 행사가 있으면 하나로 묶는다."""
    out, last = [], {}
    for e in sorted(ev, key=lambda e: e["start"]):
        k = (e["text"], tuple(e["grades"]))
        p = last.get(k)
        if p and date.fromisoformat(e["start"]) <= date.fromisoformat(p["end"]) + timedelta(days=1):
            p["end"] = max(p["end"], e["end"])
        else:
            last[k] = dict(e)
            out.append(last[k])
    return out


# ---------- 저장 ----------

def save(con, res):
    con.execute(TABLE)
    con.execute("INSERT OR REPLACE INTO school_calendar (year, events, created_at) VALUES (?,?,?)",
                (res["year"], json.dumps(res["events"], ensure_ascii=False), datetime.now().isoformat(timespec="seconds")))
    con.commit()


def load(con) -> dict[int, list[dict]]:
    con.execute(TABLE)
    return {y: json.loads(e) for y, e in con.execute("SELECT year, events FROM school_calendar ORDER BY year")}


# ---------- 화면 ----------

def _span(e) -> str:
    a, b = date.fromisoformat(e["start"]), date.fromisoformat(e["end"])
    s = f"{a.month}/{a.day}({WD[a.weekday()]})"
    return s if a == b else f"{s}~{b.month}/{b.day}" if a.month != b.month else f"{s}~{b.day}"


def _left(e, today) -> str:
    a, b = date.fromisoformat(e["start"]), date.fromisoformat(e["end"])
    return "" if b < today else "오늘" if a == b == today else "진행 중" if a <= today else f"{(a - today).days}일 뒤"


def _li(e, today, soon=False) -> str:
    past = date.fromisoformat(e["end"]) < today
    tag = {"시험": "<span class='k k1'>시험</span>", "입시": "<span class='k k2'>입시</span>"}.get(e["kind"], "")
    g = f"<span class='g'>{'·'.join(map(str, e['grades']))}학년</span>" if e["grades"] else ""
    left = f"<span class='dd'>{_left(e, today)}</span>" if soon else ""
    return (f"<li class='{'past' if past else ''}{' off' if e['kind'] == '휴일' else ''}' data-g='{''.join(map(str, e['grades'])) or '123'}' data-k='{e['kind']}'>"
            f"<time datetime='{e['start']}'>{_span(e)}</time><span>{tag}{E(e['text'])}{g}</span>{left}</li>")


def upcoming(cal, today, grades_of, n=5) -> list[dict]:
    """오늘부터의 일정 n개(쉬는 날은 뺀다). grades_of(학년도) → 맡은 학년 집합, 비어 있으면 모든 학년."""
    out = []
    for y, ev in cal.items():
        mine = grades_of(y)
        out += [e for e in ev if date.fromisoformat(e["end"]) >= today and e["kind"] != "휴일"
                and (not mine or not e["grades"] or mine & set(e["grades"]))]
    return sorted(out, key=lambda e: e["start"])[:n]


KIND_CLASS = {"시험": "c1", "입시": "c2", "휴일": "c3"}


def _grades(e) -> str:
    return "·".join(map(str, e["grades"])) + "학년" if e["grades"] else ""


def _leaf(e, today) -> str:
    a, b = date.fromisoformat(e["start"]), date.fromisoformat(e["end"])
    left = _left(e, today)
    sub = " · ".join(x for x in (f"<b>{'내일' if left == '1일 뒤' else left}</b>", e["kind"] if e["kind"] in ("시험", "입시") else "", _grades(e),
                                 f"{b.month}/{b.day}까지" if a != b else "") if x)
    return (f"<li class='{KIND_CLASS.get(e['kind'], 'c0')}'><time class='calleaf' datetime='{e['start']}'><i>{a.month}월</i><b>{a.day}</b><small>{WD[a.weekday()]}</small></time>"
            f"<span class='t'>{E(e['text'])}<span class='s'>{sub}</span></span></li>")


def soon_html(cal, today, grades_of) -> str:
    """첫 화면 맨 위: 맡은 학년의 다가오는 일정 다섯 개를 한 줄로."""
    if not cal:
        return ""
    ev = upcoming(cal, today, grades_of)
    return ("<section class='calup'><div class='hh'><h2>다가오는 일정</h2><a href='/schedule'>학사일정 모두 보기</a></div>"
            + (f"<ul>{''.join(_leaf(e, today) for e in ev)}</ul>" if ev else "<p class='calno'>올린 계획표에 다가오는 일정이 없습니다.</p>") + "</section>")


def month_html(cal, today, can_upload=False) -> str:
    """첫 화면 오른쪽: 달을 넘겨 보는 달력(모든 학년). 다가오는 일정이 없어도 지난 달을 볼 수 있게 늘 둔다."""
    head = "<section class='hcal'><div class='hh'><h2>학사일정 달력</h2>"
    if not cal:
        how = "<a href='/upload'>자료 올리기</a>에서 연간 계획표 엑셀을 올리면" if can_upload else "관리자가 연간 계획표를 올리면"
        return f"{head}</div><div class='card'><p class='calno'>아직 올린 학사일정이 없습니다. {how} 여기에 달력이 나옵니다.</p></div></section>"
    now = today.isoformat()[:7]
    data = {"today": today.isoformat(), "from": min(f"{min(cal)}-03", now), "to": max(f"{max(cal) + 1}-02", now),
            "ev": [[e["start"], e["end"], e["text"], KIND_CLASS.get(e["kind"], "c0"), _grades(e)]
                   for e in sorted((e for es in cal.values() for e in es), key=lambda e: (e["start"], e["kind"] == "휴일"))]}
    return (f"{head}<span class='sub'>모든 학년</span></div>"
            f"<div class='card' id='calm' data-c='{E(json.dumps(data, ensure_ascii=False))}'><div class='caltop'><h3 aria-live='polite'></h3>"
            "<button type='button' data-m='0'>오늘</button><button type='button' data-m='-1' aria-label='이전 달'>‹</button><button type='button' data-m='1' aria-label='다음 달'>›</button></div>"
            "<div class='calwd' aria-hidden='true'>" + "".join(f"<span>{w}</span>" for w in "일월화수목금토") + "</div><div class='calg'></div>"
            "<div class='calday' role='status'></div><div class='calkey'><span class='c1'>시험</span><span class='c2'>입시</span><span class='c0'>행사</span><span class='c3'>휴일</span></div></div></section>"
            + HOME_JS)


HOME_JS = """<script>(function(){const r=document.getElementById('calm'),D=JSON.parse(r.dataset.c),$=s=>r.querySelector(s),W='일월화수목금토';
const el=(t,c,x)=>{const n=document.createElement(t);if(c)n.className=c;if(x!=null)n.textContent=x;return n;},p=n=>String(n).padStart(2,'0');
let cur=D.today.slice(0,7),sel='';
const on=k=>D.ev.filter(e=>e[0]<=k&&k<=e[1]);
function day(k){sel=k;r.querySelectorAll('.calg button').forEach(b=>b.setAttribute('aria-pressed',b.dataset.k===k));const o=$('.calday');o.textContent='';
if(!k){const n=D.ev.filter(e=>e[0].slice(0,7)<=cur&&cur<=e[1].slice(0,7)).length;o.append(el('p','sub',n?'이달 일정은 '+n+'개입니다. 색이 있는 날짜를 누르면 자세히 나옵니다.':'이달에는 올린 일정이 없습니다.'));return;}
const d=k.split('-').map(Number);o.append(el('p','',d[1]+'월 '+d[2]+'일 '+W[new Date(d[0],d[1]-1,d[2]).getDay()]+'요일'));o.firstChild.style.fontWeight=700;
on(k).forEach(e=>{const a=e[0].split('-').map(Number),b=e[1].split('-').map(Number);o.append(el('p','o '+e[3],e[2]+(e[4]?' · '+e[4]:'')+(e[0]!==e[1]?' · '+a[1]+'/'+a[2]+'~'+b[1]+'/'+b[2]:'')));});}
function draw(){const [y,m]=cur.split('-').map(Number),f=new Date(y,m-1,1).getDay(),N=new Date(y,m,0).getDate(),g=$('.calg');$('h3').textContent=y+'년 '+m+'월';g.textContent='';
for(let s=1-f;s<=N;s+=7){const w=el('div','calwk'),a=Math.max(s,1),z=Math.min(s+6,N),K=d=>cur+'-'+p(d);
for(let i=0;i<7;i++){const d=s+i,ok=d>=1&&d<=N,E=ok?on(K(d)):[],c=el(E.length?'button':'div',(E.length?'':'e')+(i===0||E.some(e=>e[3]==='c3')?' sun':i===6?' sat':'')+(ok&&K(d)===D.today?' today':''));
c.style.gridColumn=i+1;if(ok)c.append(el('span','n',d));if(E.length){c.type='button';c.dataset.k=K(d);c.setAttribute('aria-pressed','false');c.setAttribute('aria-label',m+'월 '+d+'일 '+W[i]+'요일, '+E.map(e=>e[2]).join(', '));c.onclick=()=>day(sel===K(d)?'':K(d));}w.append(c);}
const L=[[],[]],X=Array(7).fill(0);D.ev.filter(e=>e[0]<=K(z)&&e[1]>=K(a)).forEach(e=>{const b=e[0]<K(a)?a:+e[0].slice(8),c=e[1]>K(z)?z:+e[1].slice(8);
let q=L.findIndex(l=>l.every(o=>c<o[0]||b>o[1]));if(q<0){for(let d=b;d<=c;d++)X[d-s]++;return;}
L[q].push([b,c]);const n=el('span','calbar '+e[3]+(e[0]<K(b)?' l':'')+(e[1]>K(c)?' r':''),e[2]);n.setAttribute('aria-hidden','true');n.style.gridArea=(q+2)+'/'+(b-s+1)+'/'+(q+3)+'/'+(c-s+2);w.append(n);});
X.forEach((n,i)=>{if(n){const o=w.children[i];const t=el('sup','','+'+n);t.style.cssText='font-size:10.5px;color:var(--ink-2);line-height:24px';o.append(t);}});g.append(w);}
$('[data-m="-1"]').disabled=cur<=D.from;$('[data-m="1"]').disabled=cur>=D.to;$('[data-m="0"]').disabled=cur===D.today.slice(0,7);
day(cur===D.today.slice(0,7)&&on(D.today).length?D.today:'');}
r.querySelectorAll('[data-m]').forEach(b=>b.onclick=()=>{const v=+b.dataset.m,[y,m]=cur.split('-').map(Number),d=new Date(y,m-1+v,1);cur=v?d.getFullYear()+'-'+p(d.getMonth()+1):D.today.slice(0,7);draw();});draw();})();</script>"""


def page_html(cal, today, year=None) -> str:
    if not cal:
        return "<h1>학사일정</h1><div class='notice'>아직 올린 학사일정이 없습니다. 관리자가 '자료 올리기'에서 연간 계획표 엑셀을 올리면 여기에 보입니다.</div>"
    now = today.year if today.month >= 3 else today.year - 1
    y = year if year in cal else now if now in cal else min((k for k in cal if k > now), default=max(cal))
    other = " · ".join(f"<a href='/schedule?y={k}'>{k}학년도 보기</a>" for k in cal if k != y)
    cards = ""
    for i in range(12):
        yy, mo = (y, 3 + i) if i < 10 else (y + 1, i - 9)
        ev = [e for e in cal[y] if e["start"].startswith(f"{yy}-{mo:02d}")]
        if ev:
            cards += (f"<div class='card{' now' if (yy, mo) == (today.year, today.month) else ''}'><h3>{yy}년 {mo}월</h3>"
                      f"<ul class='scl'>{''.join(_li(e, today) for e in ev)}</ul></div>")
    bar = "".join(f"<button type='button' data-f='{f}' aria-pressed='{str(f == 'all').lower()}'>{t}</button>"
                  for f, t in (("all", "전체"), ("1", "1학년"), ("2", "2학년"), ("3", "3학년")))
    return (f"<div class='sc'><h1>{y}학년도 학사일정</h1><p class='sub'>학교에서 올린 연간 계획표입니다. 일정이 바뀌면 관리자가 새 파일을 올립니다. {other}</p>"
            f"<div class='scbar noprint'>{bar}<button type='button' data-x aria-pressed='false'>시험·입시만</button></div><div class='months'>{cards}</div>"
            "<script>(function(){const b=[...document.querySelectorAll('.sc [data-f]')],x=document.querySelector('.sc [data-x]');let g='all';"
            "function go(){const o=x.getAttribute('aria-pressed')==='true';document.querySelectorAll('.sc .months .card').forEach(c=>{let n=0;"
            "c.querySelectorAll('li').forEach(l=>{const s=(g==='all'||l.dataset.g.includes(g))&&(!o||l.dataset.k==='시험'||l.dataset.k==='입시');l.style.display=s?'':'none';n+=s;});c.style.display=n?'':'none';});}"
            "b.forEach(k=>k.addEventListener('click',()=>{g=k.dataset.f;b.forEach(z=>z.setAttribute('aria-pressed',z===k));go();}));"
            "x.addEventListener('click',()=>{x.setAttribute('aria-pressed',x.getAttribute('aria-pressed')!=='true');go();});})();</script></div>")

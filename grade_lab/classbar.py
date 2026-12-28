"""반 화면끼리 오가는 길: 어느 반 화면에서나 같은 자리에 같은 차례로 놓는 메뉴와, 반 전체 인쇄 모음."""
from __future__ import annotations

ITEMS = (("class", "/class", "성적 지도", False), ("stats", "/stats", "통계", False), ("board", "/board", "상담 진행판", True),
         ("survey", "/survey", "학생 조사", True), ("applied", "/applied", "지원 · 결과", True), ("saeng", "/saeng", "학생부", True), ("print", "/print", "인쇄", False))


def bar(y, g, c, cur, counsel) -> str:
    """cur: 지금 화면의 이름. counsel: 상담 기록까지 볼 수 있는 선생님인지(아니면 그 화면들은 내지 않는다)."""
    q = f"y={y}&g={g}&c={c}"
    links = "".join(f"<a href='{path}?{q}'{' aria-current=page' if k == cur else ''}>{t}</a>" for k, path, t, need in ITEMS if counsel or not need)
    return f"<nav class='cbar noprint' aria-label='반 화면'><b>{g}-{c}</b>{links}</nav>"


def print_html(y, g, c, n, counsel) -> str:
    q = f"y={y}&g={g}&c={c}"
    items = [("상담 한 장", f"상담 전에 훑어보고 적는 종이입니다. 학생마다 한 장씩 모두 {n}장이 나옵니다. 선생님만 봅니다.", f"/brief/all?{q}", "반 전체 열기"),
             ("가정 통신문", f"가정에 보내는 종이입니다. 넣을 내용을 한 번 고르면 {n}장에 모두 적용됩니다. 상담 기록은 들어가지 않습니다.", f"/letter/all?{q}", "반 전체 열기")]
    if counsel:
        items += [("학생 조사 양식", "학생이 손으로 적는 빈 양식입니다.", f"/survey/print?{q}", "양식 열기")]
    return (f"<h1>{g}학년 {c}반 인쇄</h1><p class='sub'>학생 한 명만 뽑으려면 학생 카드 오른쪽 위의 '상담 한 장'이나 '가정 통신문'을 누르세요.</p><div class='grid'>"
            + "".join(f"<div class='card'><b>{t}</b><p class='sub' style='margin:4px 0 12px'>{d}</p><a class='btn' href='{h}'>{b}</a></div>" for t, d, h, b in items) + "</div>")


CSS = """
.cbar{clear:both;display:flex;align-items:center;gap:2px;margin:10px 0 18px;padding:4px;border-radius:12px;background:var(--sunk);overflow-x:auto;scrollbar-width:none}.cbar::-webkit-scrollbar{display:none}
.cbar b{padding:0 12px;font-family:"Noto Serif KR","Batang",serif;font-size:16px;white-space:nowrap}
.cbar a{padding:7px 14px;border-radius:9px;font-size:14px;font-weight:600;color:var(--ink-2);text-decoration:none;white-space:nowrap}
.cbar a:hover{color:var(--ink);background:var(--surface)}.cbar a[aria-current]{background:var(--surface);color:var(--ink);box-shadow:0 1px 3px rgba(20,25,50,.15)}
.nav a[aria-current]{color:var(--ink);background:var(--sunk)}
.tdl{list-style:none;margin:10px 0 0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,250px),1fr));gap:8px}
.tdl a{display:flex;justify-content:space-between;align-items:center;gap:10px;padding:11px 14px;border:1px solid var(--line);border-radius:12px;color:var(--ink);text-decoration:none}
.tdl a:hover{border-color:var(--ink-2)}.tdl small{color:var(--muted);font-size:12.5px;margin-left:6px}
.goon{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:0 0 14px;padding:10px 14px;border-radius:12px;background:var(--good-soft);font-size:14px}
.goon:not([hidden])~.tabpane{scroll-margin-top:200px}
@media (max-width:640px){.goon:not([hidden])~.tabpane{scroll-margin-top:240px}.cbar{margin:8px -14px 14px;border-radius:0;padding:4px 10px}.cbar a{padding:7px 10px;font-size:13.5px}.cbar b{padding:0 8px}}
"""
